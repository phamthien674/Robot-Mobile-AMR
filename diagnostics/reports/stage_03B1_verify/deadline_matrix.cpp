// Calls the production sketch via the same Serial/Wire fakes as the prior suite.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type" // Renaming main removes its implicit return.
#define main previousFaultMain
#include "../stage_03/test_motor_deadline_faults.cpp"
#undef main
#pragma GCC diagnostic pop

void trace() {
  for (const auto& e : Wire.events) {
    assert(e.opcode >= 110 || e.start - ref < drive::kWatchdogUs);
    std::cout << e.opcode << ',' << e.start - ref << ',' << e.end - ref << ',' << e.result << '\n';
  }
}

void matrix(unsigned offset, unsigned duration) {
  start(offset);
  Wire.stopDelay = duration;
  loop();
  verifyStops(0, State::Disarmed, Reason::Watchdog);
  const auto& l = Wire.events[0];
  const auto& r = Wire.events[1];
  assert(l.start - ref == offset && r.start == l.end);
  assert(l.end - l.start == duration && r.end - r.start == duration);
  std::cout << offset << ',' << duration << ',' << l.start - ref << ',' << l.end - ref << ','
            << r.start - ref << ',' << r.end - ref << ','
            << (r.end - ref > drive::kWatchdogUs ? "FAIL_DEADLINE" : "WITHIN_MODEL") << '\n';
}

void commit(const std::string& scenario) {
  start(120000);
  loop();
  assert(safety.state == State::Running && !stopped);
  Wire.events.clear();
  const auto parseStart = ref + 154998u;
  clock_us = ref + (scenario == "commit-valid" ? 154999u :
                    scenario == "commit-reserve" ? 155000u : 201000u);
  // A new, still-fresh reference is parsed after a synthetic preemption.
  // handleLine's argument is the earlier tick captured by the caller.
  auto packet = speed(safety.session, ref + 150000u);
  packet.pop_back();
  handleLine(packet.data(), parseStart);
  if (scenario == "commit-before") {
    assert(safety.state == State::Running);
    assert(safety.motionHasBudget(clock_us, 0));
    controlTick = clock_us - 20000;
    updateSpeed(clock_us);
    assert(Wire.events.size() == 2 && Wire.events[0].opcode == 106 && Wire.events[1].opcode == 109);
    std::cout << "REPRODUCED expired session authority refreshed at 201 ms before STOP\n";
    for (const auto& event : Wire.events)
      std::cout << event.opcode << ',' << event.start - ref << ',' << event.end - ref << '\n';
  } else if (scenario == "commit-valid") {
    assert(safety.state == State::Running && Wire.events.empty());
    assert(safety.motionHasBudget(clock_us, kStopReserveUs + kI2cBudgetUs));
    std::cout << "PASS valid V can refresh while authority remains active\n";
  } else {
    verifyStops(0, State::Disarmed, Reason::Watchdog);
    assert(!safety.motionHasBudget(clock_us, 0));
    trace();
    std::cout << "PASS expired authority disarmed at V commit; explicit ARM required\n";
  }
}

void actuatorGuard() {
  start(134999);
  assert(sendMotorCommand(0, 106, 10, 10) == 0);
  assert(Wire.events.size() == 1);
  for (auto elapsed : {135000u, 199000u, 200000u, 201000u}) {
    clock_us = ref + elapsed;
    assert(sendMotorCommand(1, 109, 10, -10) < 0);
  }
  clock_us = ref + 134999u;
  safety.session = 7;
  assert(sendMotorCommand(1, 109, 10, -10) < 0);
  assert(Wire.events.size() == 1);
  std::cout << "PASS actuator gate at reserve boundary, hard deadline and mismatched session\n";
}

void syncOrHello(bool hello) {
  start(120000);
  loop();
  assert(safety.state == State::Running && !stopped);
  Wire.events.clear();
  const auto session = safety.session;
  clock_us = ref + 154999;
  controlTick = clock_us;  // No PI update is due this turn.
  Serial.feed(hello ? "H,2,45\n" : "P," + std::to_string(session) + ",45\n");
  loop();
  assert(std::string(tx, txSize).find(hello ? "\"type\":\"hello\"" : "\"type\":\"sync\"")
         != std::string::npos);
  if (hello) {
    assert(safety.session != session);
    verifyStops(0, State::Disarmed, Reason::Session);
  } else {
    assert(safety.session == session && safety.state == State::Running && Wire.events.empty());
    clock_us = ref + 155000;
    loop();
    verifyStops(0, State::Disarmed, Reason::Watchdog);
  }
  trace();
}

void synthetic(const std::string& scenario) {
  start(120000);
  loop();
  assert(safety.state == State::Running && !stopped);
  Wire.events.clear();
  if (scenario == "mutex") {
    clock_us = ref + 128000;
    controlTick = clock_us - 20000;
    Wire.leftDelay = 19000;  // 18.37 ms synthetic wait + 0.63 ms wire model.
    loop();
    verifyStops(1, State::Disarmed, Reason::Watchdog);
  } else {
    // Inject equivalent observer/scheduler delay, never an IoT driver or task.
    clock_us = ref + (scenario == "mpu_aux" ? 175000 : scenario == "cpu" ? 195000 :
                      scenario == "network" ? 201000 : scenario == "sampling" ? 160000 : 199000);
    Wire.stopDelay = 20000;
    if (scenario == "combined") {
      Serial.full = true;
      Wire.stopLeftError = 5;
    }
    loop();
    verifyStops(0, scenario == "combined" ? State::Fault : State::Disarmed,
                scenario == "combined" ? Reason::I2c : Reason::Watchdog, scenario != "combined");
  }
  std::cout << "SYNTHETIC_WORKLOAD," << scenario << '\n';
  trace();
  std::cout << stateName() << '/' << reasonName() << '\n';
}

int main(int argc, char** argv) {
  assert(argc >= 2);
  const std::string scenario = argv[1];
  setup();
  if (scenario == "matrix") {
    assert(argc == 4);
    matrix(std::stoul(argv[2]), std::stoul(argv[3]));
  } else if (scenario == "commit" || scenario == "commit-before" ||
             scenario == "commit-valid" || scenario == "commit-reserve") {
    commit(scenario);
  } else if (scenario == "actuator") {
    actuatorGuard();
  } else if (scenario == "sync" || scenario == "hello") {
    syncOrHello(scenario == "hello");
  } else {
    assert(scenario == "mutex" || scenario == "mpu_aux" || scenario == "cpu" ||
           scenario == "network" || scenario == "sampling" || scenario == "combined");
    synthetic(scenario);
  }
}

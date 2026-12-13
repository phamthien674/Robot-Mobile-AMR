// Firmware 2.0.7 regression for the 2026-12-06 15:01 bench FAULT/CONTROL_TIMING (ct=3):
// readCommands() treated a byte that arrived just after it drained the RX buffer as a
// >96-byte backlog. A command trickling in at line rate must not fault; a real backlog
// (more than one 96-byte batch waiting) still must.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main previousFaultMain
#include "../stage_03/test_motor_deadline_faults.cpp"
#undef main
#pragma GCC diagnostic pop

void trickledCommandDoesNotFault() {
  start(25000);
  const uint32_t tick = clock_us - 5000;
  Serial.trickle = speed(safety.session, tick);
  for (int i = 0; i < 200 && (!Serial.trickle.empty() || !Serial.rx.empty() || commandPending()); ++i) {
    loop();
    assert(safety.state == State::Running);
    clock_us += 100;
  }
  assert(Serial.trickle.empty() && Serial.rx.empty() && !commandPending());
  assert(timingCause == kTimingNone);
  // The trickled V refreshed the command time: budget at ref+190 ms with a 20 ms reserve
  // exists only if it was accepted (the start() command alone would be 190 ms old).
  assert(safety.motionHasBudget(ref + 190000, 20000));
  std::cout << "PASS V command arriving byte by byte while RUNNING: no CONTROL_TIMING, command accepted\n";
}

void realBacklogStillFaults() {
  start(25000);
  Serial.feed(std::string(97, 'a'));
  readCommands();
  assert(safety.state == State::Fault && safety.reason == Reason::ControlTiming);
  assert(timingCause == kTimingSerialBacklog);
  std::cout << "PASS 97 queued bytes while RUNNING: FAULT/CONTROL_TIMING ct=3\n";
}

void exactlyOneBatchDoesNotFault() {
  safety.clear(clock_us);  // previous case left FAULT
  Serial.rx.clear();
  start(25000);
  Serial.feed(std::string(95, 'a') + "\n");
  readCommands();
  assert(safety.state == State::Running);
  std::cout << "PASS 96 queued bytes (one batch) while RUNNING: no fault\n";
}

int main() {
  setup();
  trickledCommandDoesNotFault();
  realBacklogStillFaults();
  exactlyOneBatchDoesNotFault();
  std::cout << "firmware " << kFirmware << '\n';
}

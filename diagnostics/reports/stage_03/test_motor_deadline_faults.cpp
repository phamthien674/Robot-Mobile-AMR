#include <cassert>
#include <chrono>
#include <iostream>
#include <string>
#include <vector>

#define Serial BaseSerial
#include <Arduino.h>
#undef Serial
struct TimedSerial : SerialMock {
  bool full = false;
  unsigned writes = 0;
  // UART arrival model: each time the sketch finds the RX buffer empty, the next byte of
  // `trickle` lands right after that check (one byte every ~87 us at 115200 baud).
  std::string trickle;
  int available() {
    if (rx.empty() && !trickle.empty()) {
      rx.push_back(trickle.front());
      trickle.erase(0, 1);
      return 0;
    }
    return static_cast<int>(rx.size());
  }
  int availableForWrite() const { return full ? 0 : 64; }
  size_t write(const uint8_t* data, size_t size) {
    ++writes;
    return SerialMock::write(data, size);
  }
} Serial;

#define Wire BaseWire
#include "../stage_02/firmware_mock/Wire.h"
#undef Wire
struct TimedWire : WireMock {
  struct Event { uint32_t start, end; int opcode, result; };
  std::vector<Event> events;
  unsigned leftDelay = 630, rightDelay = 630, stopDelay = 630, imuDelay = 1530;
  int leftError = 0, stopLeftError = 0, stopRightError = 0;
  bool injectEstop = false;
  int endTransmission(bool stop = true) {
    if (device != 0x40) return WireMock::endTransmission(stop);
    const auto start = clock_us;
    const auto opcode = frame.at(1);
    const bool left = opcode == 106 || opcode == 107;
    clock_us += opcode >= 110 ? stopDelay : left ? leftDelay : rightDelay;
    const int error = opcode == 110 ? stopLeftError : opcode == 111 ? stopRightError :
                      left ? leftError : 0;
    events.push_back({start, clock_us, opcode, error});
    if (left && injectEstop) Serial.feed("!");
    return error;
  }
  int requestFrom(uint8_t address, uint8_t count) {
    clock_us += imuDelay;
    return WireMock::requestFrom(address, count);
  }
} Wire;

#include "../../../firmware/robot_drive/robot_drive.ino"

using drive::State;
using drive::Reason;
uint32_t ref;

void start(uint32_t offset) {
  ref = clock_us + 100;
  safety.beginSession(1, ref - 2);
  telemetry();  // Configure while DISARMED, then drain the queued frame.
  txOffset = txSize;
  assert(safety.arm(ref - 1));
  assert(safety.command(300, 300, ref, ref));
  safety.left.target = safety.right.target = 150;
  Wire.events.clear();
  clock_us = ref + offset;
  controlTick = clock_us - 20000;
}

std::string speed(uint32_t id, uint32_t tick) {
  return "V," + std::to_string(id) + ",1," + std::to_string(tick) + ",300,300\n";
}

void verifyStops(unsigned nonzeroCount, State state, Reason why, bool ack = true) {
  assert(safety.state == state && safety.reason == why);
  assert(safety.left.pwm == 0 && safety.right.pwm == 0);
  assert(safety.left.integral == 0 && safety.right.integral == 0);
  assert(stopped == ack);
  assert(Wire.events.size() == nonzeroCount + 2);
  assert(Wire.events[nonzeroCount].opcode == 110 && Wire.events[nonzeroCount + 1].opcode == 111);
}

int main(int argc, char** argv) {
  assert(argc == 2);
  const int scenario = std::stoi(argv[1]);
  if (scenario == 18) clock_us = UINT32_MAX - 60000;
  setup();
  assert(stopped && safety.state == State::Disarmed && Wire.events.size() == 2);
  if (scenario != 19) start(scenario >= 15 && scenario <= 17 ? 184000 + (scenario - 15) * 1000 :
                             scenario == 11 ? 155000 : 120000);
  const auto wallStart = std::chrono::steady_clock::now();
  const auto tickStart = clock_us;
  switch (scenario) {
    case 1:
      loop();
      assert(safety.state == State::Running && Wire.events.size() == 2);
      break;
    case 2:
      Wire.leftDelay = 19000;
      loop();
      verifyStops(1, State::Disarmed, Reason::Watchdog);  // Right wheel lacks budget.
      assert(Wire.events.back().end - ref < drive::kWatchdogUs);
      break;
    case 3:
      Wire.rightDelay = 19000;
      loop();
      assert(safety.state == State::Running && Wire.events.size() == 2);
      break;
    case 4:
      Wire.imuDelay = 60000;  // Inject below the API boundary, above the modeled budget.
      loop();
      verifyStops(2, State::Fault, Reason::ControlTiming);
      break;
    case 5:
      Wire.leftDelay = 20000;
      Wire.leftError = 5;
      loop();
      verifyStops(1, State::Fault, Reason::I2c);
      assert(Wire.events[0].result == 5);
      break;
    case 6:
    case 7:
      Wire.leftError = scenario == 6 ? 4 : 2;
      loop();
      verifyStops(1, State::Fault, Reason::I2c);
      break;
    case 8:
    case 9:
    case 10:
      loop();
      break;
    case 11:
      Serial.full = true;
      loop();
      verifyStops(0, State::Disarmed, Reason::Watchdog);
      assert(Serial.writes == 0);
      break;
    case 12:
      Serial.feed(std::string(240, 'a'));
      loop();
      verifyStops(0, State::Fault, Reason::ControlTiming);
      break;
    case 13:
      Wire.injectEstop = true;
      loop();
      verifyStops(1, State::Estop, Reason::Emergency);
      break;
    case 14:
      Wire.leftDelay = 81000;  // Deadline crossed inside an already-started call.
      loop();
      verifyStops(1, State::Fault, Reason::ControlTiming);
      assert(Wire.events[0].end - ref > drive::kWatchdogUs);
      break;
    case 15:
    case 16:
    case 17:
      clock_us = ref + 199000 + (scenario - 15) * 1000;
      Serial.feed(speed(safety.session, ref));
      loop();
      verifyStops(0, State::Disarmed, Reason::Watchdog);
      assert(!safety.motionHasBudget(clock_us, 0));
      break;
    case 18:
      loop();
      assert(safety.state == State::Running && Wire.events.size() == 2);
      clock_us = ref + 155000;
      loop();
      verifyStops(2, State::Disarmed, Reason::Watchdog);
      break;
    case 19:  // Separate process models MCU static initialization.
      assert(safety.session == 0);
      Serial.feed(speed(1, clock_us));
      loop();
      assert(safety.state == State::Disarmed && Wire.events.size() == 2);
      break;
    case 20:
      loop();
      assert(safety.state == State::Running && !stopped);
      Wire.events.clear();
      Serial.feed("H,2,7\n");
      loop();
      assert(safety.session != 1);
      Serial.feed(speed(1, clock_us));
      loop();
      verifyStops(0, State::Disarmed, Reason::Session);
      break;
    case 21:
      controlTick = clock_us - 80001;
      loop();
      verifyStops(0, State::Fault, Reason::ControlTiming);
      break;
    case 22:
      Wire.injectEstop = true;
      Wire.leftError = 2;
      Wire.stopLeftError = 5;
      loop();
      verifyStops(1, State::Estop, Reason::Emergency, false);
      assert(motorResult[0] == 5 && motorResult[1] == 0);
      break;
    default:
      assert(false);
  }

  if (scenario >= 8 && scenario <= 10) {
    assert(Wire.events.size() == 2 && lastAckPwm[0] > 0 && lastAckPwm[1] > 0);
    Wire.events.clear();
    Wire.stopLeftError = scenario != 9 ? 5 : 0;
    Wire.stopRightError = scenario != 8 ? 5 : 0;
    Wire.stopDelay = scenario == 10 ? 20000 : 630;
    clock_us = ref + 155000;
    loop();
    verifyStops(0, State::Fault, Reason::I2c, false);
    if (Wire.stopLeftError) assert(lastAckPwm[0] > 0 && motorResult[0] == 5);
    if (Wire.stopRightError) assert(lastAckPwm[1] > 0 && motorResult[1] == 5);
    assert(Wire.events.back().end - ref <= 195000);
    Serial.feed(speed(1, clock_us));
    loop();
    verifyStops(0, State::Fault, Reason::I2c, false);
  }

  std::cout << "F" << scenario << " accepted_ref=" << ref << " deadline=" << ref + drive::kWatchdogUs
            << " initial_tick=" << tickStart << " elapsed_sim_us=" << clock_us - tickStart
            << " harness_host_ns=" << std::chrono::duration_cast<std::chrono::nanoseconds>(
                  std::chrono::steady_clock::now() - wallStart).count() << '\n';
  for (const auto& event : Wire.events) {
    if (event.opcode < 110 && scenario != 19) assert(event.start - ref < drive::kWatchdogUs);
    std::cout << "  opcode=" << event.opcode << " start=" << event.start
              << " end=" << event.end << " result=" << event.result << '\n';
  }
  std::cout << "  " << stateName() << '/' << reasonName() << " STOP_ack_pair=" << stopped << " PASS\n";
}

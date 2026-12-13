#include <cassert>
#include <iostream>
#include <vector>
#include <Arduino.h>

#define Wire UntimedWire
#include "../stage_02/firmware_mock/Wire.h"
#undef Wire

struct TimedWire : WireMock {
  struct Event { uint32_t at; uint8_t command; };
  std::vector<Event> motor;
  uint32_t motorDelay = 0;
  uint32_t imuDelay = 0;

  int endTransmission(bool sendStop = true) {
    if (device == 0x40) {
      motor.push_back({clock_us, frame.at(1)});
      clock_us += motorDelay;
    }
    return WireMock::endTransmission(sendStop);
  }

  int requestFrom(uint8_t address, uint8_t count) {
    clock_us += imuDelay;
    return WireMock::requestFrom(address, count);
  }
} Wire;

#include "../../../firmware/robot_drive/robot_drive.ino"

int main() {
  setup();
  const uint32_t ref = clock_us + 100;
  safety.beginSession(1, ref - 2);
  telemetry();  // Initialize the IMU as on a live session before ARM.
  txOffset = txSize;
  assert(safety.arm(ref - 1));
  assert(safety.command(300, 300, ref, ref));
  safety.left.target = safety.right.target = 150;
  controlTick = ref + 175000;
  clock_us = ref + 195000;
  Wire.motor.clear();
  Wire.motorDelay = 15000;
  Wire.imuDelay = 19000;
  loop();
  assert(Wire.motor.size() == 2);
  for (auto event : Wire.motor)
    std::cout << "relative_us=" << event.at - ref << " motor_opcode=" << +event.command << '\n';
  std::cout.flush();
  assert(Wire.motor[0].command == 110 && Wire.motor[0].at - ref == 195000);
  assert(Wire.motor[1].command == 111 && Wire.motor[1].at - ref == 210000);
  assert(safety.state == drive::State::Disarmed && safety.reason == drive::Reason::Watchdog);
  std::cout << "PASS: same injected start and I2C delays; no nonzero writes; STOP pair requested\n";
}

// Runs the production merged sketch (firmware/robot_iot) on the host with address-aware I2C.
// Build: g++ -std=c++17 -Wall -Wextra -Werror -Imock -I../stage_02/firmware_mock -I../../../firmware
#include <cassert>
#include <cmath>
#include <iostream>
#include <string>
#define Wire BaseWire
#include "../stage_02/firmware_mock/Wire.h"
#undef Wire
#include <Arduino.h>

struct SharedBus : WireMock {
  std::vector<uint8_t> destinations;
  unsigned fifoBytes = 0, fifoResets = 0;
  uint32_t lastFill = 0;
  uint8_t reg = 0;
  std::vector<uint8_t> reply;
  size_t replyAt = 0;

  void fill() {  // MPU6500 FIFO: 6 accel bytes every 5 ms (200 Hz), 512-byte buffer.
    while (clock_us - lastFill >= 5000) {
      lastFill += 5000;
      fifoBytes = std::min(512u, fifoBytes + 6);
    }
  }
  void beginTransmission(uint8_t address) {
    destinations.push_back(address);
    WireMock::beginTransmission(address);
  }
  int endTransmission(bool stop = true) {
    if (device == 0x40) return WireMock::endTransmission(stop);
    if (device == 0x68 && frame.size() == 2 && frame[0] == 0x6A && frame[1] == 0x04) {
      fifoBytes = 0;
      lastFill = clock_us;
      ++fifoResets;
    }
    if (!frame.empty()) reg = frame[0];
    return device == 0x68 || device == 0x69 ? 0 : 2;
  }
  int requestFrom(uint8_t address, uint8_t count) {
    destinations.push_back(address);
    reply.assign(count, 0);
    replyAt = 0;
    if (address == 0x69) {
      if (reg == 0x75) reply[0] = 0x70;
      return count;
    }
    assert(address == 0x68);
    fill();
    if (reg == 0x75) reply[0] = 0x70;
    else if (reg == 0x3A) reply[0] = fifoBytes >= 512 ? 0x10 : 0;
    else if (reg == 0x72) { reply[0] = fifoBytes >> 8; reply[1] = fifoBytes & 0xff; }
    else if (reg == 0x74) {
      assert(count % 6 == 0 && count <= fifoBytes);
      for (unsigned f = 0; f < count / 6u; ++f) { reply[f * 6 + 4] = 0x10; reply[f * 6 + 5] = 0x00; }
      fifoBytes -= count;
    }
    return count;
  }
  int available() { return static_cast<int>(reply.size() - replyAt); }
  int read() { return replyAt < reply.size() ? reply[replyAt++] : 0; }
} Wire;

#include "../../../firmware/robot_iot/robot_iot.ino"

void run(uint32_t ms) {
  for (uint32_t i = 0; i < ms * 2; ++i) {
    clock_us += 500;
    loop();
  }
}

void assertSerialIsOnlyV2() {
  size_t start = 0;
  while (start < Serial.tx.size()) {
    size_t end = Serial.tx.find('\n', start);
    if (end == std::string::npos) end = Serial.tx.size();
    const std::string line = Serial.tx.substr(start, end - start);
    assert(line.empty() || line.rfind("{\"type\":\"", 0) == 0);
    start = end + 1;
  }
}

int main() {
  setup();
  // Motors are stopped before any IoT I2C access; the IoT sensor is ready and its task on core 0.
  assert(Wire.destinations.size() >= 2 && Wire.destinations[0] == 0x40 && Wire.destinations[1] == 0x40);
  assert(iot::networkReady && iot::vibReady && createdTask && createdTaskCore == 0);
  assert(std::string(kFirmware) == "doan-drive-2.1.0-iot");

  safety.beginSession(7, clock_us);
  run(2600);  // One full 400-sample window at 200 Hz.
  assert(iot::vibReady && iot::fault == iot::Fault::None);
  assert(iot::seq >= 1 && iot::queue->items.size() >= 1);
  iot::VibWindow window;
  assert(xQueueReceive(iot::queue, &window, 0) == pdTRUE);
  assert(std::fabs(window.samples[0] - 4096 * 9.80665f / 8192.0f) < 1e-4f);
  assert(window.spanMs >= 1850 && window.spanMs <= 2150);
  assert(Serial.tx.find("\"type\":\"sample\"") != std::string::npos);
  assert(Serial.tx.find("\"imu\":[") != std::string::npos);  // Robot MPU 0x69 still sampled.
  assertSerialIsOnlyV2();

  // HTTP worker: no POST without a Wi-Fi station; exactly one POST per window otherwise.
  WiFi.stations = 0;
  assert(iot::sendWindow(window) == 0 && httpPosts == 0 && iot::dropped >= 1);
  WiFi.stations = 1;
  assert(iot::sendWindow(window) == 200 && httpPosts == 1 && iot::sent == 1);
  assert(httpLastBody.rfind("{\"motor\":\"left\",\"axis\":\"z\",\"sampling_hz\":200,"
                            "\"amplitude_unit\":\"m/s2\",\"samples\":[4.90333,", 0) == 0);
  assert(std::count(httpLastBody.begin(), httpLastBody.end(), ',') == 4 + 399);

  // While a motor command is active, the vibration MPU is never addressed.
  const uint32_t reference = clock_us;
  assert(safety.arm(reference));
  assert(safety.command(200, 200, reference, reference));
  snapshot(previousLeft, previousRight);
  controlTick = clock_us;
  const size_t mark = Wire.destinations.size();
  run(60);
  assert(safety.state == drive::State::Running && iot::paused);
  for (size_t i = mark; i < Wire.destinations.size(); ++i) assert(Wire.destinations[i] != 0x68);

  // After motion ends the FIFO is restarted and acquisition continues without a fault.
  safety.stop(clock_us);
  ensureStop();
  const unsigned resets = Wire.fifoResets;
  const uint32_t before = iot::seq;
  run(2600);
  assert(Wire.fifoResets == resets + 1 && !iot::paused);
  assert(iot::vibReady && iot::fault == iot::Fault::None && iot::seq > before);
  assertSerialIsOnlyV2();
  for (const uint8_t address : Wire.destinations) assert(address == 0x40 || address == 0x68 || address == 0x69);
  std::cout << "robot_iot mock PASS\n";
}

// Runs the production sketch with address-aware I2C and no real peripherals.
#include <cassert>
#include <iostream>
#include <string>
#define Wire BaseWire
#include "../stage_02/firmware_mock/Wire.h"
#undef Wire
#include <Arduino.h>

struct AddressedWire : WireMock {
  bool mainPresent = true;
  bool iotPresent = false;
  bool readFails = false;
  uint8_t identity = 0x68;
  bool configFails = false;
  uint32_t sampleDelay = 0;
  unsigned identityReads = 0, sampleReads = 0, configWrites = 0;
  unsigned sampleIndex = 0;
  std::vector<uint8_t> destinations, motorOpcodes;

  void beginTransmission(uint8_t address) {
    destinations.push_back(address);
    WireMock::beginTransmission(address);
  }

  int endTransmission(bool stop = true) {
    if (device == 0x40) {
      motorOpcodes.push_back(frame.at(1));
      return WireMock::endTransmission(stop);
    }
    if (device == 0x68) return iotPresent ? 0 : 2;
    if (device != 0x69 || !mainPresent) return 2;
    if (frame.size() == 2) {
      ++configWrites;
      if (configFails) return 2;
    }
    return 0;
  }

  int requestFrom(uint8_t address, uint8_t count) {
    destinations.push_back(address);
    assert(address == device);
    if (address == 0x68) return iotPresent ? count : 0;
    assert(address == 0x69 && mainPresent);
    if (count == 1) {
      assert(frame == std::vector<uint8_t>{0x75});
      ++identityReads;
      return 1;
    }
    assert(count == 14 && frame == std::vector<uint8_t>{0x3B});
    ++sampleReads;
    sampleIndex = 0;
    clock_us += sampleDelay;
    return readFails ? 0 : count;
  }

  int read() {
    if (device == 0x68) return 0x70;
    if (frame == std::vector<uint8_t>{0x75}) return identity;
    if (identity == 0x70 && frame == std::vector<uint8_t>{0x3B}) {
      const uint8_t sample[] = {0x40, 0, 0xE0, 0, 0x10, 0, 0, 0, 0, 131, 0xFF, 0x7D, 0, 0};
      assert(sampleIndex < sizeof(sample));
      return sample[sampleIndex++];
    }
    return WireMock::read();
  }
} Wire;

#include "../../../firmware/robot_drive/robot_drive.ino"

bool hasImu() {
  const std::string packet(tx);
  assert(packet.find("\"type\":\"sample\"") != std::string::npos);
  return packet.find("\"imu\":[") != std::string::npos;
}

int main(int argc, char** argv) {
  assert(argc == 2);
  const std::string test = argv[1];
  Wire.mainPresent = test != "missing" && test != "iot-only";
  Wire.iotPresent = test == "iot-only" || test == "both" || test == "both-6500";
  Wire.identity = test == "wrong-model" ? 0x71 :
                  test == "main-6500" || test == "both-6500" ? 0x70 : 0x68;
  Wire.configFails = test == "config-error";
  Wire.failMotor = test == "stop-unconfirmed";
  setup();
  assert((Wire.motorOpcodes == std::vector<uint8_t>{110, 111}));
  safety.beginSession(1, clock_us);
  telemetry();
  const bool startedConfig = Wire.mainPresent && test != "wrong-model" && !Wire.failMotor;
  const bool valid = startedConfig && !Wire.configFails;
  assert(hasImu() == valid);
  assert(Wire.identityReads == unsigned(Wire.mainPresent && !Wire.failMotor));
  assert(Wire.configWrites == (valid ? 3u : startedConfig ? 1u : 0u));
  assert(Wire.sampleReads == unsigned(valid));
  if (Wire.identity == 0x70) {
    assert(std::string(tx).find(
        "\"imu\":[1.0000,-0.5000,0.2500,1.000,-1.000,0.000]") != std::string::npos);
  }
  if (Wire.failMotor) {
    const std::string packet(tx);
    assert(packet.find("\"state\":\"FAULT\"") != std::string::npos);
    assert(packet.find("\"motor_i2c\":[4,4]") != std::string::npos);
    for (const uint8_t address : Wire.destinations) assert(address == 0x40);
  }

  if (test == "read-error" || test == "imu-overrun") {
    txOffset = txSize;
    Wire.readFails = true;
    if (test == "imu-overrun") {
      const uint32_t reference = clock_us;
      assert(safety.arm(reference));
      assert(safety.command(300, 300, reference, reference));
      Wire.sampleDelay = 70000;
      clock_us = reference + 134000;
      stopped = false;
    }
    telemetry();
    assert(!hasImu() && Wire.sampleReads == 2);
    if (test == "imu-overrun") {
      assert(safety.state == drive::State::Fault && safety.reason == drive::Reason::ControlTiming);
      assert(stopped && (Wire.motorOpcodes == std::vector<uint8_t>{110, 111, 110, 111}));
    }
  }
  assert(!Wire.destinations.empty());
  for (const uint8_t address : Wire.destinations) assert(address == 0x40 || address == 0x69);
  std::cout << test << " PASS\n";
}

#pragma once
#include <cstdint>
#include <cstddef>
#include <vector>
struct WireMock {
  bool failMotor = false;
  int motorStops = 0, motorMoves = 0;
  uint8_t device = 0;
  std::vector<uint8_t> frame;
  void begin(int, int, int) {}
  void setTimeOut(int) {}
  void beginTransmission(uint8_t addr) { device = addr; frame.clear(); }
  void write(uint8_t byte) { frame.push_back(byte); }
  void write(const uint8_t* bytes, size_t length) { frame.assign(bytes, bytes + length); }
  int endTransmission(bool = true) {
    if (device != 0x40) return 0;
    if (failMotor) return 4;
    if (frame.at(1) == 110 || frame.at(1) == 111) ++motorStops;
    else ++motorMoves;
    return 0;
  }
  int requestFrom(uint8_t, uint8_t n) { return n; }
  int available() { return 0; }
  int read() { return device == 0x69 && frame == std::vector<uint8_t>{0x75} ? 0x68 : 0; }
};
inline WireMock Wire;

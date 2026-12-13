#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <string>
using std::min;
#define IRAM_ATTR
#define INPUT_PULLUP 1
#define CHANGE 1
using portMUX_TYPE = int;
#define portMUX_INITIALIZER_UNLOCKED 0
inline void portENTER_CRITICAL_ISR(int*) {}
inline void portEXIT_CRITICAL_ISR(int*) {}
inline void portENTER_CRITICAL(int*) {}
inline void portEXIT_CRITICAL(int*) {}
#define OUTPUT_OPEN_DRAIN 2
#define LOW 0
#define HIGH 1
// Tests may override GPIO reads (e.g. SDA held low); default: every pin reads LOW.
inline int (*mockDigitalRead)(int) = nullptr;
inline int digitalRead(int pin) { return mockDigitalRead ? mockDigitalRead(pin) : 0; }
inline void (*mockDigitalWrite)(int, int) = nullptr;
inline void digitalWrite(int pin, int level) { if (mockDigitalWrite) mockDigitalWrite(pin, level); }
inline void delayMicroseconds(uint32_t) {}  // clock unchanged: setup() timing stays as before
inline void pinMode(int, int) {}
inline void attachInterrupt(int, void (*)(), int) {}
inline uint32_t clock_us = 100000;
inline uint32_t micros() { return clock_us; }
struct SerialMock {
  std::deque<char> rx;
  std::string tx;
  void begin(int) {}
  int available() { return static_cast<int>(rx.size()); }
  int read() { int byte = rx.front(); rx.pop_front(); return byte; }
  int availableForWrite() { return 64; }
  size_t write(const uint8_t* ptr, size_t n) {
    tx.append(reinterpret_cast<const char*>(ptr), n);
    return n;
  }
  void feed(const std::string& input) { rx.insert(rx.end(), input.begin(), input.end()); }
};
inline SerialMock Serial;

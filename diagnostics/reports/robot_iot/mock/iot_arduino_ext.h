#pragma once
// Host stand-ins for the Arduino APIs used only by firmware/robot_iot/iot_vibration.h.
#include <Arduino.h>
#include <cstdio>
#include <string>
inline uint32_t millis() { return clock_us / 1000; }
inline void delay(uint32_t ms) { clock_us += ms * 1000; }
struct String {
  std::string s;
  String() = default;
  String(const char* text) : s(text) {}
  String(float value, int digits) { char b[32]; snprintf(b, sizeof b, "%.*f", digits, value); s = b; }
  bool reserve(size_t n) { s.reserve(n); return true; }
  String& operator=(const char* text) { s = text; return *this; }
  String& operator+=(char c) { s += c; return *this; }
  String& operator+=(const char* text) { s += text; return *this; }
  String& operator+=(const String& other) { s += other.s; return *this; }
};
struct IPAddress { IPAddress(int, int, int, int) {} };

#pragma once
#include "iot_arduino_ext.h"
constexpr int WIFI_AP = 2;
struct WiFiMock {
  bool apOk = true;
  int stations = 0;
  void mode(int) {}
  bool softAPConfig(const IPAddress&, const IPAddress&, const IPAddress&) { return apOk; }
  bool softAP(const char*, const char*) { return apOk; }
  int softAPgetStationNum() { return stations; }
};
inline WiFiMock WiFi;
struct WiFiClient {};

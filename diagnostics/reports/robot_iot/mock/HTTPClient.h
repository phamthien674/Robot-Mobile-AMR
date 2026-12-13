#pragma once
#include "WiFi.h"
inline int httpPosts = 0;
inline std::string httpLastBody;
struct HTTPClient {
  bool begin(WiFiClient&, const char*) { return true; }
  void setConnectTimeout(int) {}
  void setTimeout(int) {}
  void addHeader(const char*, const char*) {}
  int POST(const String& body) { ++httpPosts; httpLastBody = body.s; return 200; }
  void end() {}
};

#pragma once
// IoT part of the shared Robot+IoT firmware, ported from ESP32_Robot_Left_IoT.ino
// (SHA256 8aca72a5...). Kept: Wi-Fi SoftAP, MPU6500 0x68 FIFO at 200 Hz, 400-sample
// windows POSTed to IOT_URL. Removed by design: HTTP motor control, MKE library,
// x4 encoders and all Serial output (the Robot USB v2 protocol owns Serial).
#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <Wire.h>
#include <cstring>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/task.h>
#include "iot_secrets.h"

#define DOAN_WITH_IOT 1

namespace iot {
const IPAddress kApIp(192, 168, 200, 165), kApGateway(192, 168, 200, 165), kApMask(255, 255, 255, 0);
constexpr uint8_t kVibAddr = 0x68;  // AD0 LOW. The Robot MPU at 0x69 is never touched here.
constexpr char kAxis = 'z';         // keep fixed during dataset collection
constexpr unsigned kWindow = 400;
constexpr float kScale = 9.80665f / 8192.0f;  // +/-4 g
static_assert(kAxis == 'x' || kAxis == 'y' || kAxis == 'z', "Invalid axis");

enum class Fault : uint8_t { None, InitFailed, I2cRead, FifoOverflow, NoSamples, FifoRead, FifoStatus };

struct VibWindow {
  float samples[kWindow];
  uint32_t seq;
  uint32_t spanMs;
};

QueueHandle_t queue = nullptr;
VibWindow window;
bool networkReady = false, vibReady = false, clipped = false, paused = false;
unsigned index = 0;
uint32_t seq = 0, startMs = 0, lastPoll = 0, lastData = 0;
volatile Fault fault = Fault::None;
volatile uint32_t dropped = 0, sent = 0;
volatile int lastHttp = 0;

bool write(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(kVibAddr);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool read(uint8_t reg, uint8_t* data, uint8_t len) {
  Wire.beginTransmission(kVibAddr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(kVibAddr, len) != len) return false;
  for (unsigned i = 0; i < len; ++i) data[i] = uint8_t(Wire.read());
  return true;
}

bool init() {
  uint8_t id = 0;
  if (!read(0x75, &id, 1) || id != 0x70) return false;
  // Reset only the vibration MPU; nominal 1 kHz / (1+4) = 200 Hz.
  if (!write(0x6B, 0x80)) return false;
  delay(100);
  if (!write(0x6B, 0x01) || !write(0x6C, 0x00)) return false;
  delay(100);
  if (!write(0x1A, 0x43) || !write(0x1B, 0x00) || !write(0x19, 4) || !write(0x1C, 0x08) ||
      !write(0x1D, 0x03)) return false;  // accel DLPF 41 Hz
  delay(100);
  // FIFO stop-on-full; accel XYZ only, six bytes per frame.
  if (!write(0x23, 0) || !write(0x6A, 0) || !write(0x6A, 0x04) || !write(0x38, 0x10)) return false;
  uint8_t status;
  if (!read(0x3A, &status, 1)) return false;
  return write(0x6A, 0x40) && write(0x23, 0x08);
}

// One POST per window. Runs on the network task; never touches Wire, Serial or motor state.
int sendWindow(const VibWindow& item) {
  if (WiFi.softAPgetStationNum() == 0) {
    ++dropped;
    return 0;
  }
  String body;
  if (!body.reserve(6500)) {
    ++dropped;
    return 0;
  }
  body = "{\"motor\":\"left\",\"axis\":\"";
  body += kAxis;
  body += "\",\"sampling_hz\":200,\"amplitude_unit\":\"m/s2\",\"samples\":[";
  for (unsigned i = 0; i < kWindow; ++i) {
    if (i) body += ',';
    body += String(item.samples[i], 5);
  }
  body += "]}";
  WiFiClient client;
  HTTPClient http;
  int code = -1;
  if (http.begin(client, IOT_URL)) {
    http.setConnectTimeout(700);
    http.setTimeout(1800);
    http.addHeader("Content-Type", "application/json");
    http.addHeader("X-IoT-Token", IOT_TOKEN);
    code = http.POST(body);  // Single attempt: no duplicate windows after ambiguous failures.
    http.end();
  }
  lastHttp = code;
  if (code >= 200 && code < 300) ++sent;
  return code;
}

void sendTask(void*) {
  static VibWindow item;
  for (;;) {
    if (xQueueReceive(queue, &item, portMAX_DELAY) == pdTRUE) sendWindow(item);
  }
}

void disable(Fault why) {
  vibReady = false;
  index = 0;
  fault = why;  // Like the original sketch: stay off until reset; do not keep probing the bus.
}

void begin() {
  if (strncmp(IOT_TOKEN, "CHANGE_ME", 9) == 0 || strlen(IOT_TOKEN) < 16) return;
  queue = xQueueCreate(3, sizeof(VibWindow));
  if (!queue) return;
  if (xTaskCreatePinnedToCore(sendTask, "vib_http", 8192, nullptr, 1, nullptr, 0) != pdPASS) {
    vQueueDelete(queue);
    queue = nullptr;
    return;
  }
  vibReady = init();
  if (!vibReady) fault = Fault::InitFailed;
  lastData = millis();
}

// Restart the FIFO after a motor-active pause so stale samples never join a window.
void resume(uint32_t now) {
  paused = false;
  index = 0;
  if (!write(0x6A, 0x04) || !write(0x6A, 0x40)) return disable(Fault::I2cRead);
  lastData = lastPoll = now;
}

void tick() {
  if (!vibReady) return;
  const uint32_t now = millis();
  if (paused) return resume(now);
  if (now - lastPoll < 8) return;
  lastPoll = now;
  uint8_t status, count[2];
  if (!read(0x3A, &status, 1) || !read(0x72, count, 2)) return disable(Fault::I2cRead);
  const unsigned bytes = (unsigned(count[0] & 0x1F) << 8) | count[1];
  if ((status & 0x10) || bytes >= 500) return disable(Fault::FifoOverflow);
  unsigned frames = bytes / 6;
  if (!frames) {
    if (now - lastData > 100) disable(Fault::NoSamples);
    return;
  }
  if (frames > 4) frames = 4;  // bounded I2C work per tick
  uint8_t data[24];
  if (!read(0x74, data, uint8_t(frames * 6))) return disable(Fault::FifoRead);
  if (!read(0x3A, &status, 1) || (status & 0x10)) return disable(Fault::FifoStatus);
  lastData = millis();
  const unsigned offset = kAxis == 'x' ? 0 : kAxis == 'y' ? 2 : 4;
  for (unsigned f = 0; f < frames; ++f) {
    if (index == 0) {
      startMs = now;
      clipped = false;
    }
    const unsigned i = f * 6 + offset;
    const int16_t raw = int16_t((uint16_t(data[i]) << 8) | data[i + 1]);
    if (raw <= -32760 || raw >= 32760) clipped = true;
    window.samples[index++] = raw * kScale;
    if (index == kWindow) {
      window.seq = ++seq;
      window.spanMs = now - startMs;
      if (clipped || window.spanMs < 1850 || window.spanMs > 2150 ||
          xQueueSend(queue, &window, 0) != pdTRUE) ++dropped;
      index = 0;
    }
  }
}
}  // namespace iot

inline void iotSetup() {
  WiFi.mode(WIFI_AP);
  iot::networkReady = WiFi.softAPConfig(iot::kApIp, iot::kApGateway, iot::kApMask) &&
                      WiFi.softAP(AP_SSID, AP_PASSWORD);
  if (iot::networkReady) iot::begin();
}

// Called from loop(). Skips all vibration I2C while a motor command may be active.
inline void iotTick(bool motorActive) {
  if (motorActive) {
    if (iot::vibReady) iot::paused = true;
    return;
  }
  iot::tick();
}

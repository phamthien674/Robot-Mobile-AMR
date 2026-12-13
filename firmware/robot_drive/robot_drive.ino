#include <Arduino.h>
#include <Wire.h>
#include <driver/i2c.h>
#include <esp_system.h>
#include <cerrno>
#include <cstring>
#include "drive_safety.h"

constexpr uint8_t kDriverAddress = 0x40, kMotorRegion = 0x05;
constexpr uint8_t kImu = 0x69;
constexpr uint8_t kMpu6050Identity = 0x68;  // WHO_AM_I does not include AD0.
constexpr uint8_t kMpu6500Identity = 0x70;
constexpr int kLeftA = 4, kLeftB = 5, kRightA = 6, kRightB = 7;
constexpr int kLeftForwardSign = 1, kRightForwardSign = -1;
constexpr int kLeftEncoderSign = -1, kRightEncoderSign = 1;
constexpr uint16_t kWireTimeoutMs = 20;
constexpr uint32_t kI2cBudgetUs = 1000u * kWireTimeoutMs;
constexpr uint32_t kStopReserveUs = 2 * kI2cBudgetUs + 5000u;
// Every run command is a timed MKE-M18 pulse (duration_ms << 16 | speed): the driver itself
// ends it without further I2C traffic. A PWM write is admitted only while the command is
// younger than kWatchdogUs - (kI2cBudgetUs + kStopReserveUs); if that write completes within
// kI2cBudgetUs, the pulse it starts ends by the 200 ms deadline even when the loop is late
// and the software STOP misses it. Expiry behaviour of the real module is UNVERIFIED.
constexpr uint16_t kPulseMs = 40;
// Controller and telemetry PWM are percent of full scale (|pwm| <= 100). The MKE-M18 speed
// field is 0..255 (README: payload = (duration_ms << 16) | speed, speed 0-255). Up to 2.0.5
// the percent value was sent unscaled, so PWM 100 % drove the motor at 39 %.
constexpr uint8_t driverSpeed(int percent) {
  return static_cast<uint8_t>((percent < 0 ? 0 : percent > 100 ? 100 : percent) * 255 / 100);
}
static_assert(driverSpeed(100) == 255 && driverSpeed(0) == 0 && driverSpeed(28) == 71, "percent to 0..255");
// CONTROL_TIMING cause, reported in telemetry "ct" (reset on ARM): which check fired.
enum TimingCause : uint8_t { kTimingNone = 0, kTimingMotorI2c = 1, kTimingImuI2c = 2,
                             kTimingSerialBacklog = 3, kTimingControlPeriod = 4 };
static_assert(drive::kWatchdogUs - (kI2cBudgetUs + kStopReserveUs) + kI2cBudgetUs +
                  1000u * kPulseMs <= drive::kWatchdogUs,
              "a timed pulse admitted at the reserve boundary must end by the deadline");
static_assert(kPulseMs >= 2 * 20, "pulse must cover two 20 ms control periods");
constexpr uint32_t kProtocol = 2;
#ifndef DOAN_FIRMWARE_NAME
#define DOAN_FIRMWARE_NAME "doan-drive-2.0.9"
#endif
constexpr char kFirmware[] = DOAN_FIRMWARE_NAME;
#ifndef DOAN_WITH_IOT
// Robot-only build: the shared-board IoT hooks do nothing.
inline void iotSetup() {}
inline void iotTick(bool) {}
#endif
portMUX_TYPE encoderLock = portMUX_INITIALIZER_UNLOCKED;
volatile uint32_t leftCount = 0, rightCount = 0;
drive::Safety safety;
uint32_t bootId, txSequence = 0, controlTick = 0, previousLeft = 0, previousRight = 0;
bool stopped = false;
uint32_t lastStopAttempt = 0;
int motorResult[2] = {-1, -1};
int lastAckPwm[2] = {0, 0};
bool haveMotorAck[2] = {false, false};
// Complete command lines waiting for loop(). Up to 2.0.7 there was one slot: a second line
// (e.g. a SYNC 'P' next to a 'V') completed by a nested readCommands() before loop() handled
// the first was dropped (2026-12-06 15:18 bench: WATCHDOG while V was being sent).
constexpr uint8_t kQueueLines = 4;
char queuedLine[kQueueLines][96];
uint32_t queuedAt[kQueueLines];
uint8_t queueHead = 0, queueCount = 0;
uint32_t droppedLines = 0;  // complete lines lost because the queue was full (telemetry "drop")
int busRecovery = 0;        // SCL pulses at boot to free SDA; -1 = SDA still low (telemetry "bus")
constexpr int kSda = 8, kScl = 9;
inline void clearQueue() { queueHead = queueCount = 0; }
inline bool commandPending() { return queueCount != 0; }
char tx[768];
uint8_t timingCause = kTimingNone;
uint32_t motorMaxUs = 0, imuMaxUs = 0;  // longest motor write / IMU read since ARM
size_t txSize = 0, txOffset = 0;

void IRAM_ATTR countLeft() {
  portENTER_CRITICAL_ISR(&encoderLock);
  leftCount += digitalRead(kLeftA) == digitalRead(kLeftB) ? 1u : UINT32_MAX;
  portEXIT_CRITICAL_ISR(&encoderLock);
}

void IRAM_ATTR countRight() {
  portENTER_CRITICAL_ISR(&encoderLock);
  rightCount += digitalRead(kRightA) == digitalRead(kRightB) ? 1u : UINT32_MAX;
  portEXIT_CRITICAL_ISR(&encoderLock);
}

void snapshot(uint32_t& left, uint32_t& right) {
  portENTER_CRITICAL(&encoderLock);
  left = leftCount;
  right = rightCount;
  portEXIT_CRITICAL(&encoderLock);
}

bool configureImu() {
  Wire.beginTransmission(kImu);
  Wire.write(uint8_t{0x75});  // WHO_AM_I
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(kImu, uint8_t{1}) != 1) return false;
  const int identity = Wire.read();
  if (identity != kMpu6050Identity && identity != kMpu6500Identity) return false;

  // Both models share these registers and the ±2 g / ±250 degrees/s scales.
  for (uint8_t reg : {0x6B, 0x1B, 0x1C}) {
    Wire.beginTransmission(kImu);
    Wire.write(reg);
    Wire.write(uint8_t{0});
    if (Wire.endTransmission() != 0) return false;
  }
  return true;
}

void readCommands();
void enforceStop(uint32_t now);

int sendMotorCommand(int wheel, uint8_t command, uint32_t payload, int pwm) {
  const uint8_t frame[] = {
      kMotorRegion, command,
      static_cast<uint8_t>(payload >> 24),
      static_cast<uint8_t>(payload >> 16),
      static_cast<uint8_t>(payload >> 8),
      static_cast<uint8_t>(payload),
  };
  // Wire initializes I2C0. Only this loop uses it. Hand the built packet to
  // IDF with a finite timeout immediately after the final admission check.
  if (pwm != 0 && !safety.motionHasBudget(micros(), kI2cBudgetUs + kStopReserveUs)) return -1;
  const auto result = i2c_master_write_to_device(I2C_NUM_0, kDriverAddress, frame, sizeof(frame),
                                                pdMS_TO_TICKS(kWireTimeoutMs));
  motorResult[wheel] = result == ESP_OK ? 0 : result == ESP_FAIL ? 2 : result == ESP_ERR_TIMEOUT ? 5 : 4;
  if (motorResult[wheel] == 0) {
    lastAckPwm[wheel] = pwm * (wheel == 0 ? kLeftForwardSign : kRightForwardSign);
    haveMotorAck[wheel] = true;
  }
  return motorResult[wheel];
}

bool stopMotors() {
  const bool left = sendMotorCommand(0, 110, 0, 0) == 0;
  const bool right = sendMotorCommand(1, 111, 0, 0) == 0;
  return left && right;
}

void ensureStop() {
  clearQueue();
  stopped = stopMotors();
  lastStopAttempt = micros();
  if (!stopped) safety.fault(drive::Reason::I2c, lastStopAttempt);
}

bool writeWheel(int wheel, int pwm, uint8_t cw, uint8_t ccw, uint8_t stop) {
  const auto before = micros();
  if (safety.watchdog(before, kStopReserveUs + kI2cBudgetUs)) {
    ensureStop();
    return false;
  }
  if (safety.state != drive::State::Running) return false;
  stopped = false;
  const uint32_t pulse = pwm == 0 ? 0 : (static_cast<uint32_t>(kPulseMs) << 16) | driverSpeed(abs(pwm));
  const int result = sendMotorCommand(wheel, pwm == 0 ? stop : pwm > 0 ? cw : ccw, pulse, pwm);
  if (result != 0) {
    if (result < 0) safety.watchdog(micros(), kStopReserveUs + kI2cBudgetUs);
    else safety.fault(drive::Reason::I2c, micros());
    ensureStop();
    return false;
  }
  const uint32_t took = micros() - before;
  if (took > motorMaxUs) motorMaxUs = took;
  if (took > kI2cBudgetUs) {
    timingCause = kTimingMotorI2c;
    safety.fault(drive::Reason::ControlTiming, micros());
    ensureStop();
    return false;
  }
  enforceStop(micros());
  readCommands();  // Observe a queued stop byte before touching the next wheel.
  enforceStop(micros());
  return safety.state == drive::State::Running;
}

const char* stateName() {
  switch (safety.state) {
    case drive::State::Disarmed: return "DISARMED";
    case drive::State::Armed: return "ARMED";
    case drive::State::Running: return "RUNNING";
    case drive::State::Estop: return "ESTOP";
    case drive::State::Fault: return "FAULT";
  }
  return "FAULT";
}

const char* reasonName() {
  switch (safety.reason) {
    case drive::Reason::Boot: return "BOOT";
    case drive::Reason::Session: return "SESSION";
    case drive::Reason::Manual: return "MANUAL";
    case drive::Reason::Watchdog: return "WATCHDOG";
    case drive::Reason::Emergency: return "ESTOP";
    case drive::Reason::Cleared: return "CLEARED";
    case drive::Reason::LeftEncoder: return "LEFT_ENCODER_OR_STALL";
    case drive::Reason::RightEncoder: return "RIGHT_ENCODER_OR_STALL";
    case drive::Reason::I2c: return "MOTOR_I2C";
    case drive::Reason::ControlTiming: return "CONTROL_TIMING";
    case drive::Reason::None: return "NONE";
  }
  return "UNKNOWN";
}

void queueTx(int size) {
  txOffset = 0;
  txSize = size > 0 && static_cast<size_t>(size) < sizeof(tx) ? size : 0;
}

void flushTx() {
  const int capacity = Serial.availableForWrite();
  if (txOffset >= txSize || capacity <= 0) return;
  const size_t length = min(txSize - txOffset, static_cast<size_t>(min(capacity, 64)));
  txOffset += Serial.write(reinterpret_cast<const uint8_t*>(tx + txOffset), length);
}

void reply(char kind, uint32_t challenge) {
  // A leading LF discards a partially sent telemetry frame before this reply.
  queueTx(snprintf(tx, sizeof(tx),
      "\n{\"type\":\"%s\",\"v\":%u,\"fw\":\"%s\",\"boot\":%u,"
      "\"session\":%u,\"challenge\":%u,\"us\":%u}\n",
      kind == 'H' ? "hello" : "sync", kProtocol, kFirmware, bootId, safety.session,
      challenge, static_cast<uint32_t>(micros())));
}

void telemetry() {
  if (!safety.session || txOffset < txSize) return;
  uint32_t left, right;
  snapshot(left, right);
  const uint32_t now = micros();
  char imu[112] = "null";
  // Do not retry multi-transaction configuration while driving.
  static bool ready = false;
  if (!ready && stopped && safety.state != drive::State::Running) ready = configureImu();
  const bool moving = safety.state == drive::State::Running;
  if (ready && (moving ? safety.motionHasBudget(micros(), kI2cBudgetUs + kStopReserveUs) : stopped)) {
    const auto imuStart = micros();
    Wire.beginTransmission(kImu);
    Wire.write(uint8_t{0x3B});
    ready = Wire.endTransmission(false) == 0 && Wire.requestFrom(kImu, uint8_t{14}) == 14;
    const uint32_t imuTook = micros() - imuStart;
    if (imuTook > imuMaxUs) imuMaxUs = imuTook;
    if (moving && imuTook > kI2cBudgetUs) {
      timingCause = kTimingImuI2c;
      safety.fault(drive::Reason::ControlTiming, micros());
      ensureStop();
    }
    enforceStop(micros());
    readCommands();
    if (ready) {
      int16_t raw[7];
      for (auto& value : raw) {
        const uint16_t high = Wire.read();
        value = static_cast<int16_t>((high << 8) | Wire.read());
      }
      snprintf(imu, sizeof(imu), "[%.4f,%.4f,%.4f,%.3f,%.3f,%.3f]",
               raw[0] / 16384.0, raw[1] / 16384.0, raw[2] / 16384.0,
               raw[4] / 131.0, raw[5] / 131.0, raw[6] / 131.0);
    } else {
      while (Wire.available()) Wire.read();
    }
  }
  char ack[2][12] = {"null", "null"};
  for (int wheel = 0; wheel < 2; ++wheel)
    if (haveMotorAck[wheel]) snprintf(ack[wheel], sizeof(ack[wheel]), "%d", lastAckPwm[wheel]);
  queueTx(snprintf(tx, sizeof(tx),
      "{\"type\":\"sample\",\"v\":%u,\"boot\":%u,\"session\":%u,\"seq\":%u,\"us\":%u,"
      "\"left\":%d,\"right\":%d,\"imu\":%s,\"state\":\"%s\",\"reason\":\"%s\","
      "\"arm_seq\":%u,\"target\":[%.3f,%.3f],\"actual\":[%.3f,%.3f],"
      "\"pwm\":[%d,%d],\"integral\":[%.4f,%.4f],\"motor_ack_pwm\":[%s,%s],\"motor_i2c\":[%d,%d],"
      "\"ct\":%u,\"i2c_max_us\":%u,\"imu_max_us\":%u,\"drop\":%u,\"bus\":%d}\n",
      kProtocol, bootId, safety.session, ++txSequence, now, drive::signedCount(left),
      drive::signedCount(right), imu, stateName(), reasonName(), safety.armSequence(), safety.left.target,
      safety.right.target, safety.left.measured, safety.right.measured,
      safety.left.pwm, safety.right.pwm, safety.left.integral, safety.right.integral,
      ack[0], ack[1], motorResult[0], motorResult[1],
      static_cast<unsigned>(timingCause), static_cast<unsigned>(motorMaxUs), static_cast<unsigned>(imuMaxUs),
      static_cast<unsigned>(droppedLines), busRecovery));
}

bool readUint(const char* field, uint32_t& result) {
  if (!field || !*field) return false;
  uint64_t number = 0;
  for (const char* c = field; *c; ++c) {
    if (*c < '0' || *c > '9') return false;
    number = number * 10 + (*c - '0');
    if (number > UINT32_MAX) return false;
  }
  result = static_cast<uint32_t>(number);
  return true;
}

bool readFloat(const char* field, float& result) {
  if (!field || !*field) return false;
  char* end;
  errno = 0;
  result = strtof(field, &end);
  return !errno && end != field && !*end && std::isfinite(result);
}

uint32_t randomId(uint32_t exclude = 0) {
  uint32_t id;
  do { id = esp_random(); } while (!id || id == exclude);
  return id;
}

void handleLine(char* line, uint32_t now) {
  char* fields[6] = {line};
  size_t count = 1;
  for (char* c = line; *c; ++c) {
    if (*c != ',') continue;
    if (count == 6) return;
    *c = 0;
    fields[count++] = c + 1;
  }
  if (strlen(fields[0]) != 1) return;
  const char op = fields[0][0];
  uint32_t id, seq, tick;
  if (count == 3 && readUint(fields[1], id) && readUint(fields[2], seq)) {
    if (op == 'H' && id == kProtocol && seq) {
      safety.beginSession(randomId(safety.session), now);
      if (!stopped) ensureStop();
      reply('H', seq);
    } else if (op == 'P' && id && id == safety.session && seq) {
      reply('P', seq);
    }
    return;
  }
  if ((count != 4 && count != 6) || !readUint(fields[1], id) ||
      !readUint(fields[2], seq) || !readUint(fields[3], tick) ||
      !safety.accept(id, seq, tick, now)) return;
  if (op == 'V' && count == 6) {
    float l, r;
    const bool parsed = readFloat(fields[4], l) && readFloat(fields[5], r);
    const auto commitAt = micros();
    // Parsing may straddle the previous motion window under preemption.
    // Revoke expired authority before a fresh reference can replace it.
    if (safety.watchdog(commitAt, kStopReserveUs)) {
      ensureStop();
      return;
    }
    const bool wasRunning = safety.state == drive::State::Running;
    if (!parsed || !safety.command(l, r, tick, commitAt)) {
      if (wasRunning) {
        safety.disarm(commitAt);
        ensureStop();
      }
      return;
    }
    if (wasRunning && safety.state != drive::State::Running) ensureStop();
    if (!wasRunning && safety.state == drive::State::Running) {
      snapshot(previousLeft, previousRight);
      controlTick = micros();
    }
  } else if (count == 4) {
    switch (op) {
      case 'A':
        if (safety.state == drive::State::Disarmed) {
          if (!stopped) ensureStop();
          const auto armedAt = micros();
          if (stopped && armedAt - tick <= drive::kCommandAgeUs && safety.arm(armedAt)) {
            timingCause = kTimingNone;
            motorMaxUs = imuMaxUs = 0;
          }
        }
        break;
      case 'C':
        if (safety.state == drive::State::Fault || safety.state == drive::State::Estop) {
          ensureStop();
          const auto clearedAt = micros();
          if (stopped && clearedAt - tick <= drive::kCommandAgeUs) safety.clear(clearedAt);
        }
        break;
    }
  }
}

void readCommands() {
  static char line[96];
  static size_t length = 0;
  static uint32_t started = 0;
  static bool discard = false;
  if (length && micros() - started > 50000u) { length = 0; discard = true; }
  int n = 0;
  for (; n < 96 && Serial.available(); ++n) {
    const int c = Serial.read();
    const uint32_t now = micros();
    // Stop-only bytes are accepted during partial frames and without a session.
    if (c == '!' || c == '~' || c == '^') {
      const bool wasRunning = safety.state == drive::State::Running;
      clearQueue();
      length = 0;
      discard = false;
      if (c == '!') safety.estop(now);
      else if (c == '~') safety.disarm(now);
      else safety.stop(now);
      if (!stopped && (wasRunning || now - lastStopAttempt >= kI2cBudgetUs)) ensureStop();
      return;
    } else if (c == '\n') {
      if (!discard && length) {
        if (queueCount < kQueueLines) {
          const uint8_t slot = (queueHead + queueCount) % kQueueLines;
          line[length] = 0;
          memcpy(queuedLine[slot], line, length + 1);
          queuedAt[slot] = now;
          ++queueCount;
        } else {
          ++droppedLines;
        }
      }
      length = 0;
      discard = false;
    } else if (!discard && c >= 32 && c <= 126 && length < sizeof(line) - 1) {
      if (!length) started = now;
      line[length++] = c;
    } else {
      length = 0;
      discard = true;
    }
  }
  // Backlog = a full 96-byte batch read and still more queued. A byte that lands just after
  // the buffer was drained is normal line-rate arrival (2.0.6 bench FAULT ct=3, 15:01).
  if (n == 96 && Serial.available() && safety.state == drive::State::Running) {
    timingCause = kTimingSerialBacklog;
    safety.fault(drive::Reason::ControlTiming, micros());
    ensureStop();
  }
}

void enforceStop(uint32_t now) {
  const bool expired = safety.watchdog(now, kStopReserveUs);
  if (expired || (safety.state != drive::State::Running && !stopped &&
                  now - lastStopAttempt >= kI2cBudgetUs)) {
    ensureStop();
  }
}

void updateSpeed(uint32_t now) {
  const uint32_t dt = now - controlTick;
  if (dt < 20000u) return;
  if (safety.state == drive::State::Running && dt > drive::Limits{}.maxControlDtUs)
    timingCause = kTimingControlPeriod;  // Safety::step faults on this period
  uint32_t l, r;
  snapshot(l, r);
  const float scale = 1000000.f / dt;
  const float leftSpeed = static_cast<float>(drive::signedCount(l - previousLeft)) * kLeftEncoderSign * scale;
  const float rightSpeed = static_cast<float>(drive::signedCount(r - previousRight)) * kRightEncoderSign * scale;
  previousLeft = l;
  previousRight = r;
  controlTick = now;
  if (safety.state != drive::State::Running) {
    safety.left.measured = std::fabs(leftSpeed) <= 2400.f ? leftSpeed : 0.f;
    safety.right.measured = std::fabs(rightSpeed) <= 2400.f ? rightSpeed : 0.f;
    return;
  }
  safety.step(leftSpeed, rightSpeed, dt, now);
  if (safety.state != drive::State::Running) {
    ensureStop();
    return;
  }
  if (writeWheel(0, safety.left.pwm * kLeftForwardSign, 106, 107, 110))
    writeWheel(1, safety.right.pwm * kRightForwardSign, 108, 109, 111);
}

// A slave left mid-byte by an ESP32 reset can hold SDA low; then 0x40 and 0x69 both fail until
// USB power is cycled (seen 2026-12-06 after flashing). Clock SCL until SDA is released (at most
// 9 pulses), then send STOP. Returns the pulses used, or -1 if SDA is still low.
int recoverI2cBus() {
  pinMode(kSda, INPUT_PULLUP);
  pinMode(kScl, OUTPUT_OPEN_DRAIN);
  digitalWrite(kScl, HIGH);
  delayMicroseconds(10);
  int pulses = 0;
  while (digitalRead(kSda) == LOW && pulses < 9) {
    digitalWrite(kScl, LOW);
    delayMicroseconds(10);
    digitalWrite(kScl, HIGH);
    delayMicroseconds(10);
    ++pulses;
  }
  const bool released = digitalRead(kSda) != LOW;
  if (released) {  // START then STOP resets every slave's bus state machine
    pinMode(kSda, OUTPUT_OPEN_DRAIN);
    digitalWrite(kSda, LOW);
    delayMicroseconds(10);
    digitalWrite(kSda, HIGH);
    delayMicroseconds(10);
  }
  pinMode(kSda, INPUT_PULLUP);
  pinMode(kScl, INPUT_PULLUP);
  return released ? pulses : -1;
}

void setup() {
  Serial.begin(115200);
  busRecovery = recoverI2cBus();
  Wire.begin(8, 9, 100000);
  Wire.setTimeOut(kWireTimeoutMs);
  bootId = randomId();
  ensureStop();
  pinMode(kLeftA, INPUT_PULLUP);
  pinMode(kLeftB, INPUT_PULLUP);
  pinMode(kRightA, INPUT_PULLUP);
  pinMode(kRightB, INPUT_PULLUP);
  attachInterrupt(kLeftA, countLeft, CHANGE);
  attachInterrupt(kRightA, countRight, CHANGE);
  iotSetup();  // After the motors are stopped.
}

void loop() {
  enforceStop(micros());
  readCommands();
  enforceStop(micros());
  // Oldest first. handleLine may stop the motors, which clears the rest of the queue.
  while (queueCount) {
    const uint8_t slot = queueHead;
    queueHead = (queueHead + 1) % kQueueLines;
    --queueCount;
    const auto now = micros();
    if (now - queuedAt[slot] <= 50000u) handleLine(queuedLine[slot], now);
    enforceStop(micros());
  }
  enforceStop(micros());
  updateSpeed(micros());
  static uint32_t lastReport = 0;
  const uint32_t now = micros();
  if (now - lastReport >= 20000u) {
    lastReport = now;
    telemetry();
  }
  enforceStop(micros());
  readCommands();
  enforceStop(micros());
  // IoT I2C work never runs while a motor command may be active.
  iotTick(safety.state == drive::State::Running);
  flushTx();
  enforceStop(micros());
}

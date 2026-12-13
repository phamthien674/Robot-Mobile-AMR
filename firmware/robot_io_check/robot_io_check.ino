#include <Arduino.h>
#include <Wire.h>

constexpr int kSda = 8;
constexpr int kScl = 9;
constexpr int kLeftA = 4;
constexpr int kLeftB = 5;
constexpr int kRightA = 6;
constexpr int kRightB = 7;
constexpr uint8_t kMotorDriverAddress = 0x40;
constexpr uint8_t kImuAddress = 0x69;
constexpr uint8_t kWhoAmIRegister = 0x75;
constexpr uint8_t kMpu6050Identity = 0x68;
constexpr uint8_t kPowerManagementRegister = 0x6B;
constexpr uint8_t kSampleRegister = 0x3B;

portMUX_TYPE encoderLock = portMUX_INITIALIZER_UNLOCKED;
volatile int32_t leftCount = 0;
volatile int32_t rightCount = 0;
bool busReady = false;

void IRAM_ATTR countLeft() {
  portENTER_CRITICAL_ISR(&encoderLock);
  leftCount += digitalRead(kLeftA) == digitalRead(kLeftB) ? 1 : -1;
  portEXIT_CRITICAL_ISR(&encoderLock);
}

void IRAM_ATTR countRight() {
  portENTER_CRITICAL_ISR(&encoderLock);
  rightCount += digitalRead(kRightA) == digitalRead(kRightB) ? 1 : -1;
  portEXIT_CRITICAL_ISR(&encoderLock);
}

unsigned probeAddress(uint8_t address) {
  Wire.beginTransmission(address);
  return Wire.endTransmission();
}

int readImuRegisters(uint8_t reg, uint8_t *data, uint8_t length) {
  // Set the register pointer for a repeated-start read. Do not write any register value.
  Wire.beginTransmission(kImuAddress);
  Wire.write(reg);
  const int addressPhase = Wire.endTransmission(false);
  if (addressPhase) return -addressPhase;
  const uint8_t received = Wire.requestFrom(kImuAddress, length);
  for (unsigned i = 0; i < received; ++i) {
    data[i] = static_cast<uint8_t>(Wire.read());
  }
  return received;
}

void reportImu() {
  const unsigned addressStatus = probeAddress(kImuAddress);
  Serial.printf("mpu_addr=0x%02X mpu_probe_status=%u",
                static_cast<unsigned>(kImuAddress), addressStatus);
  if (addressStatus != 0) return;

  uint8_t identity = 0;
  const int identityLength = readImuRegisters(kWhoAmIRegister, &identity, 1);
  Serial.printf(" whoami_bytes=%d", identityLength);
  if (identityLength != 1) return;
  Serial.printf(" whoami=0x%02X", static_cast<unsigned>(identity));
  if (identity != kMpu6050Identity) return;

  uint8_t power = 0;
  const int powerLength = readImuRegisters(kPowerManagementRegister, &power, 1);
  Serial.printf(" pwr_bytes=%d", powerLength);
  if (powerLength == 1) {
    Serial.printf(" pwr_mgmt_1=0x%02X sleep=%u",
                  static_cast<unsigned>(power), static_cast<unsigned>((power >> 6) & 1));
  }
  uint8_t sample[14];
  Serial.printf(" burst_bytes=%d", readImuRegisters(kSampleRegister, sample, sizeof(sample)));
}

void setup() {
  Serial.begin(115200);
  busReady = Wire.begin(kSda, kScl, 100000);
  Wire.setTimeOut(20);
  Serial.printf("robot-io-check-mpu-v1 bus=%s SDA=%d SCL=%d\n",
                busReady ? "OK" : "INIT_FAILED", kSda, kScl);
  pinMode(kLeftA, INPUT_PULLUP);
  pinMode(kLeftB, INPUT_PULLUP);
  pinMode(kRightA, INPUT_PULLUP);
  pinMode(kRightB, INPUT_PULLUP);
  attachInterrupt(kLeftA, countLeft, CHANGE);
  attachInterrupt(kRightA, countRight, CHANGE);
}

void loop() {
  if (!busReady) {
    delay(500);
    return;
  }
  portENTER_CRITICAL(&encoderLock);
  const int32_t left = leftCount;
  const int32_t right = rightCount;
  portEXIT_CRITICAL(&encoderLock);

  Serial.printf("robot-io-check-mpu-v1 mke_probe_status=%u ", probeAddress(kMotorDriverAddress));
  reportImu();
  Serial.printf(" enc_left=%ld enc_right=%ld\n",
                static_cast<long>(left), static_cast<long>(right));
  delay(500);
}

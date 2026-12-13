#pragma once
#include <cstddef>
#include <cstdint>

constexpr unsigned I2C_NUM_0 = 0;
constexpr int ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_TIMEOUT = 0x107;
constexpr unsigned pdMS_TO_TICKS(unsigned ms) { return ms; }

inline int i2c_master_write_to_device(unsigned, uint8_t address, const uint8_t* buffer,
                                      size_t size, unsigned) {
  Wire.beginTransmission(address);
  Wire.write(buffer, size);
  const auto status = Wire.endTransmission();
  if (status == 0) return ESP_OK;
  if (status == 2) return ESP_FAIL;
  if (status == 5) return ESP_ERR_TIMEOUT;
  return 0x103;
}

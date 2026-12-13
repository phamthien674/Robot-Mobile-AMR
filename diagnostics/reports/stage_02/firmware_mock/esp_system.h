#pragma once
#include <cstdint>
inline uint32_t esp_random() { static uint32_t seed = 12000; return ++seed; }

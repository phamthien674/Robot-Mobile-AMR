#pragma once
#include <cstdint>
#include <cstring>
#include <deque>
#include <vector>
constexpr int pdTRUE = 1, pdFALSE = 0, pdPASS = 1;
constexpr uint32_t portMAX_DELAY = 0xffffffff;
struct QueueMock { size_t length, item; std::deque<std::vector<uint8_t>> items; };
using QueueHandle_t = QueueMock*;
inline QueueHandle_t xQueueCreate(size_t length, size_t item) { return new QueueMock{length, item, {}}; }
inline void vQueueDelete(QueueHandle_t q) { delete q; }
inline int xQueueSend(QueueHandle_t q, const void* data, uint32_t) {
  if (q->items.size() >= q->length) return pdFALSE;
  const auto* bytes = static_cast<const uint8_t*>(data);
  q->items.emplace_back(bytes, bytes + q->item);
  return pdTRUE;
}
inline int xQueueReceive(QueueHandle_t q, void* data, uint32_t) {
  if (q->items.empty()) return pdFALSE;
  std::memcpy(data, q->items.front().data(), q->item);
  q->items.pop_front();
  return pdTRUE;
}
using TaskFunction_t = void (*)(void*);
inline TaskFunction_t createdTask = nullptr;
inline int createdTaskCore = -1;
inline int xTaskCreatePinnedToCore(TaskFunction_t fn, const char*, uint32_t, void*, int, void*, int core) {
  createdTask = fn; createdTaskCore = core; return pdPASS;
}

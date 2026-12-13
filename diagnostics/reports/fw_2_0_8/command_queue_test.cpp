// Firmware 2.0.8 regressions.
//  * 2026-12-06 15:18 bench: the firmware disarmed (WATCHDOG) while V lines were still being
//    sent. 2.0.7 kept one pending line; a second line completed by a nested readCommands()
//    (e.g. a SYNC 'P' next to a 'V') was dropped. 2.0.8 queues 4 lines and counts drops.
//  * After an ESP32 reset a slave could hold SDA low (0x40 and 0x69 both failed until USB was
//    power cycled). 2.0.8 clocks SCL at boot and reports the result as "bus".
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main previousFaultMain
#include "../stage_03/test_motor_deadline_faults.cpp"
#undef main
#pragma GCC diagnostic pop

std::string line(char op, uint32_t seq, uint32_t tick) {
  return std::string(1, op) + "," + std::to_string(safety.session) + "," + std::to_string(seq) + "," +
         std::to_string(tick) + (op == 'V' ? ",300,300\n" : "\n");
}

void reset() {
  if (safety.state == State::Fault || safety.state == State::Estop) safety.clear(clock_us);
  Serial.rx.clear();
  Serial.trickle.clear();
  clearQueue();
  droppedLines = 0;
}

void syncThenVelocityBothHandled() {
  reset();
  start(25000);
  Serial.tx.clear();
  txOffset = txSize = 0;
  const uint32_t tick = clock_us - 5000;
  // P completes first, V right behind it, both read before loop() handles either.
  Serial.feed("P," + std::to_string(safety.session) + ",77\n" + line('V', 2, tick));
  readCommands();
  assert(queueCount == 2);
  loop();
  assert(!commandPending() && droppedLines == 0);
  assert(Serial.tx.find("\"type\":\"sync\"") != std::string::npos);
  assert(safety.state == State::Running);
  // Budget at ref+190 ms with a 20 ms reserve exists only if V was accepted.
  assert(safety.motionHasBudget(ref + 190000, 20000));
  std::cout << "PASS SYNC and V completed in one read: both handled (2.0.7 dropped the V)\n";
}

void fullQueueCountsDrops() {
  reset();
  start(25000);
  std::string many;
  for (int i = 0; i < 6; ++i) many += "P," + std::to_string(safety.session) + "," + std::to_string(100 + i) + "\n";
  Serial.feed(many);
  readCommands();
  assert(queueCount == kQueueLines && droppedLines == 2);
  loop();
  assert(!commandPending());
  txOffset = txSize = 0;
  telemetry();
  const std::string frame(tx, txSize);
  assert(frame.find("\"drop\":2") != std::string::npos);
  assert(frame.find("\"bus\":") != std::string::npos);
  std::cout << "PASS 6 lines at once: 4 queued, drop=2 reported in telemetry\n";
}

void stopByteClearsQueue() {
  reset();
  start(25000);
  const uint32_t tick = clock_us - 5000;
  Serial.feed(line('V', 3, tick) + line('V', 4, tick + 1));
  readCommands();
  assert(queueCount == 2);
  Serial.feed("^");
  readCommands();
  assert(!commandPending());
  assert(safety.state == State::Armed && safety.reason == Reason::Manual);
  loop();
  assert(safety.state == State::Armed);  // queued V lines after STOP never ran
  std::cout << "PASS STOP byte discards queued V lines\n";
}

void staleQueuedLineIgnored() {
  reset();
  start(25000);
  const uint32_t tick = clock_us - 5000;
  Serial.feed(line('V', 5, tick));
  readCommands();
  clock_us += 60000;  // older than 50 ms in the queue
  const uint32_t before = safety.armSequence();
  loop();
  assert(!commandPending());
  assert(!safety.motionHasBudget(ref + 190000, 20000));  // not refreshed by the stale V
  (void)before;
  std::cout << "PASS a line older than 50 ms in the queue is not handled\n";
}

int sdaLowReads = 0;
int sdaRead(int pin) {
  if (pin != kSda) return 0;
  if (sdaLowReads < 0) return 0;          // stuck low forever
  if (sdaLowReads == 0) return 1;
  --sdaLowReads;
  return 0;
}
std::vector<std::pair<int, int>> writes;
void gpioWrite(int pin, int level) { writes.push_back({pin, level}); }

void busRecoveryCases() {
  mockDigitalRead = sdaRead;
  mockDigitalWrite = gpioWrite;
  sdaLowReads = 0; writes.clear();
  assert(recoverI2cBus() == 0);
  sdaLowReads = 3; writes.clear();
  assert(recoverI2cBus() == 3);
  // 3 low/high SCL pulses, then STOP: SDA low -> high while SCL high.
  int sclLows = 0;
  for (auto& w : writes) sclLows += w.first == kScl && w.second == LOW;
  assert(sclLows == 3);
  assert(writes.size() >= 2 && writes[writes.size() - 2] == std::make_pair(kSda, LOW) &&
         writes.back() == std::make_pair(kSda, HIGH));
  sdaLowReads = -1; writes.clear();
  assert(recoverI2cBus() == -1);
  sclLows = 0;
  for (auto& w : writes) { sclLows += w.first == kScl && w.second == LOW; assert(w.first != kSda); }
  assert(sclLows == 9);
  mockDigitalRead = nullptr;
  mockDigitalWrite = nullptr;
  std::cout << "PASS I2C bus recovery: free bus 0 pulses; SDA low 3 reads -> 3 pulses + STOP; stuck -> -1 after 9\n";
}

int main() {
  setup();
  syncThenVelocityBothHandled();
  fullQueueCountsDrops();
  stopByteClearsQueue();
  staleQueuedLineIgnored();
  busRecoveryCases();
  std::cout << "firmware " << kFirmware << '\n';
}

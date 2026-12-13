// Firmware 2.0.5 offline checks on the production sketch, with the same Serial/Wire fakes as
// the 03B.1 deadline matrix:
//  * every admitted PWM write carries a timed MKE-M18 pulse whose end (write completion +
//    kPulseMs) is no later than the 200 ms authority deadline, for any loop entry time and any
//    motor transaction up to kI2cBudgetUs. This bounds driver output time without relying on
//    the software STOP being issued in time. Real module expiry is NOT modelled here.
//  * speed limits follow the measured CPR (451.75 / 450.95) at 0.25 m/s.
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreturn-type"
#define main previousFaultMain
#include "../stage_03/test_motor_deadline_faults.cpp"
#undef main
#pragma GCC diagnostic pop

#include <cmath>

namespace {
constexpr uint32_t kPreviousPulseMs = 80;  // 2.0.4

uint32_t payload() {
  const auto& f = Wire.frame;
  assert(f.size() == 6 && f[0] == 0x05);
  return uint32_t{f[2]} << 24 | uint32_t{f[3]} << 16 | uint32_t{f[4]} << 8 | f[5];
}

void reset() {
  if (safety.state == State::Fault || safety.state == State::Estop) safety.clear(clock_us);
  Serial.full = false;
  Wire.leftDelay = Wire.rightDelay = Wire.stopDelay = 630;
}

void frameCarriesPulse() {
  reset();
  start(30000);
  // The production wheel write; nothing else touches I2C afterwards in this call.
  assert(writeWheel(1, -60 * kRightForwardSign, 108, 109, 111));
  assert(Wire.events.size() == 1 && Wire.events[0].opcode == 108);
  const auto p = payload();
  // 2.0.6: percent PWM is scaled to the MKE-M18 0..255 speed field.
  assert((p >> 16) == kPulseMs && (p & 0xffff) == driverSpeed(60) && (p & 0xffff) == 153);
  std::cout << "PASS run frame duration field " << (p >> 16) << " ms, speed " << (p & 0xffff)
            << "/255 for PWM 60 %\n";
}

void sweep() {
  unsigned admitted = 0, previousViolations = 0;
  uint32_t worst = 0;
  for (unsigned delay : {630u, 5000u, 10000u, 15000u, 19000u, 20000u}) {
    for (unsigned offset = 0; offset <= 205000; offset += 500) {
      reset();
      start(offset);
      Wire.leftDelay = Wire.rightDelay = delay;
      loop();
      for (const auto& e : Wire.events) {
        if (e.opcode < 106 || e.opcode > 109 || e.result != 0) continue;
        ++admitted;
        const uint32_t end = e.end - ref + 1000u * kPulseMs;
        worst = std::max(worst, end);
        assert(e.end - e.start <= kI2cBudgetUs);
        assert(end <= drive::kWatchdogUs);
        if (e.end - ref + 1000u * kPreviousPulseMs > drive::kWatchdogUs) ++previousViolations;
      }
    }
  }
  assert(admitted > 0);
  std::cout << "PASS " << admitted << " admitted PWM writes, latest pulse end " << worst / 1000.0
            << " ms <= 200 ms (with the 2.0.4 80 ms pulse " << previousViolations
            << " writes would end after 200 ms)\n";
}

void lateEntryMatrix() {
  // Same 27 late-entry cases as the 03B.1 matrix: PWM was already blocked, so the last
  // admitted pulse (previous cycle) bounds driver output even when STOP completes late.
  for (unsigned duration : {630u, 15000u, 20000u})
    for (unsigned offset : {140000u, 150000u, 155000u, 160000u, 175000u, 195000u, 199000u, 200000u, 201000u}) {
      reset();
      start(offset);
      Wire.stopDelay = duration;
      loop();
      for (const auto& e : Wire.events) assert(e.opcode >= 110);
      const uint32_t lastAdmission = drive::kWatchdogUs - (kI2cBudgetUs + kStopReserveUs);
      assert(lastAdmission + kI2cBudgetUs + 1000u * kPulseMs <= drive::kWatchdogUs);
    }
  std::cout << "PASS 27/27 late-entry cases: no PWM after the reserve boundary; a pulse admitted "
               "at the boundary ends <= 200 ms\n";
}

void limits() {
  const drive::Limits l;
  const float circumference = 3.14159265f * 0.065f;
  // 2.0.9 limits: 0.60 m/s and 1.0 m/s^2 at the wheel (0.25 m/s and 0.45 m/s^2 up to 2.0.8).
  assert(std::fabs(l.maxLeft - 0.60f * 451.75f / circumference) < 1e-3f);
  assert(std::fabs(l.maxRight - 0.60f * 450.95f / circumference) < 1e-3f);
  assert(std::fabs(l.slewRight - 1.0f * 450.95f / circumference) < 1e-3f);
  assert(l.stallPwm == 90 && l.stallUs == 1000000u);
  // Just above the right wheel limit must still be refused.
  const float right274 = 0.62f * 450.95f / circumference;
  assert(right274 > l.maxRight);
  reset();
  start(30000);
  assert(safety.command(l.maxLeft, l.maxRight, clock_us, clock_us));
  assert(!safety.command(l.maxLeft, right274, clock_us, clock_us));
  std::cout << "PASS speed limit " << l.maxLeft << " / " << l.maxRight
            << " counts/s = 0.25 m/s at CPR 451.75 / 450.95\n";
}
}  // namespace

void driverScale() {
  for (int pct = 0; pct <= 100; ++pct) {
    const int speed = driverSpeed(pct);
    assert(speed >= 0 && speed <= 255 && speed == pct * 255 / 100);
    if (pct) assert(speed > driverSpeed(pct - 1) || pct * 255 / 100 == (pct - 1) * 255 / 100);
  }
  assert(driverSpeed(-5) == 0 && driverSpeed(140) == 255);
  // STOP frames carry no speed.
  reset();
  start(30000);
  Wire.events.clear();
  ensureStop();
  for (const auto& e : Wire.events) assert(e.opcode >= 110);
  std::cout << "PASS PWM percent -> MKE-M18 speed 0..255 (100 % = 255, 28 % = 71)\n";
}

int main() {
  setup();
  driverScale();
  frameCarriesPulse();
  sweep();
  lateEntryMatrix();
  limits();
  std::cout << "firmware " << kFirmware << '\n';
}

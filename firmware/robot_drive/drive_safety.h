#pragma once

#include <cmath>
#include <cstdint>

namespace drive {
enum class State { Disarmed, Armed, Running, Estop, Fault };
enum class Reason { Boot, Session, Manual, Watchdog, Emergency, Cleared, LeftEncoder,
                    RightEncoder, I2c, ControlTiming, None };

constexpr uint32_t kCommandAgeUs = 150000;
constexpr uint32_t kWatchdogUs = 200000;
// Encoder counts per wheel revolution (x2 decoding), measured by hand turns on 2026-12-06
// (diagnostics/results/wheel_calib.*) and matching robot.yaml. Wheel diameter 65 mm (user).
constexpr float kLeftCountsPerRev = 451.75f;
constexpr float kRightCountsPerRev = 450.95f;
constexpr float kWheelCircumference = 3.14159265f * 0.065f;
// PROVISIONAL until bench validation. Positive speed is wheel-forward.
// 2.0.9: 0.60 m/s and 1.0 m/s^2 at the wheel (2.0.8: 0.25 m/s, 0.45 m/s^2), converted to
// encoder counts. 280 RPM on a 65 mm wheel is ~0.95 m/s unloaded.
struct Limits {
  float maxLeft = 0.60f * kLeftCountsPerRev / kWheelCircumference;
  float maxRight = 0.60f * kRightCountsPerRev / kWheelCircumference;
  float slewLeft = 1.0f * kLeftCountsPerRev / kWheelCircumference;
  float slewRight = 1.0f * kRightCountsPerRev / kWheelCircumference;
  float stallTarget = 90.f;       // count/s
  float stallMeasured = 10.f;     // count/s
  // 2.0.9: a loaded robot (mini PC on board) faulted at ~40 % PWM while the PI was still
  // ramping (2026-12-07 floor test). Only a wheel that stays still near full output for a
  // full second counts as a stall now (2.0.8: 25 % for 0.3 s); that still cuts a jammed motor.
  int stallPwm = 90;              // driver output units
  uint32_t graceUs = 350000;
  uint32_t stallUs = 1000000;
  uint32_t maxControlDtUs = 80000;
  float maxMeasured = 2400.f;     // count/s, reject implausible encoder jumps
};

inline bool newer(uint32_t next, uint32_t previous) {
  const uint32_t delta = next - previous;
  return delta != 0 && delta < 0x80000000u;
}

inline int32_t signedCount(uint32_t value) {
  return value <= INT32_MAX ? static_cast<int32_t>(value)
                            : static_cast<int32_t>(static_cast<int64_t>(value) - 4294967296LL);
}

struct Wheel {
  float desired = 0, target = 0, measured = 0, integral = 0;
  int pwm = 0;
  uint32_t started = 0, mismatchSince = 0;
  bool mismatch = false;

  void reset(uint32_t now) {
    *this = Wheel{};
    started = now;
  }

  void update(float speed, float dt, float slew, uint32_t now) {
    measured = speed;
    if (desired == 0 || desired * target < 0) {
      target = integral = 0;
      pwm = 0;
      mismatch = false;
      started = now;
      return;
    }
    target += std::fmax(-slew * dt, std::fmin(slew * dt, desired - target));
    // Preserve the existing per-wheel PI and its anti-windup at ±100.
    constexpr float kp = 0.08f;
    constexpr float ki = 0.5f;
    const float error = target - measured;
    const float trial = integral + ki * error * dt;
    const float effort = kp * error + trial;
    if (std::fabs(effort) <= 100 || effort * error < 0) integral = trial;
    const float output = std::fmax(-100.f, std::fmin(100.f, kp * error + integral));
    pwm = target * output > 0 ? static_cast<int>(output) : 0;
  }

  bool stalled(uint32_t now, const Limits& limits) {
    const bool suspect = now - started >= limits.graceUs &&
                         std::fabs(target) >= limits.stallTarget &&
                         std::fabs(desired) >= std::fabs(target) &&
                         std::abs(pwm) >= limits.stallPwm &&
                         measured * (target > 0 ? 1 : -1) < limits.stallMeasured;
    if (!suspect) {
      mismatch = false;
      return false;
    }
    if (!mismatch) {
      mismatch = true;
      mismatchSince = now;
    }
    return now - mismatchSince >= limits.stallUs;
  }
};

class Safety {
 public:
  explicit Safety(Limits limits = Limits{}) : limits_(limits) {}
  State state = State::Disarmed;
  Reason reason = Reason::Boot;
  Wheel left, right;
  uint32_t session = 0;

  void beginSession(uint32_t id, uint32_t now) {
    session = id;
    haveSequence_ = false;
    fence_ = now;
    disarm(now, Reason::Session);
  }
  void disarm(uint32_t now, Reason why = Reason::Manual) {
    if (state != State::Estop && state != State::Fault) transition(State::Disarmed, why, now);
  }
  void stop(uint32_t now) {
    if (state == State::Running || state == State::Armed)
      transition(State::Armed, Reason::Manual, now);
  }
  void estop(uint32_t now) { transition(State::Estop, Reason::Emergency, now); }
  void fault(Reason why, uint32_t now) {
    if (state != State::Estop) transition(State::Fault, why, now);
  }
  bool accept(uint32_t id, uint32_t seq, uint32_t reference, uint32_t now) {
    if (!session || session != id || now - reference > kCommandAgeUs ||
        !newer(reference, fence_) ||
        (haveSequence_ && !newer(seq, sequence_))) return false;
    sequence_ = seq;
    haveSequence_ = true;
    return true;
  }
  uint32_t armSequence() const { return armSequence_; }

  bool arm(uint32_t now) {
    if (state != State::Disarmed) return false;
    transition(State::Armed, Reason::None, now);
    armSequence_ = sequence_;
    return true;
  }
  void clear(uint32_t now) {
    if (state == State::Estop || state == State::Fault)
      transition(State::Disarmed, Reason::Cleared, now);
  }
  bool command(float l, float r, uint32_t reference, uint32_t now) {
    if (!session || now - reference > kCommandAgeUs ||
        (state != State::Armed && state != State::Running) ||
        !std::isfinite(l) || !std::isfinite(r) ||
        std::fabs(l) > limits_.maxLeft || std::fabs(r) > limits_.maxRight) return false;
    if (l == 0 && r == 0) {
      stop(now);
      return true;
    }
    if (state == State::Armed) transition(State::Running, Reason::None, now);
    left.desired = l;
    right.desired = r;
    lastCommand_ = now;
    lastReference_ = reference;
    motionSession_ = session;
    return true;
  }
  bool motionHasBudget(uint32_t now, uint32_t reserveUs) const {
    return state == State::Running && session && session == motionSession_ &&
           reserveUs < kWatchdogUs &&
           now - lastCommand_ < kWatchdogUs - reserveUs &&
           now - lastReference_ < kWatchdogUs - reserveUs;
  }
  bool watchdog(uint32_t now, uint32_t reserveUs = 0) {
    if (state != State::Running || motionHasBudget(now, reserveUs)) return false;
    disarm(now, Reason::Watchdog);
    return true;
  }
  void step(float l, float r, uint32_t dtUs, uint32_t now) {
    if (state != State::Running || watchdog(now)) return;
    if (!dtUs || dtUs > limits_.maxControlDtUs) return fault(Reason::ControlTiming, now);
    if (std::fabs(l) > limits_.maxMeasured) return fault(Reason::LeftEncoder, now);
    if (std::fabs(r) > limits_.maxMeasured) return fault(Reason::RightEncoder, now);
    const float dt = dtUs / 1000000.f;
    left.update(l, dt, limits_.slewLeft, now);
    right.update(r, dt, limits_.slewRight, now);
    if (left.stalled(now, limits_)) return fault(Reason::LeftEncoder, now);
    if (right.stalled(now, limits_)) fault(Reason::RightEncoder, now);
  }

 private:
  Limits limits_;
  uint32_t sequence_ = 0, lastCommand_ = 0, lastReference_ = 0, fence_ = 0, armSequence_ = 0,
           motionSession_ = 0;
  bool haveSequence_ = false;

  void transition(State next, Reason why, uint32_t now) {
    state = next;
    motionSession_ = 0;
    if (next != State::Running) fence_ = now;
    if (next != State::Armed && next != State::Running) armSequence_ = 0;
    reason = why;
    left.reset(now);
    right.reset(now);
  }
};
}  // namespace drive

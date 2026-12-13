#include <cassert>
#include <iostream>
#include <sstream>
#include <string>
#include "../../../../firmware/robot_drive/robot_drive.ino"

using drive::Reason;
using drive::State;

void feed(const std::string& packet) {
  Serial.feed(packet);
  do { loop(); } while (Serial.available());
}

void stepTime(uint32_t delta = 20000) {
  clock_us += delta;
  loop();
}

std::string command(char kind, uint32_t sequence, uint32_t tick, const char* pair = "") {
  std::ostringstream out;
  out << kind << ',' << safety.session << ',' << sequence << ',' << tick << pair << '\n';
  return out.str();
}

void serialAndOutputs() {
  setup();
  assert(safety.state == State::Disarmed && Wire.motorMoves == 0 && Wire.motorStops == 2);
  feed("F\nf\nt255,255,500\nv100,100,-1,1,0.08,0.5\n");
  assert(safety.state == State::Disarmed && Wire.motorMoves == 0);
  feed("H,1,30\n");
  assert(safety.session == 0);
  feed("H,2,32\n");
  assert(safety.session != 0);
  const auto session = safety.session;
  stepTime();
  feed(command('A', 1, clock_us));
  assert(safety.state == State::Armed && Wire.motorMoves == 0 && safety.armSequence() == 1);
  const auto armTick = clock_us;
  stepTime();
  feed(command('V', 2, armTick, ",150,150"));  // delayed command sampled before ARM
  assert(safety.state == State::Armed);
  feed(command('V', 2, clock_us, ",155,155"));
  stepTime();
  assert(safety.state == State::Running && safety.left.target > 0 && safety.left.target < 155);
  const float target = safety.left.desired;
  feed(command('V', 2, clock_us, ",500,500"));  // duplicate
  feed(command('V', 1, clock_us, ",500,500"));  // out of order
  assert(safety.left.desired == target);
  feed("V,broken!");  // high-priority interrupt of a partial line
  assert(safety.state == State::Estop && stopped && safety.left.pwm == 0 && safety.right.pwm == 0);
  const int moves = Wire.motorMoves;
  stepTime();
  feed("H,2,33\n");
  assert(safety.state == State::Estop && safety.session != session);
  stepTime();
  feed(command('V', 1, clock_us, ",100,100"));
  feed(command('A', 2, clock_us));
  assert(safety.state == State::Estop && Wire.motorMoves == moves);
  feed(command('C', 3, clock_us));
  assert(safety.state == State::Disarmed && Wire.motorMoves == moves);
  stepTime();
  feed(command('V', 4, clock_us, ",100,100"));
  assert(safety.state == State::Disarmed);
  feed(command('A', 5, clock_us));
  assert(safety.state == State::Armed && Wire.motorMoves == moves);
  stepTime();
  feed(command('V', 6, clock_us, ",1400,1400"));  // above 2.0.9's ~1325 counts/s wheel cap
  assert(safety.state == State::Armed && Wire.motorMoves == moves);
  feed(command('V', 7, clock_us - 150001u, ",100,100"));
  assert(safety.state == State::Armed);
  feed(command('V', 7, clock_us, ",240,240"));
  assert(safety.state == State::Running);
  for (int i = 0; i < 5; ++i) stepTime();
  feed("P," + std::to_string(safety.session) + ",42\n");
  for (int i = 0; i < 5; ++i) stepTime();  // sync cannot extend the motion deadline
  assert(safety.state == State::Disarmed && safety.reason == Reason::Watchdog && stopped);

  stepTime();
  feed(command('A', 8, clock_us));
  stepTime();
  feed(command('V', 9, clock_us, ",240,240"));
  Wire.failMotor = true;
  stepTime();
  assert(safety.state == State::Fault && safety.reason == Reason::I2c);
  feed("!");
  assert(safety.state == State::Estop && !stopped);
  stepTime();
  feed(command('C', 10, clock_us));
  assert(safety.state == State::Estop);
  Wire.failMotor = false;
  stepTime();
  feed(command('C', 11, clock_us));
  assert(safety.state == State::Disarmed && stopped);
  std::cout << "PASS Arduino loop: framing, boot/ARM, replay/legacy rejection, ESTOP/clear, watchdog, I2C stop failure\n";
}

void stallAndRollover() {
  for (bool loseLeft : {false, true}) {
    drive::Safety machine;
    machine.beginSession(5, 1000);
    machine.arm(1100);
    uint32_t now = 21000;
    // 2.0.9: a stall needs >= 90 % PWM for 1 s, so allow 4 s for the PI to wind up and trip.
    for (int i = 0; i < 200 && machine.state != State::Fault; ++i, now += 20000) {
      assert(machine.command(300, 300, now, now));
      machine.step(loseLeft ? 0.f : 300.f, loseLeft ? 300.f : 0.f, 20000, now);
      if (now < 350000) assert(machine.state == State::Running);
    }
    assert(machine.state == State::Fault && machine.left.pwm == 0 && machine.right.pwm == 0);
    assert(machine.reason == (loseLeft ? Reason::LeftEncoder : Reason::RightEncoder));
  }
  drive::Safety rollover;
  uint32_t start = UINT32_MAX - 20000u;
  rollover.beginSession(7, start - 1000);
  rollover.arm(start - 500);
  assert(rollover.accept(7, UINT32_MAX, start, start));
  assert(rollover.command(20, 20, start, start));
  assert(rollover.accept(7, 0, start + 5, start + 30));
  assert(!rollover.accept(7, UINT32_MAX, start + 5, start + 30));
  assert(!rollover.watchdog(start + 199999));
  assert(rollover.watchdog(start + 200000));
  assert(drive::signedCount(0x80000000u) == INT32_MIN);
  assert(drive::signedCount(0x7fffffffu) == INT32_MAX);
  std::cout << "PASS Safety core: both stall sides, startup grace, micros/sequence/counter rollover\n";
}

int main() {
  serialAndOutputs();
  stallAndRollover();
}

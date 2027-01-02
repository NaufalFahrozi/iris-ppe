#include "gate_servo.h"

#include <Arduino.h>
#include <ESP32Servo.h>
#include <Ticker.h>

#include "config.h"

// Digerakkan timer, bukan loop(): handshake TLS menahan loop() beberapa detik, dan palang yang sedang menutup tidak
// boleh ikut berhenti di tengah jalan.
constexpr unsigned long STEP_MS = 20;  // satu periode PWM 50 Hz
constexpr float STEP_DEG = GATE_MOVE_MS ? float(SERVO_OPEN_DEG - SERVO_CLOSED_DEG) * STEP_MS / GATE_MOVE_MS : 0;

static Servo servo;
static Ticker ticker;
static volatile int targetDeg = SERVO_CLOSED_DEG;
static float angle = SERVO_CLOSED_DEG;  // setelah boot hanya disentuh timer

static void step() {
  const float goal = targetDeg;
  if (angle == goal) return;
  angle = goal > angle ? min(angle + STEP_DEG, goal) : max(angle - STEP_DEG, goal);
  servo.write((int)lroundf(angle));
}

void beginGateServo() {
  servo.setPeriodHertz(50);
  servo.attach(PIN_SERVO, 500, 2400);
  servo.write(SERVO_CLOSED_DEG);
  if (GATE_MOVE_MS) ticker.attach_ms(STEP_MS, step);
}

void moveGateServo(bool open) {
  targetDeg = open ? SERVO_OPEN_DEG : SERVO_CLOSED_DEG;
  if (!GATE_MOVE_MS) servo.write(targetDeg);
}

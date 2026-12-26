#include "actuators.h"

#include <ESP32Servo.h>

#include "app.h"

static Servo gateServo;

static void setLeds(bool green, bool yellow, bool red) {
  digitalWrite(PIN_LED_GREEN, green);
  digitalWrite(PIN_LED_YELLOW, yellow);
  digitalWrite(PIN_LED_RED, red);
}

// Buzzer aktif (rakitan fisik) cukup HIGH/LOW; piezo pasif (Wokwi) butuh nada PWM
static void buzzerTone(bool on) {
  static int last = -1;
  if (on == last) return;
  last = on;
  if (BUZZER_ACTIVE) digitalWrite(PIN_BUZZER, on ? HIGH : LOW);
  else ledcWriteTone(PIN_BUZZER, on ? BUZZER_FREQ_HZ : 0);
}

void beginActuators() {
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  gateServo.setPeriodHertz(50);
  gateServo.attach(PIN_SERVO, 500, 2400);
  gateServo.write(SERVO_CLOSED_DEG);
  if (BUZZER_ACTIVE) pinMode(PIN_BUZZER, OUTPUT);
  else ledcAttach(PIN_BUZZER, BUZZER_FREQ_HZ, 8);
  buzzerTone(false);
}

void setGate(bool open) {
  if (open == app.gateOpen) return;
  app.gateOpen = open;
  int deg = open ? SERVO_OPEN_DEG : SERVO_CLOSED_DEG;
  gateServo.write(deg);
  Serial.printf("[ACT] servo=%d gate=%s\n", deg, open ? "open" : "closed");
}

// LED berdasarkan state; kuning berkedip saat FAULT
static void updateLeds() {
  bool blink = (millis() / 400) % 2;
  switch (app.state) {
    case State::FAULT: setLeds(false, blink, false); break;
    case State::IDLE: setLeds(false, false, false); break;
    case State::GRANTED: setLeds(true, false, false); break;
    case State::NORMAL: setLeds(!app.snap.dark, false, false); break;  // hijau hanya kalau kameranya bisa melihat
    case State::WARNING: setLeds(false, true, false); break;
    case State::DENIED: case State::ALARM: setLeds(false, false, true); break;
  }
}

// Pola buzzer: bip singkat saat GRANTED, bip berulang saat DENIED/ALARM (kecuali di-ack)
static void updateBuzzer() {
  unsigned long t = millis() - app.stateSince;
  bool on = false;
  if (app.state == State::GRANTED) on = t < 120;
  else if ((app.state == State::DENIED || app.state == State::ALARM) && !app.alarmAcked) on = (t % 500) < 250;
  buzzerTone(on);
}

void updateIndicators() {
  updateLeds();
  updateBuzzer();
}

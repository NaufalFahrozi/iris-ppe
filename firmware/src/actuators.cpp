#include "actuators.h"

#include "app.h"
#include "gate_servo.h"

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
  beginGateServo();
  if (BUZZER_ACTIVE) pinMode(PIN_BUZZER, OUTPUT);
  else ledcAttach(PIN_BUZZER, BUZZER_FREQ_HZ, 8);
  buzzerTone(false);
}

void setGate(bool open) {
  if (open == app.gateOpen) return;
  app.gateOpen = open;
  moveGateServo(open);
  Serial.printf("[ACT] servo=%d gate=%s\n", open ? SERVO_OPEN_DEG : SERVO_CLOSED_DEG, open ? "open" : "closed");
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

// `count` bip pendek lalu jeda 1 detik, berulang
static bool shortBeeps(unsigned long t, int count) {
  constexpr unsigned long BEEP_MS = 120, SLOT_MS = 260;
  t %= count * SLOT_MS + 1000;
  return t < count * SLOT_MS && t % SLOT_MS < BEEP_MS;
}

// Kode bunyi, supaya pekerja tahu salahnya apa tanpa melihat layar. RESET mendiamkan semuanya kecuali bip masuk.
static void updateBuzzer() {
  static const ClassRule* lastRule = nullptr;
  static unsigned long lastStateSince = 0, patternSince = 0;
  const ClassRule& rule = currentRule();
  if (&rule != lastRule || app.stateSince != lastStateSince) {  // pelanggaran berganti: kodenya mulai dari awal
    lastRule = &rule;
    lastStateSince = app.stateSince;
    patternSince = millis();
  }
  unsigned long t = millis() - patternSince;
  bool on = false;
  if (app.state == State::GRANTED) on = millis() - app.stateSince < 120;
  else if (app.alarmAcked) on = false;
  else if (app.state == State::ALARM) on = (millis() - app.stateSince) % 200 < 100;     // zona: cepat tanpa jeda
  else if (app.state == State::DENIED) {
    if (rule.missingHelmet && !rule.missingVest) on = shortBeeps(t, 2);
    else if (rule.missingVest && !rule.missingHelmet) on = shortBeeps(t, 3);
    else on = t % 1000 < 700;                                  // tanpa keduanya, atau kelas tidak dikenal
  }
  buzzerTone(on);
}

void updateIndicators() {
  updateLeds();
  updateBuzzer();
}

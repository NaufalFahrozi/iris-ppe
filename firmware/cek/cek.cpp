// IRIS: cek kabel rakitan fisik, tanpa WiFi dan tanpa kamera.
//   pio run -d firmware -e esp32cek -t upload
// Semua output dinyalakan bergiliran terus-menerus; namanya ditulis ke Serial (115200). Pin diambil dari config.h yang
// sama dengan firmware asli, jadi yang dites memang kabel yang akan dipakai.
// Selama RESET ditekan, ketiga LED menyala.
#include <Arduino.h>

#include "../src/config.h"
#include "../src/gate_servo.h"
#include "../src/matrix.h"

static constexpr int LEDS[] = {PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED};

// Tahan satu langkah sambil terus membaca tombol, supaya RESET yang ditekan kapan saja kelihatan
static void hold(const char* step, unsigned long ms, int lit = -1) {
  for (unsigned long t0 = millis(), lastLog = t0 - 200; millis() - t0 < ms; delay(20)) {
    bool reset = digitalRead(PIN_BTN_RESET) == LOW;
    for (int pin : LEDS) digitalWrite(pin, reset || pin == lit);
    if (millis() - lastLog < 200) continue;
    lastLog = millis();
    Serial.printf("[CEK] %-12s RESET=%s\n", step, reset ? "DITEKAN" : "lepas");
  }
  for (int pin : LEDS) digitalWrite(pin, LOW);
}

void setup() {
  Serial.begin(115200);
  for (int pin : LEDS) pinMode(pin, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_BTN_RESET, INPUT_PULLUP);
  beginGateServo();
  beginMatrix();
}

void loop() {
  hold("LED HIJAU", 1000, PIN_LED_GREEN);
  hold("LED KUNING", 1000, PIN_LED_YELLOW);
  hold("LED MERAH", 1000, PIN_LED_RED);
  digitalWrite(PIN_BUZZER, HIGH);
  hold("BUZZER", 200);
  digitalWrite(PIN_BUZZER, LOW);
  moveGateServo(true);
  hold("PALANG NAIK", 1500);
  moveGateServo(false);
  hold("PALANG TURUN", 1500);
  matrixShow("HELM");
  hold("LAYAR: HELM", 1500);
  matrixShow("ROMPI");
  hold("LAYAR: ROMPI", 1500);
  matrixShow("");
}

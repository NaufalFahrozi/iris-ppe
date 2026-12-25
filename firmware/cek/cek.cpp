// IRIS: cek kabel rakitan fisik, tanpa WiFi dan tanpa kamera.
//   pio run -d firmware -e esp32cek -t upload
// Semua keluaran dinyalakan bergiliran terus-menerus; namanya tampil di OLED dan Serial (115200). Pin diambil dari
// config.h yang sama dengan firmware asli, jadi yang dites memang kabel yang akan dipakai.
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Arduino.h>
#include <ESP32Servo.h>
#include <Wire.h>

#include "../src/config.h"
#include "../src/matrix.h"

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static Servo servo;
static bool oledOk = false;

static void report(const char* step) {
  bool gate = digitalRead(PIN_SW_ROLE) == LOW, reset = digitalRead(PIN_BTN_RESET) == LOW;
  Serial.printf("[CEK] %-12s ROLE=%s RESET=%s OLED=%s\n", step, gate ? "GERBANG" : "ZONA", reset ? "DITEKAN" : "lepas",
                oledOk ? "ok" : "TIDAK KETEMU");
  if (!oledOk) return;
  oled.clearDisplay();
  oled.setCursor(0, 0);
  oled.printf("CEK KABEL IRIS\n\n%s\n\nROLE : %s\nRESET: %s", step, gate ? "GERBANG" : "ZONA", reset ? "DITEKAN" : "lepas");
  oled.display();
}

// Tahan satu langkah sambil terus membaca tombol, supaya RESET yang ditekan kapan saja kelihatan
static void hold(const char* step, unsigned long ms) {
  for (unsigned long t0 = millis(); millis() - t0 < ms; delay(200)) report(step);
}

static void blink(const char* step, int pin, unsigned long ms) {
  digitalWrite(pin, HIGH);
  hold(step, ms);
  digitalWrite(pin, LOW);
}

void setup() {
  Serial.begin(115200);
  for (int pin : {PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED, PIN_BUZZER}) pinMode(pin, OUTPUT);
  for (int pin : {PIN_SW_ROLE, PIN_BTN_RESET}) pinMode(pin, INPUT_PULLUP);
  Wire.begin(PIN_SDA, PIN_SCL);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  oled.setTextColor(SSD1306_WHITE);
  servo.setPeriodHertz(50);
  servo.attach(PIN_SERVO, 500, 2400);
  servo.write(SERVO_CLOSED_DEG);
  beginMatrix();
}

void loop() {
  blink("LED HIJAU", PIN_LED_GREEN, 1000);
  blink("LED KUNING", PIN_LED_YELLOW, 1000);
  blink("LED MERAH", PIN_LED_RED, 1000);
  blink("BUZZER", PIN_BUZZER, 200);
  servo.write(SERVO_OPEN_DEG);
  hold("PALANG NAIK", 1500);
  servo.write(SERVO_CLOSED_DEG);
  hold("PALANG TURUN", 1500);
  matrixShow("HELM");
  hold("LAYAR: HELM", 1500);
  matrixShow("ROMPI");
  hold("LAYAR: ROMPI", 1500);
  matrixShow("");
}

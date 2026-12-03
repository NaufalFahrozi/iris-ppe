// IRIS - tes hardware rakitan fisik Stage 3 (tanpa WiFi/MQTT).
// Upload, buka Serial Monitor 115200, lalu cek komponen satu per satu.
// Pin sama dengan firmware/src/config.h + sensor baru (PIR, LDR, DHT11, IR).
// Library: ESP32Servo, Adafruit SSD1306, Adafruit GFX, DHT sensor library (+ Adafruit Unified Sensor).
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ESP32Servo.h>
#include <DHT.h>

// Output (sisi kanan board)
const int PIN_BUZZER = 23, PIN_SDA = 22, PIN_SCL = 21, PIN_SERVO = 19;
const int PIN_LED_GREEN = 18, PIN_LED_YELLOW = 17, PIN_LED_RED = 16;
// Input (sisi kiri board)
const int PIN_IR = 36, PIN_PIR = 34, PIN_LDR = 35;
const int PIN_SW_ROLE = 32, PIN_SW_SOURCE = 33;
const int PIN_BTN_PERSON = 25, PIN_BTN_HELMET = 26, PIN_BTN_VEST = 27, PIN_BTN_RESET = 14;
const int PIN_DHT = 13;

Adafruit_SSD1306 oled(128, 64, &Wire, -1);
Servo servo;
DHT dht(PIN_DHT, DHT11);
bool oledOk = false;
int servoPos = -1;
float tempC = NAN, hum = NAN;
unsigned long lastPrint = 0, lastDht = 0;

bool pressed(int pin) { return digitalRead(pin) == LOW; }  // tombol & jumper aktif LOW

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n[TEST] IRIS hardware test mulai");

  int outs[] = {PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED, PIN_BUZZER};
  for (int p : outs) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  int pullups[] = {PIN_SW_ROLE, PIN_SW_SOURCE, PIN_BTN_PERSON, PIN_BTN_HELMET, PIN_BTN_VEST, PIN_BTN_RESET};
  for (int p : pullups) pinMode(p, INPUT_PULLUP);
  pinMode(PIN_PIR, INPUT);  // GPIO 34/35/36 input-only, tanpa pull-up internal
  pinMode(PIN_IR, INPUT);

  // 1) LED: hijau -> kuning -> merah
  int leds[] = {PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED};
  for (int p : leds) { digitalWrite(p, HIGH); delay(400); digitalWrite(p, LOW); }
  Serial.println("[TEST] LED hijau, kuning, merah barusan nyala bergantian?");

  // 2) Buzzer aktif: bip 1x
  digitalWrite(PIN_BUZZER, HIGH); delay(200); digitalWrite(PIN_BUZZER, LOW);
  Serial.println("[TEST] buzzer barusan bunyi 1x?");

  // 3) OLED
  Wire.begin(PIN_SDA, PIN_SCL);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  Serial.printf("[TEST] OLED %s\n", oledOk ? "OK di alamat 0x3C" : "TIDAK TERDETEKSI -> cek VCC/GND/SDA/SCL");

  // 4) Servo ke posisi tutup (0 derajat)
  servo.setPeriodHertz(50);
  servo.attach(PIN_SERVO, 500, 2400);
  servo.write(0);
  servoPos = 0;

  dht.begin();
  Serial.println("[TEST] PERSON=LED hijau, HELMET=LED kuning, VEST=LED merah, RESET=servo 90 derajat + bip");
  Serial.println("[TEST] PIR butuh pemanasan +-1 menit setelah dinyalakan");
}

void loop() {
  bool person = pressed(PIN_BTN_PERSON), helmet = pressed(PIN_BTN_HELMET);
  bool vest = pressed(PIN_BTN_VEST), reset = pressed(PIN_BTN_RESET);

  digitalWrite(PIN_LED_GREEN, person);
  digitalWrite(PIN_LED_YELLOW, helmet);
  digitalWrite(PIN_LED_RED, vest);
  digitalWrite(PIN_BUZZER, reset);

  int target = reset ? 90 : 0;
  if (target != servoPos) { servo.write(target); servoPos = target; }

  if (millis() - lastDht >= 2000) {  // DHT11 maksimal 1 bacaan per detik
    lastDht = millis();
    tempC = dht.readTemperature();
    hum = dht.readHumidity();
  }

  if (millis() - lastPrint >= 500) {
    lastPrint = millis();
    bool pir = digitalRead(PIN_PIR) == HIGH;
    bool ir = digitalRead(PIN_IR) == LOW;  // modul IR: LOW = ada halangan
    int ldr = analogRead(PIN_LDR);          // 0..4095
    const char* role = pressed(PIN_SW_ROLE) ? "GATE" : "ZONE";
    const char* source = pressed(PIN_SW_SOURCE) ? "LIVE" : "TEST";

    Serial.printf("[IN] role=%s source=%s btn P%d H%d V%d R%d | pir=%d ir=%d ldr=%d | ",
                  role, source, person, helmet, vest, reset, pir, ir, ldr);
    if (isnan(tempC)) Serial.println("dht=GAGAL");
    else Serial.printf("suhu=%.1fC lembap=%.0f%%\n", tempC, hum);

    if (oledOk) {
      oled.clearDisplay();
      oled.setTextSize(1);
      oled.setTextColor(SSD1306_WHITE);
      oled.setCursor(0, 0);
      oled.printf("IRIS HW TEST\n%s / %s\n", role, source);
      oled.printf("PIR:%d IR:%d LDR:%d\n", pir, ir, ldr);
      if (isnan(tempC)) oled.println("DHT11: gagal");
      else oled.printf("%.1fC  %.0f%%\n", tempC, hum);
      oled.printf("BTN P%d H%d V%d R%d\n", person, helmet, vest, reset);
      oled.display();
    }
  }
}

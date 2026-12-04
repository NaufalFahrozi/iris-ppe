// IRIS - tes hardware rakitan fisik Stage 3 (tanpa WiFi/MQTT).
// Upload, buka Serial Monitor 115200, lalu cek komponen satu per satu.
// Pin sama persis dengan firmware/src/config.h (set Stage 2). Satu-satunya sensor IRIS adalah kamera di laptop,
// jadi di ESP32 cuma ada output (LED, buzzer, OLED, servo) dan input fisik (4 tombol + 2 kabel mode).
// Library: ESP32Servo, Adafruit SSD1306, Adafruit GFX.
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ESP32Servo.h>

// Output (sisi kanan board)
const int PIN_BUZZER = 23, PIN_SDA = 22, PIN_SCL = 21, PIN_SERVO = 19;
const int PIN_LED_GREEN = 18, PIN_LED_YELLOW = 17, PIN_LED_RED = 16;
// Input (sisi kiri board)
const int PIN_SW_ROLE = 32, PIN_SW_SOURCE = 33;
const int PIN_BTN_PERSON = 25, PIN_BTN_HELMET = 26, PIN_BTN_VEST = 27, PIN_BTN_RESET = 14;

Adafruit_SSD1306 oled(128, 64, &Wire, -1);
Servo servo;
bool oledOk = false;
int servoPos = -1;
unsigned long lastPrint = 0;

bool pressed(int pin) { return digitalRead(pin) == LOW; }  // tombol & kabel mode aktif LOW

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n[TEST] IRIS hardware test mulai");

  int outs[] = {PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED, PIN_BUZZER};
  for (int p : outs) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  int pullups[] = {PIN_SW_ROLE, PIN_SW_SOURCE, PIN_BTN_PERSON, PIN_BTN_HELMET, PIN_BTN_VEST, PIN_BTN_RESET};
  for (int p : pullups) pinMode(p, INPUT_PULLUP);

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

  Serial.println("[TEST] PERSON=LED hijau, HELMET=LED kuning, VEST=LED merah, RESET=servo 90 derajat + bip");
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

  if (millis() - lastPrint >= 500) {
    lastPrint = millis();
    const char* role = pressed(PIN_SW_ROLE) ? "GATE" : "ZONE";
    const char* source = pressed(PIN_SW_SOURCE) ? "LIVE" : "TEST";

    Serial.printf("[IN] role=%s source=%s btn P%d H%d V%d R%d | servo=%d\n",
                  role, source, person, helmet, vest, reset, servoPos);

    if (oledOk) {
      oled.clearDisplay();
      oled.setTextSize(1);
      oled.setTextColor(SSD1306_WHITE);
      oled.setCursor(0, 0);
      oled.printf("IRIS HW TEST\n%s / %s\n\n", role, source);
      oled.printf("BTN P%d H%d V%d R%d\n", person, helmet, vest, reset);
      oled.printf("Servo %d deg\n", servoPos);
      oled.display();
    }
  }
}

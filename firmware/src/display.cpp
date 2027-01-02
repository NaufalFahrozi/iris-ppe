#include "display.h"

#include "app.h"
#include "matrix.h"

#ifdef IRIS_OLED
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>

#include "net_mqtt.h"

static Adafruit_SSD1306 oled(128, 64, &Wire, -1);
static bool oledOk = false;

void beginDisplay() {
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);  // I2C fast mode: gambar OLED lebih cepat
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  if (!oledOk) Serial.println("[ERR] OLED not found");
  beginMatrix();
}

static String missingText() {
  const ClassRule& r = currentRule();
  if (r.missingHelmet && r.missingVest) return "HELM + ROMPI";
  if (r.missingHelmet) return "HELM";
  if (r.missingVest) return "ROMPI";
  return app.snap.cls.length() ? "kelas " + app.snap.cls : "-";
}

// Baris yang menunjukkan output model, mis. "ML tanpa_helm 91%"
static String predictionText() {
  const Snapshot& s = app.snap;
  if (!s.cls.length()) return "";
  String t = s.driver == Driver::ML ? "ML " : (s.driver == Driver::RULE ? "RULE " : "TEST ");
  t += s.cls;
  if (s.conf >= 0) t += " " + String((int)roundf(s.conf * 100)) + "%";
  return t;
}

// Gambar ulang hanya jika isinya berubah (transfer I2C penuh cukup lama dan bisa membuat tombol terlewat)
void drawDisplay() {
  static String lastContent;
  if (!oledOk) return;

  const char* title = "";
  String line1, line2;
  switch (app.state) {
    case State::FAULT: title = "OFFLINE"; line1 = "Vision tidak aktif"; line2 = isGate() ? "Gerbang terkunci" : "Monitoring berhenti"; break;
    case State::IDLE:
      title = grantHold() == Hold::NONE ? "SIAP" : "TUNGGU";
      switch (grantHold()) {
        case Hold::NONE: line1 = "Silakan mendekat"; break;
        case Hold::DATA: line1 = "Data tersendat"; break;
        case Hold::DARK: line1 = "Gambar gelap"; line2 = "Nyalakan lampu"; break;
        case Hold::PEOPLE: line1 = "Memeriksa orang"; break;
      }
      break;
    case State::GRANTED: title = "MASUK"; line1 = "APD lengkap"; line2 = predictionText(); break;
    case State::DENIED: title = "DITOLAK"; line1 = "Kurang: " + missingText(); line2 = predictionText(); break;
    case State::NORMAL:
      title = app.snap.dark ? "GELAP" : "AMAN";  // tidak terlihat bukan berarti aman
      line1 = app.snap.dark ? String("Nyalakan lampu") : "Orang: " + String(app.snap.personCount);
      line2 = predictionText();
      break;
    case State::WARNING:
    case State::ALARM:
      title = app.state == State::ALARM ? "ALARM!" : "AWAS";
      line1 = currentRule().zone == ZoneAct::NORMAL ? String("Orang tidak terlihat")  // masa tunggu ZONE_EMPTY_HOLD_MS
                                                    : missingText() + " " + String(violationSeconds(), 0) + "s";
      line2 = predictionText();
      break;
  }
  String header = String("IRIS ") + nodeName() + (isTest() ? " [TEST]" : " [LIVE]") +
                  (mqttConnected() ? " *" : "");  // * = terhubung ke broker
  String content = header + title + line1 + line2;
  if (content == lastContent) return;
  lastContent = content;

  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.print(header);
  oled.drawLine(0, 10, 127, 10, SSD1306_WHITE);
  oled.setTextSize(2);
  oled.setCursor(0, 16);
  oled.print(title);
  oled.setTextSize(1);
  oled.setCursor(0, 40);
  oled.print(line1);
  oled.setCursor(0, 52);
  oled.print(line2);
  oled.display();
}
#else
void beginDisplay() { beginMatrix(); }
void drawDisplay() {}
#endif

// Satu kata sekali tampil, supaya hurufnya setinggi layar. Yang kurang ditampilkan bergantian: PAKAI, HELM, ROMPI.
static const char* workerWord() {
  switch (app.state) {
    case State::FAULT: return isGate() ? "TUTUP" : "PUTUS";
    case State::IDLE: return grantHold() == Hold::NONE ? "SIAP" : grantHold() == Hold::DARK ? "LAMPU" : "tunggu";
    case State::GRANTED: return "MASUK";
    case State::NORMAL: return app.snap.dark ? "LAMPU" : "AMAN";
    case State::DENIED: case State::WARNING: case State::ALARM: break;
  }
  const ClassRule& r = currentRule();
  const char* words[3] = {"PAKAI"};
  int n = 1;
  if (r.missingHelmet) words[n++] = "HELM";
  if (r.missingVest) words[n++] = "ROMPI";
  if (n == 1) return "tunggu";  // kelas tidak dikenal, atau orangnya sesaat hilang selagi peringatan
  return words[(millis() - app.stateSince) / MATRIX_WORD_MS % n];
}

void drawWorkerDisplay() { matrixShow(workerWord()); }

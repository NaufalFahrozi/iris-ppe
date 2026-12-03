// IRIS — firmware node ESP32 (gerbang & zona).
// Sumber: LIVE (prediksi classifier ML via MQTT) atau TEST (tombol). Rancangan: docs/design.md
// Aktuator dipicu oleh KELAS prediksi lewat tabel CLASS_TABLE, bukan aturan if-else per sensor.
#include <Arduino.h>
#include <DHT.h>
#include <Wire.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <time.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <PubSubClient.h>

#include "ca_cert.h"
#include "config.h"

// ---------- Tipe ----------
enum class Role { GATE, ZONE };
enum class Source { LIVE, TEST };
enum class State { FAULT, IDLE, GRANTED, DENIED, NORMAL, WARNING, ALARM };
enum class Driver { ML, RULE, TEST };  // asal kelas: classifier, fallback aturan (detection tanpa prediksi), tombol

// ---------- Kelas prediksi -> aksi aktuator ----------
// Satu baris per kelas classifier. Firmware hanya mencari baris kelas yang diterima lalu menjalankan aksinya.
enum class GateAct { IDLE, GRANT, DENY };
enum class ZoneAct { NORMAL, ESCALATE, ALARM };  // ESCALATE: WARNING dulu, ALARM bila durasi >= ZONE_ALARM_S

struct ClassRule {
  const char* name;     // nama kelas (huruf kecil)
  GateAct gate;
  ZoneAct zone;
  bool siren;           // relay sirene ikut menyala saat DENIED
  bool missingHelmet;   // untuk teks OLED/status
  bool missingVest;
};

const ClassRule CLASS_TABLE[] = {
    {"kosong", GateAct::IDLE, ZoneAct::NORMAL, false, false, false},
    {"patuh", GateAct::GRANT, ZoneAct::NORMAL, false, false, false},
    {"tanpa_helm", GateAct::DENY, ZoneAct::ESCALATE, false, true, false},
    {"tanpa_rompi", GateAct::DENY, ZoneAct::ESCALATE, false, false, true},
    {"tanpa_apd", GateAct::DENY, ZoneAct::ALARM, true, true, true},
    {"bahaya", GateAct::DENY, ZoneAct::ALARM, true, false, false},
};
// Kelas tak dikenal -> respons terkuat (fail-safe)
const ClassRule UNKNOWN_RULE = {"?", GateAct::DENY, ZoneAct::ALARM, true, false, false};

// Hasil prediksi terakhir (dari MQTT atau dari tombol uji)
struct Snapshot {
  String cls = "";                // kelas ternormalisasi; "" = belum ada data
  float conf = -1;                // keyakinan model 0..1; -1 = tidak ada
  String model = "";
  Driver driver = Driver::ML;
  int personCount = 0;
  float maxViolationS = -1;       // durasi dari server; -1 = tidak ada, pakai timer lokal
  unsigned long receivedMs = 0;   // 0 = belum pernah menerima data
};

// Tombol aktif-LOW dengan debounce; pressed() true sekali per tekanan
struct Button {
  int pin;
  bool stable = false;
  bool lastRead = false;
  unsigned long changedAt = 0;

  void begin() { pinMode(pin, INPUT_PULLUP); }

  bool pressed() {
    bool reading = digitalRead(pin) == LOW;
    unsigned long now = millis();
    if (reading != lastRead) {
      lastRead = reading;
      changedAt = now;
    }
    if (now - changedAt > DEBOUNCE_MS && reading != stable) {
      stable = reading;
      return stable;
    }
    return false;
  }
};

// ---------- Objek global ----------
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
bool oledOk = false;
Servo gateServo;
WiFiClientSecure tlsClient;
PubSubClient mqtt(tlsClient);

Button btnPerson{PIN_BTN_PERSON}, btnHelmet{PIN_BTN_HELMET}, btnVest{PIN_BTN_VEST}, btnReset{PIN_BTN_RESET};

Role role;
Source source;
State state = State::FAULT;
unsigned long stateSince = 0;
Snapshot snap;
DHT dht(PIN_DHT, DHT11);

// Bacaan sensor terakhir (NAN / -1 = tidak tersedia)
struct Sensors {
  float tempC = NAN, hum = NAN;
  int ldrRaw = -1, lightPct = -1;
  int pir = -1, ir = -1;
} sensors;
unsigned long lastSensorMs = 0, lastSensorLogMs = 0;

bool testPerson = false, testHelmet = false, testVest = false;  // nilai simulasi (mode TEST)
unsigned long violationStartMs = 0;  // timer lokal pelanggaran zona
unsigned long gateRearmUntil = 0;    // palang tidak boleh buka lagi sebelum waktu ini
bool alarmAcked = false;             // buzzer dibungkam supervisor
bool gateOpen = false;
unsigned long lastStatusMs = 0, lastDisplayMs = 0;
String lastCls;
unsigned long lastPredictionTopicMs = 0;  // terakhir menerima topic prediction khusus

bool wifiUp = false;
unsigned long lastWifiAttemptMs = 0, lastMqttAttemptMs = 0;
unsigned long lastHeartbeatMs = 0;   // 0 = belum pernah menerima heartbeat
String lastDetectionSummary;         // log MQTT hanya saat isi prediksi berubah

// ---------- Utilitas ----------
const char* stateName(State s) {
  switch (s) {
    case State::FAULT: return "FAULT";
    case State::IDLE: return "IDLE";
    case State::GRANTED: return "GRANTED";
    case State::DENIED: return "DENIED";
    case State::NORMAL: return "NORMAL";
    case State::WARNING: return "WARNING";
    case State::ALARM: return "ALARM";
  }
  return "?";
}

const char* nodeName() { return role == Role::GATE ? NODE_GATE : NODE_ZONE; }

String topicFor(const char* leaf) { return String(MQTT_TOPIC_PREFIX) + "/" + nodeName() + "/" + leaf; }
String heartbeatTopic() { return String(MQTT_TOPIC_PREFIX) + "/server/heartbeat"; }

// Detik Unix dari NTP; 0 jika jam belum tersinkron
uint32_t nowTs() {
  time_t t = time(nullptr);
  return t > 1700000000 ? (uint32_t)t : 0;
}

// Nama kelas dari server -> bentuk baku tabel (huruf kecil; kurang_* disamakan dengan tanpa_*)
String normalizeClass(String c) {
  c.trim();
  c.toLowerCase();
  if (c == "kurang_helm") return "tanpa_helm";
  if (c == "kurang_rompi") return "tanpa_rompi";
  return c;
}

const ClassRule& ruleFor(const String& cls) {
  for (const ClassRule& r : CLASS_TABLE)
    if (cls == r.name) return r;
  return UNKNOWN_RULE;
}

const ClassRule& currentRule() { return ruleFor(snap.cls); }
bool violating() { return currentRule().zone != ZoneAct::NORMAL; }

const char* driverName(Driver d) {
  switch (d) {
    case Driver::ML: return "ml";
    case Driver::RULE: return "rule";
    case Driver::TEST: return "test";
  }
  return "?";
}

String missingList() {
  const ClassRule& r = currentRule();
  String s;
  if (r.missingHelmet) s += "helmet";
  if (r.missingVest) s += s.length() ? ",vest" : "vest";
  return s.length() ? s : "-";
}

void addMissingArray(JsonDocument& doc) {
  const ClassRule& r = currentRule();
  JsonArray arr = doc["missing"].to<JsonArray>();
  if (r.missingHelmet) arr.add("helmet");
  if (r.missingVest) arr.add("vest");
}

String missingText() {  // untuk OLED (Bahasa Indonesia)
  const ClassRule& r = currentRule();
  if (r.missingHelmet && r.missingVest) return "HELM + ROMPI";
  if (r.missingHelmet) return "HELM";
  if (r.missingVest) return "ROMPI";
  if (snap.cls == "bahaya") return "AREA BAHAYA";
  return snap.cls.length() ? "kelas " + snap.cls : "-";
}

// Baris OLED yang menunjukkan output model, mis. "ML tanpa_helm 91%"
String predictionText() {
  if (!snap.cls.length()) return "";
  String t = snap.driver == Driver::ML ? "ML " : (snap.driver == Driver::RULE ? "RULE " : "TEST ");
  t += snap.cls;
  if (snap.conf >= 0) t += " " + String((int)roundf(snap.conf * 100)) + "%";
  return t;
}

// Data dianggap basi jika deteksi (atau heartbeat server, pada mode LIVE) berhenti melewati batas
bool dataStale() {
  unsigned long now = millis();
  if (snap.receivedMs == 0 || now - snap.receivedMs > FAILSAFE_TIMEOUT_MS) return true;
  if (source == Source::LIVE && (lastHeartbeatMs == 0 || now - lastHeartbeatMs > FAILSAFE_TIMEOUT_MS)) return true;
  return false;
}

// Durasi pelanggaran zona: utamakan nilai server (tracking per orang), fallback timer lokal
float violationSeconds() {
  if (!violating()) return 0;
  if (snap.maxViolationS >= 0) return snap.maxViolationS;
  return violationStartMs ? (millis() - violationStartMs) / 1000.0f : 0;
}

// ---------- Aktuator ----------
void setLeds(bool green, bool yellow, bool red) {
  digitalWrite(PIN_LED_GREEN, green);
  digitalWrite(PIN_LED_YELLOW, yellow);
  digitalWrite(PIN_LED_RED, red);
}

void setGate(bool open) {
  if (open == gateOpen) return;
  gateOpen = open;
  gateServo.write(open ? SERVO_OPEN_DEG : SERVO_CLOSED_DEG);
  Serial.printf("[ACT] servo=%d gate=%s\n", open ? SERVO_OPEN_DEG : SERVO_CLOSED_DEG, open ? "open" : "closed");
}

// Buzzer aktif (rakitan fisik) cukup HIGH/LOW; piezo pasif (Wokwi) butuh nada PWM
void buzzerTone(bool on) {
  static int last = -1;
  if (on == last) return;
  last = on;
  if (BUZZER_ACTIVE) digitalWrite(PIN_BUZZER, on ? HIGH : LOW);
  else ledcWriteTone(PIN_BUZZER, on ? BUZZER_FREQ_HZ : 0);
}

// Relay sirene (opsional): nyala saat ALARM, atau DENIED untuk kelas yang ditandai siren; mati bila di-ack
void updateRelay() {
  if (!USE_RELAY) return;
  static int last = -1;
  bool on = !alarmAcked && (state == State::ALARM || (state == State::DENIED && currentRule().siren));
  if (on == last) return;
  last = on;
  digitalWrite(PIN_RELAY, on != RELAY_ACTIVE_LOW ? HIGH : LOW);
  Serial.printf("[ACT] relay=%s\n", on ? "ON" : "OFF");
}

// Pola buzzer: bip singkat saat GRANTED, bip berulang saat DENIED/ALARM (kecuali di-ack)
void updateBuzzer() {
  unsigned long t = millis() - stateSince;
  bool on = false;
  if (state == State::GRANTED) on = t < 120;
  else if ((state == State::DENIED || state == State::ALARM) && !alarmAcked) on = (t % 500) < 250;
  buzzerTone(on);
}

// LED berdasarkan state; kuning berkedip saat FAULT
void updateLeds() {
  bool blink = (millis() / 400) % 2;
  switch (state) {
    case State::FAULT: setLeds(false, blink, false); break;
    case State::IDLE: setLeds(false, false, false); break;
    case State::GRANTED: case State::NORMAL: setLeds(true, false, false); break;
    case State::WARNING: setLeds(false, true, false); break;
    case State::DENIED: case State::ALARM: setLeds(false, false, true); break;
  }
}

// Gambar ulang OLED hanya jika isinya berubah (transfer I2C penuh cukup lama dan bisa membuat tombol terlewat)
void drawDisplay() {
  static String lastContent;
  if (!oledOk) return;

  const char* title = "";
  String line1, line2;
  switch (state) {
    case State::FAULT: title = "OFFLINE"; line1 = "Vision tidak aktif"; line2 = role == Role::GATE ? "Gerbang terkunci" : "Monitoring berhenti"; break;
    case State::IDLE: title = "SIAP"; line1 = "Silakan mendekat"; break;
    case State::GRANTED: title = "MASUK"; line1 = "APD lengkap"; line2 = predictionText(); break;
    case State::DENIED: title = "DITOLAK"; line1 = "Kurang: " + missingText(); line2 = predictionText(); break;
    case State::NORMAL:
      title = "AMAN";
      line1 = "Orang: " + String(snap.personCount);
      line2 = predictionText();
      break;
    case State::WARNING:
    case State::ALARM:
      title = state == State::ALARM ? "ALARM!" : "AWAS";
      line1 = missingText() + " " + String(violationSeconds(), 0) + "s";
      line2 = predictionText();
      break;
  }
  String header = String("IRIS ") + nodeName() + (source == Source::TEST ? " [TEST]" : " [LIVE]") +
                  (mqtt.connected() ? " *" : "");  // * = terhubung ke broker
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

// ---------- Status & event: Serial + MQTT ----------
void publishJson(const String& topic, JsonDocument& doc, bool retained) {
  if (!mqtt.connected()) return;
  String payload;
  serializeJson(doc, payload);
  if (!mqtt.publish(topic.c_str(), payload.c_str(), retained)) Serial.printf("[MQTT] publish failed topic=%s\n", topic.c_str());
}

void publishStatus() {
  JsonDocument doc;
  doc["ts"] = nowTs();
  doc["node"] = nodeName();
  doc["mode"] = role == Role::GATE ? "gate" : "zone";
  doc["source"] = source == Source::TEST ? "test" : "live";
  doc["state"] = stateName(state);
  doc["gate"] = gateOpen ? "open" : "closed";
  addMissingArray(doc);
  doc["person_count"] = snap.personCount;
  doc["violation_s"] = serialized(String(violationSeconds(), 1));
  doc["cls"] = snap.cls;
  if (snap.conf >= 0) doc["conf"] = serialized(String(snap.conf, 2));
  doc["driver"] = driverName(snap.driver);
  String line;
  serializeJson(doc, line);
  Serial.printf("[STATUS] %s\n", line.c_str());
  publishJson(topicFor("status"), doc, true);  // retained: dashboard langsung tahu status terakhir
}

int eventLevel(const char* type) {
  if (!strcmp(type, "fault")) return 3;
  if (!strcmp(type, "denied") || !strcmp(type, "alarm")) return 2;
  if (!strcmp(type, "warning")) return 1;
  return 0;
}

void publishEvent(const char* type) {
  Serial.printf("[EVENT] node=%s type=%s cls=%s missing=%s persons=%d duration_s=%.1f\n",
                nodeName(), type, snap.cls.c_str(), missingList().c_str(), snap.personCount, violationSeconds());
  JsonDocument doc;
  doc["ts"] = nowTs();
  doc["node"] = nodeName();
  doc["type"] = type;
  doc["level"] = eventLevel(type);
  addMissingArray(doc);
  doc["person_count"] = snap.personCount;
  doc["duration_s"] = serialized(String(violationSeconds(), 1));
  doc["cls"] = snap.cls;
  if (snap.conf >= 0) doc["conf"] = serialized(String(snap.conf, 2));
  publishJson(topicFor("event"), doc, false);
}

// ---------- State machine ----------
void enterState(State next) {
  State prev = state;
  state = next;
  stateSince = millis();
  alarmAcked = false;
  Serial.printf("[STATE] %s -> %s cls=%s missing=%s persons=%d\n", stateName(prev), stateName(next),
                snap.cls.c_str(), missingList().c_str(), snap.personCount);

  setGate(next == State::GRANTED);
  if (prev == State::GRANTED && next == State::IDLE) gateRearmUntil = millis() + GATE_REARM_MS;

  if (next == State::FAULT) publishEvent("fault");
  else if (prev == State::FAULT) publishEvent("recovered");
  if (next == State::GRANTED) publishEvent("granted");
  if (next == State::DENIED) publishEvent("denied");
  if (next == State::WARNING) publishEvent("warning");
  if (next == State::ALARM) publishEvent("alarm");
  if (next == State::NORMAL && (prev == State::WARNING || prev == State::ALARM)) publishEvent("cleared");

  drawDisplay();
  publishStatus();
  lastStatusMs = millis();
}

// Aksi gerbang diambil dari baris kelas prediksi (CLASS_TABLE)
State evaluateGate() {
  if (dataStale()) return State::FAULT;
  switch (currentRule().gate) {
    case GateAct::IDLE: return State::IDLE;
    case GateAct::DENY: return State::DENIED;  // kelas terburuk di ROI melanggar -> palang tutup
    case GateAct::GRANT:
      if (state == State::GRANTED) {
        return millis() - stateSince < OPEN_WINDOW_MS ? State::GRANTED : State::IDLE;  // jendela buka habis
      }
      return millis() < gateRearmUntil ? State::IDLE : State::GRANTED;
  }
  return State::FAULT;
}

// Aksi zona juga dari baris kelas; ESCALATE memakai durasi pelanggaran (kebijakan eskalasi, bukan klasifikasi)
State evaluateZone() {
  if (dataStale()) return State::FAULT;
  ZoneAct act = currentRule().zone;
  if (act == ZoneAct::NORMAL) {
    violationStartMs = 0;
    return State::NORMAL;
  }
  if (violationStartMs == 0) violationStartMs = millis();
  if (act == ZoneAct::ALARM) return State::ALARM;
  float d = violationSeconds();
  if (d >= ZONE_ALARM_S) return State::ALARM;
  if (d >= ZONE_WARN_S) return State::WARNING;
  return State::NORMAL;  // pelanggaran singkat diabaikan (hindari alarm palsu)
}

// ---------- Input ----------
void handleReset(const char* origin) {
  if ((state == State::DENIED || state == State::ALARM) && !alarmAcked) {
    alarmAcked = true;
    Serial.printf("[INPUT] reset (%s) -> alarm acknowledged (buzzer off)\n", origin);
  } else {
    Serial.printf("[INPUT] reset (%s) pressed (no active alarm)\n", origin);
  }
}

void readModeSwitches() {
  Role r = digitalRead(PIN_SW_ROLE) == HIGH ? Role::ZONE : Role::GATE;
  Source s = digitalRead(PIN_SW_SOURCE) == HIGH ? Source::TEST : Source::LIVE;
  if (r == role && s == source) return;
  bool roleChanged = r != role;
  role = r;
  source = s;
  Serial.printf("[MODE] role=%s source=%s node=%s\n", role == Role::GATE ? "GATE" : "ZONE",
                source == Source::TEST ? "TEST" : "LIVE", nodeName());
  snap = Snapshot();  // data mode lama tidak berlaku
  violationStartMs = 0;
  gateRearmUntil = 0;
  if (roleChanged && mqtt.connected()) mqtt.disconnect();  // sambung ulang dengan topic node yang baru
  enterState(State::FAULT);
}

// Kelas dari helm/rompi satu orang. Hanya untuk mode TEST dan fallback saat server tidak mengirim prediksi.
const char* classFromPpe(bool person, bool helmet, bool vest) {
  if (!person) return "kosong";
  if (helmet && vest) return "patuh";
  if (!helmet && !vest) return "tanpa_apd";
  return helmet ? "tanpa_rompi" : "tanpa_helm";
}

int classSeverity(const String& c) {  // untuk memilih orang terburuk pada fallback
  if (c == "tanpa_apd") return 3;
  if (c == "tanpa_helm") return 2;
  if (c == "tanpa_rompi") return 1;
  return 0;
}

// Mode TEST: tombol toggle mensimulasikan hasil prediksi satu orang
void readTestButtons() {
  bool changed = false;
  if (btnPerson.pressed()) { testPerson = !testPerson; changed = true; }
  if (btnHelmet.pressed()) { testHelmet = !testHelmet; changed = true; }
  if (btnVest.pressed()) { testVest = !testVest; changed = true; }
  if (changed) Serial.printf("[INPUT] person=%d helmet=%d vest=%d\n", testPerson, testHelmet, testVest);

  snap.personCount = testPerson ? 1 : 0;
  snap.cls = classFromPpe(testPerson, testHelmet, testVest);  // tombol meniru keluaran classifier
  snap.conf = -1;
  snap.model = "";
  snap.driver = Driver::TEST;
  snap.maxViolationS = -1;
  snap.receivedMs = millis();  // tombol selalu "segar"
}

// ---------- MQTT: pesan masuk ----------
// Isi Snapshot dari objek prediksi classifier: {"cls"|"label", "conf"|"confidence", "model", "violation_s"}
void readPrediction(JsonVariantConst p, Snapshot& s) {
  const char* cls = p["cls"] | (p["label"] | "");
  s.cls = normalizeClass(cls);
  s.conf = p["conf"] | (p["confidence"] | -1.0f);
  s.model = p["model"] | "";
  s.driver = Driver::ML;
  if (!p["violation_s"].isNull()) s.maxViolationS = p["violation_s"].as<float>();
}

void commitSnapshot(Snapshot& s) {
  s.receivedMs = millis();
  snap = s;
  String summary = snap.cls + "/" + snap.personCount + "/" + driverName(snap.driver);
  if (summary != lastDetectionSummary) {
    lastDetectionSummary = summary;
    Serial.printf("[ML] cls=%s conf=%.2f model=%s driver=%s persons=%d\n", snap.cls.c_str(), snap.conf,
                  snap.model.length() ? snap.model.c_str() : "-", driverName(snap.driver), snap.personCount);
  }
}

// detection: {"ts":..,"person_count":1,"persons":[{"id":1,"helmet":false,"vest":true,"cls":"TANPA_HELM","conf":0.91,
//             "violation_s":4.5}],"violators":[1],"prediction":{"cls":"TANPA_HELM","conf":0.91,"model":"random_forest",
//             "violation_s":4.5}}
void handleDetection(JsonDocument& doc) {
  if (source != Source::LIVE) return;  // mode TEST memakai tombol
  JsonVariantConst pred = doc["prediction"];
  // Server mengirim prediksi di topic sendiri: detection tanpa prediksi diabaikan agar tidak menimpanya
  if (pred.isNull() && lastPredictionTopicMs && millis() - lastPredictionTopicMs < FAILSAFE_TIMEOUT_MS) return;

  Snapshot s;
  JsonArrayConst persons = doc["persons"].as<JsonArrayConst>();
  s.personCount = doc["person_count"] | (int)persons.size();
  if (!pred.isNull()) {
    readPrediction(pred, s);  // jalur utama Stage 3: kelas dari classifier
  } else {
    // Fallback (server lama / simulator Stage 2): kelas orang terburuk dari helm/rompi per orang
    String worst = s.personCount > 0 ? "patuh" : "kosong";
    for (JsonObjectConst p : persons) {
      String c = classFromPpe(true, p["helmet"] | false, p["vest"] | false);
      if (classSeverity(c) > classSeverity(worst)) worst = c;
      if (!p["violation_s"].isNull()) s.maxViolationS = max(s.maxViolationS, p["violation_s"].as<float>());
    }
    s.cls = worst;
    s.driver = Driver::RULE;
  }
  commitSnapshot(s);
}

// prediction (topic khusus, opsional): {"ts":..,"label":"tanpa_helm","confidence":0.91,"person_count":1,...}
void handlePrediction(JsonDocument& doc) {
  if (source != Source::LIVE) return;
  lastPredictionTopicMs = millis();
  Snapshot s;
  s.personCount = doc["person_count"] | 0;
  readPrediction(doc.as<JsonVariantConst>(), s);
  commitSnapshot(s);
}

// ---------- Sensor lingkungan (Stage 3): dibaca berkala, dikirim ke server sebagai fitur/data dashboard ----------
void readSensors() {
  if (USE_DHT) {
    float t = dht.readTemperature(), h = dht.readHumidity();
    sensors.tempC = t;  // NAN bila gagal baca
    sensors.hum = h;
  }
  if (USE_LDR) {
    sensors.ldrRaw = analogRead(PIN_LDR);
    int bright = LDR_DARK_IS_HIGH ? 4095 - sensors.ldrRaw : sensors.ldrRaw;
    sensors.lightPct = (int)roundf(bright * 100.0f / 4095.0f);
  }
  if (USE_PIR) sensors.pir = digitalRead(PIN_PIR) == HIGH;
  if (USE_IR) sensors.ir = digitalRead(PIN_IR) == LOW;  // modul IR: LOW = ada halangan
}

// sensors: {"ts":..,"node":"gate1","ldr":2710,"light_pct":34,"pir":1,"ir":0,"temp_c":29.0,"hum":71}
void publishSensors() {
  JsonDocument doc;
  doc["ts"] = nowTs();
  doc["node"] = nodeName();
  if (sensors.ldrRaw >= 0) {
    doc["ldr"] = sensors.ldrRaw;
    doc["light_pct"] = sensors.lightPct;
  }
  if (sensors.pir >= 0) doc["pir"] = sensors.pir;
  if (sensors.ir >= 0) doc["ir"] = sensors.ir;
  if (!isnan(sensors.tempC)) doc["temp_c"] = serialized(String(sensors.tempC, 1));
  if (!isnan(sensors.hum)) doc["hum"] = serialized(String(sensors.hum, 0));
  publishJson(topicFor("sensors"), doc, false);

  if (millis() - lastSensorLogMs >= 10000 || lastSensorLogMs == 0) {  // Serial cukup tiap 10 s
    lastSensorLogMs = millis();
    String line;
    serializeJson(doc, line);
    Serial.printf("[SENSOR] %s\n", line.c_str());
  }
}

void sensorLoop() {
  if (!(USE_DHT || USE_LDR || USE_PIR || USE_IR)) return;
  static int lastPir = -1;
  bool pirChanged = false;
  if (USE_PIR) {  // gerakan dikirim langsung, tidak menunggu periode
    int pir = digitalRead(PIN_PIR) == HIGH;
    pirChanged = lastPir >= 0 && pir != lastPir;
    lastPir = pir;
  }
  if (pirChanged || lastSensorMs == 0 || millis() - lastSensorMs >= SENSOR_PERIOD_MS) {
    lastSensorMs = millis();
    readSensors();
    publishSensors();
  }
}

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  String t(topic);
  if (t == heartbeatTopic()) {
    if (lastHeartbeatMs == 0 || millis() - lastHeartbeatMs > FAILSAFE_TIMEOUT_MS) Serial.println("[MQTT] heartbeat ok");
    lastHeartbeatMs = millis();
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) {
    Serial.printf("[MQTT] invalid JSON on %s\n", topic);
    return;
  }
  if (t == topicFor("detection")) handleDetection(doc);
  else if (t == topicFor("prediction")) handlePrediction(doc);
  else if (t == topicFor("override")) {
    const char* cmd = doc["cmd"] | "";
    Serial.printf("[MQTT] rx override cmd=%s\n", cmd);
    if (!strcmp(cmd, "reset")) handleReset("mqtt");
  }
}

// ---------- Jaringan (coba ulang tiap NET_RETRY_MS, tidak menghentikan logic lokal) ----------
void networkLoop() {
  unsigned long now = millis();
  if (WiFi.status() != WL_CONNECTED) {
    if (wifiUp) {
      wifiUp = false;
      Serial.println("[NET] wifi lost");
    }
    if (lastWifiAttemptMs == 0 || now - lastWifiAttemptMs > 2 * NET_RETRY_MS) {
      lastWifiAttemptMs = now;
      Serial.printf("[NET] wifi connecting ssid=%s\n", WIFI_SSID);
      WiFi.begin(WIFI_SSID, WIFI_PASSWORD, WIFI_CHANNEL);
    }
    return;
  }
  if (!wifiUp) {
    wifiUp = true;
    Serial.printf("[NET] wifi connected ip=%s\n", WiFi.localIP().toString().c_str());
    configTime(0, 0, "pool.ntp.org", "time.google.com");
  }

  if (!mqtt.connected()) {
    if (lastMqttAttemptMs != 0 && now - lastMqttAttemptMs < NET_RETRY_MS) return;
    lastMqttAttemptMs = now;
    // Handshake TLS bisa menahan loop lama: kunci gerbang dulu agar tidak tertahan dalam keadaan terbuka
    if (source == Source::LIVE && state != State::FAULT) enterState(State::FAULT);
    String clientId = String("iris-") + nodeName() + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
    String willTopic = topicFor("status");
    String will = String("{\"node\":\"") + nodeName() + "\",\"state\":\"OFFLINE\"}";
    Serial.printf("[MQTT] connecting %s:%d (TLS) id=%s\n", MQTT_HOST, MQTT_PORT, clientId.c_str());
    bool useAuth = strlen(MQTT_USERNAME) > 0;
    bool ok = mqtt.connect(clientId.c_str(), useAuth ? MQTT_USERNAME : nullptr, useAuth ? MQTT_PASSWORD : nullptr,
                           willTopic.c_str(), 0, true, will.c_str());
    if (!ok) {
      Serial.printf("[MQTT] connect failed rc=%d\n", mqtt.state());
      return;
    }
    mqtt.subscribe(heartbeatTopic().c_str());
    mqtt.subscribe(topicFor("detection").c_str());
    mqtt.subscribe(topicFor("prediction").c_str());
    mqtt.subscribe(topicFor("override").c_str());
    Serial.printf("[MQTT] connected, subscribed %s/{%s,server}/...\n", MQTT_TOPIC_PREFIX, nodeName());
    publishStatus();
  }
  mqtt.loop();
}

// ---------- Setup & loop ----------
void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_SW_ROLE, INPUT_PULLUP);   // switch hanya menyambung ke GND; posisi lepas = HIGH
  pinMode(PIN_SW_SOURCE, INPUT_PULLUP);
  btnPerson.begin();
  btnHelmet.begin();
  btnVest.begin();
  btnReset.begin();

  gateServo.setPeriodHertz(50);
  gateServo.attach(PIN_SERVO, 500, 2400);
  gateServo.write(SERVO_CLOSED_DEG);
  if (BUZZER_ACTIVE) pinMode(PIN_BUZZER, OUTPUT);
  else ledcAttach(PIN_BUZZER, BUZZER_FREQ_HZ, 8);
  buzzerTone(false);
  if (USE_RELAY) pinMode(PIN_RELAY, OUTPUT);
  updateRelay();  // relay mati saat boot
  if (USE_PIR) pinMode(PIN_PIR, INPUT);
  if (USE_IR) pinMode(PIN_IR, INPUT);
  if (USE_LDR) analogSetPinAttenuation(PIN_LDR, ADC_11db);  // rentang penuh 0..3,3 V
  if (USE_DHT) dht.begin();

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);  // I2C fast mode: gambar OLED lebih cepat
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  if (!oledOk) Serial.println("[ERR] OLED not found");

  role = digitalRead(PIN_SW_ROLE) == HIGH ? Role::ZONE : Role::GATE;
  source = digitalRead(PIN_SW_SOURCE) == HIGH ? Source::TEST : Source::LIVE;
  Serial.printf("[BOOT] IRIS node=%s role=%s source=%s\n", nodeName(), role == Role::GATE ? "GATE" : "ZONE",
                source == Source::TEST ? "TEST" : "LIVE");

  WiFi.mode(WIFI_STA);
  tlsClient.setCACert(CA_CERT);  // verifikasi sertifikat broker (bukan setInsecure)
  tlsClient.setHandshakeTimeout(30);  // detik; 8 s terlalu singkat untuk simulasi di browser wokwi.com
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setBufferSize(2048);      // payload detection: ~350 byte untuk 1 orang, +~95 byte/orang (default 256)
  mqtt.setCallback(onMqttMessage);

  stateSince = millis();
  drawDisplay();
}

void loop() {
  networkLoop();
  readModeSwitches();
  if (source == Source::TEST) readTestButtons();
  if (btnReset.pressed()) handleReset("button");

  State next = role == Role::GATE ? evaluateGate() : evaluateZone();
  if (next != state) {
    enterState(next);
  } else if (snap.cls != lastCls) {
    Serial.printf("[STATE] %s cls=%s missing=%s\n", stateName(state), snap.cls.c_str(), missingList().c_str());
    drawDisplay();
    publishStatus();
  }
  lastCls = snap.cls;

  updateLeds();
  updateBuzzer();
  updateRelay();
  sensorLoop();
  if (millis() - lastDisplayMs > 500) {  // perbarui durasi di OLED (hanya digambar jika berubah)
    lastDisplayMs = millis();
    drawDisplay();
  }
  if (millis() - lastStatusMs > STATUS_PERIOD_MS) {
    lastStatusMs = millis();
    publishStatus();
  }
  delay(10);
}

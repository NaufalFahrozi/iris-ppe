#include "detection.h"

#include "app.h"

constexpr float MAX_VIOLATION_S = 86400;  // lebih dari sehari pasti salah kirim

// Angka di dalam batas, atau -1 ("tidak ada") kalau bukan angka, negatif, atau tak hingga
static float numberOrNone(JsonVariantConst v, float maxValue) {
  if (!v.is<float>()) return -1;
  float f = v.as<float>();
  return f >= 0 && f <= maxValue ? f : -1;
}

// Prediksi classifier: {"cls", "conf", "model", "violation_s"}
static const char* readPrediction(JsonVariantConst p, Snapshot& s) {
  if (!p.is<JsonObjectConst>()) return "prediction bukan objek";
  s.cls = normalizeClass(String(p["cls"] | "").substring(0, 24));  // nama panjang tidak boleh memenuhi OLED/status
  if (!s.cls.length()) return "cls kosong";
  if (s.personCount == 0 && ruleFor(s.cls).gate == GateAct::GRANT) return "patuh tanpa orang";
  s.conf = numberOrNone(p["conf"], 1);
  s.model = p["model"] | "";
  s.maxViolationS = numberOrNone(p["violation_s"], MAX_VIOLATION_S);  // -1 -> timer lokal, eskalasi tetap jalan
  s.driver = Driver::ML;
  return nullptr;
}

// Server lama / simulator Stage 2 tanpa classifier: kelas orang terburuk dari helm/rompi per orang
static const char* readPersons(JsonArrayConst persons, Snapshot& s) {
  if ((int)persons.size() < s.personCount) return "data orang tidak lengkap";
  String worst = persons.size() ? "patuh" : "kosong";
  for (JsonObjectConst p : persons) {
    String c = classFromPpe(true, p["helmet"] | false, p["vest"] | false);
    if (classSeverity(c) > classSeverity(worst)) worst = c;
    s.maxViolationS = max(s.maxViolationS, numberOrNone(p["violation_s"], MAX_VIOLATION_S));
  }
  s.cls = worst;
  s.driver = Driver::RULE;
  return nullptr;
}

// {"ts":..,"person_count":1,"persons":[{"id":1,"helmet":false,"vest":true,"cls":"TANPA_HELM","conf":0.91,
//   "violation_s":4.5}],"violators":[1],"prediction":{"cls":"TANPA_HELM","conf":0.91,"model":"random_forest",
//   "violation_s":4.5}}
const char* parseDetection(const JsonDocument& doc, Snapshot& out) {
  Snapshot s;
  JsonArrayConst persons = doc["persons"].as<JsonArrayConst>();
  s.personCount = doc["person_count"] | (persons.isNull() ? -1 : (int)persons.size());
  if (s.personCount < 0) return "jumlah orang tidak ada atau tidak sah";
  JsonVariantConst pred = doc["prediction"];
  const char* error = pred.isNull() ? readPersons(persons, s) : readPrediction(pred, s);
  if (!error) out = s;
  return error;
}

void commitSnapshot(Snapshot s) {
  static String lastSummary;  // log hanya saat isi prediksi berubah
  s.receivedMs = millis();
  app.snap = s;
  String summary = s.cls + "/" + s.personCount + "/" + driverName(s.driver);
  if (summary == lastSummary) return;
  lastSummary = summary;
  Serial.printf("[ML] cls=%s conf=%.2f model=%s driver=%s persons=%d\n", s.cls.c_str(), s.conf,
                s.model.length() ? s.model.c_str() : "-", driverName(s.driver), s.personCount);
}

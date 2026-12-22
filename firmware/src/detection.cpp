#include "detection.h"

#include "app.h"

// Isi Snapshot dari objek prediksi classifier: {"cls", "conf", "model", "violation_s"}
static void readPrediction(JsonVariantConst p, Snapshot& s) {
  const char* cls = p["cls"] | "";
  s.cls = normalizeClass(cls);
  s.conf = p["conf"] | -1.0f;
  s.model = p["model"] | "";
  s.driver = Driver::ML;
  if (!p["violation_s"].isNull()) s.maxViolationS = p["violation_s"].as<float>();
}

// {"ts":..,"person_count":1,"persons":[{"id":1,"helmet":false,"vest":true,"cls":"TANPA_HELM","conf":0.91,
//   "violation_s":4.5}],"violators":[1],"prediction":{"cls":"TANPA_HELM","conf":0.91,"model":"random_forest",
//   "violation_s":4.5}}
Snapshot parseDetection(const JsonDocument& doc) {
  Snapshot s;
  JsonVariantConst pred = doc["prediction"];
  JsonArrayConst persons = doc["persons"].as<JsonArrayConst>();
  s.personCount = doc["person_count"] | (int)persons.size();
  if (!pred.isNull()) {
    readPrediction(pred, s);  // jalur utama: kelas dari classifier
    return s;
  }
  // Fallback (server lama / simulator Stage 2): kelas orang terburuk dari helm/rompi per orang
  String worst = s.personCount > 0 ? "patuh" : "kosong";
  for (JsonObjectConst p : persons) {
    String c = classFromPpe(true, p["helmet"] | false, p["vest"] | false);
    if (classSeverity(c) > classSeverity(worst)) worst = c;
    if (!p["violation_s"].isNull()) s.maxViolationS = max(s.maxViolationS, p["violation_s"].as<float>());
  }
  s.cls = worst;
  s.driver = Driver::RULE;
  return s;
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

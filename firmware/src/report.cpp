#include "report.h"

#include <ArduinoJson.h>

#include "app.h"
#include "net_mqtt.h"

// Detik Unix dari NTP; 0 jika jam belum tersinkron
static uint32_t nowTs() {
  time_t t = time(nullptr);
  return t > 1700000000 ? (uint32_t)t : 0;
}

String missingList() {
  const ClassRule& r = currentRule();
  String s;
  if (r.missingHelmet) s += "helmet";
  if (r.missingVest) s += s.length() ? ",vest" : "vest";
  return s.length() ? s : "-";
}

static void addMissingArray(JsonDocument& doc) {
  const ClassRule& r = currentRule();
  JsonArray arr = doc["missing"].to<JsonArray>();
  if (r.missingHelmet) arr.add("helmet");
  if (r.missingVest) arr.add("vest");
}

static void addPrediction(JsonDocument& doc) {
  doc["cls"] = app.snap.cls;
  if (app.snap.conf >= 0) doc["conf"] = serialized(String(app.snap.conf, 2));
}

void publishStatus() {
  JsonDocument doc;
  doc["ts"] = nowTs();
  doc["node"] = nodeName();
  doc["mode"] = isGate() ? "gate" : "zone";
  doc["source"] = isTest() ? "test" : "live";
  doc["state"] = stateName(app.state);
  doc["gate"] = app.gateOpen ? "open" : "closed";
  addMissingArray(doc);
  doc["person_count"] = app.snap.personCount;
  doc["violation_s"] = serialized(String(violationSeconds(), 1));
  addPrediction(doc);
  Hold hold = app.state == State::IDLE ? grantHold() : Hold::NONE;
  if (hold != Hold::NONE) doc["held"] = hold == Hold::DATA ? "data" : hold == Hold::DARK ? "dark" : "people";
  if (app.snap.dark) doc["dark"] = true;
  doc["driver"] = driverName(app.snap.driver);
  String line;
  serializeJson(doc, line);
  Serial.printf("[STATUS] %s\n", line.c_str());
  mqttPublish("status", line, true);  // retained: dashboard langsung tahu status terakhir
}

static int eventLevel(const char* type) {
  if (!strcmp(type, "fault")) return 3;
  if (!strcmp(type, "denied") || !strcmp(type, "alarm")) return 2;
  if (!strcmp(type, "warning")) return 1;
  return 0;
}

void publishEvent(const char* type) {
  Serial.printf("[EVENT] node=%s type=%s cls=%s missing=%s persons=%d duration_s=%.1f\n",
                nodeName(), type, app.snap.cls.c_str(), missingList().c_str(), app.snap.personCount, violationSeconds());
  JsonDocument doc;
  doc["ts"] = nowTs();
  doc["node"] = nodeName();
  doc["type"] = type;
  doc["level"] = eventLevel(type);
  addMissingArray(doc);
  doc["person_count"] = app.snap.personCount;
  doc["duration_s"] = serialized(String(violationSeconds(), 1));
  addPrediction(doc);
  String payload;
  serializeJson(doc, payload);
  mqttPublish("event", payload, false);
}

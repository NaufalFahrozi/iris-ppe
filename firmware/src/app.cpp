#include "app.h"

#include "net_mqtt.h"

App app;
Flow flow;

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

const char* driverName(Driver d) {
  switch (d) {
    case Driver::ML: return "ml";
    case Driver::RULE: return "rule";
    case Driver::TEST: return "test";
  }
  return "?";
}

String topicFor(const char* leaf) { return String(MQTT_TOPIC_PREFIX) + "/" + nodeName() + "/" + leaf; }
String heartbeatTopic() { return String(MQTT_TOPIC_PREFIX) + "/server/heartbeat"; }
String modeTopic() { return String(MQTT_TOPIC_PREFIX) + "/" + BOARD_ID + "/mode"; }

bool dataStale() {
  unsigned long now = millis();
  if (app.snap.receivedMs == 0 || now - app.snap.receivedMs > FAILSAFE_TIMEOUT_MS) return true;
  if (isTest()) return false;
  return app.lastHeartbeatMs == 0 || now - app.lastHeartbeatMs > FAILSAFE_TIMEOUT_MS;
}

// Izin baru hanya dari data yang masih mengalir. Batas FAULT (8 s) terlalu longgar untuk membuka palang: orangnya bisa
// sudah berganti sejak data terakhir.
bool dataTrusted() {
  return isTest() || (flow.holdLeftMs == 0 && mqttConnected() && millis() - app.snap.receivedMs <= GRANT_FRESH_MS);
}

Hold grantHold() {
  if (!dataTrusted()) return Hold::DATA;
  if (app.snap.dark) return Hold::DARK;
  return app.snap.pending > 0 ? Hold::PEOPLE : Hold::NONE;
}

void forgetData() {
  app.snap = Snapshot();
  app.violationStartMs = app.noPpeSinceMs = app.emptySinceMs = app.unsureSinceMs = 0;
}

// Utamakan nilai server (tracking per orang), fallback timer lokal
float violationSeconds() {
  if (currentRule().zone == ZoneAct::NORMAL) return 0;
  if (app.snap.maxViolationS >= 0) return app.snap.maxViolationS;
  return app.violationStartMs ? (millis() - app.violationStartMs) / 1000.0f : 0;
}

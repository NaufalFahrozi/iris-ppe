#include "state_machine.h"

#include "actuators.h"
#include "app.h"
#include "display.h"
#include "report.h"

void enterState(State next) {
  State prev = app.state;
  app.state = next;
  app.stateSince = millis();
  app.alarmAcked = false;
  Serial.printf("[STATE] %s -> %s cls=%s missing=%s persons=%d\n", stateName(prev), stateName(next),
                app.snap.cls.c_str(), missingList().c_str(), app.snap.personCount);

  setGate(next == State::GRANTED);
  if (prev == State::GRANTED && next == State::IDLE) app.gateRearmUntil = millis() + GATE_REARM_MS;

  if (next == State::FAULT) publishEvent("fault");
  else if (prev == State::FAULT) publishEvent("recovered");
  if (next == State::GRANTED) publishEvent("granted");
  if (next == State::DENIED) publishEvent("denied");
  if (next == State::WARNING) publishEvent("warning");
  if (next == State::ALARM) publishEvent("alarm");
  if (next == State::NORMAL && (prev == State::WARNING || prev == State::ALARM)) publishEvent("cleared");

  drawDisplay();
  publishStatus();
  app.lastStatusMs = millis();
}

// Aksi gerbang diambil dari baris kelas prediksi (CLASS_TABLE)
static State evaluateGate() {
  switch (currentRule().gate) {
    case GateAct::IDLE: return State::IDLE;
    case GateAct::DENY: return State::DENIED;  // kelas terburuk di ROI melanggar -> palang tutup
    case GateAct::GRANT:
      if (app.state == State::GRANTED) {
        return millis() - app.stateSince < OPEN_WINDOW_MS ? State::GRANTED : State::IDLE;  // jendela buka habis
      }
      return millis() < app.gateRearmUntil ? State::IDLE : State::GRANTED;
  }
  return State::FAULT;
}

// Aksi zona juga dari baris kelas; ESCALATE memakai durasi pelanggaran (kebijakan eskalasi, bukan klasifikasi)
static State evaluateZone() {
  ZoneAct act = currentRule().zone;
  if (act == ZoneAct::NORMAL) {
    app.violationStartMs = 0;
    return State::NORMAL;
  }
  if (app.violationStartMs == 0) app.violationStartMs = millis();
  if (act == ZoneAct::ALARM) return State::ALARM;
  float d = violationSeconds();
  if (d >= ZONE_ALARM_S) return State::ALARM;
  if (d >= ZONE_WARN_S) return State::WARNING;
  return State::NORMAL;  // pelanggaran singkat diabaikan (hindari alarm palsu)
}

State evaluate() {
  if (dataStale()) return State::FAULT;
  return isGate() ? evaluateGate() : evaluateZone();
}

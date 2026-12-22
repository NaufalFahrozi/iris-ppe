#include "state_machine.h"

#include "actuators.h"
#include "app.h"
#include "display.h"
#include "report.h"
#include "trace.h"

void enterState(State next) {
  State prev = app.state;
  app.state = next;
  app.stateSince = millis();
  app.alarmAcked = false;
  Serial.printf("[STATE] %s -> %s cls=%s missing=%s persons=%d\n", stateName(prev), stateName(next),
                app.snap.cls.c_str(), missingList().c_str(), app.snap.personCount);

  // Yang dilihat dan didengar orang didahulukan; MQTT dan OLED butuh puluhan milidetik
  setGate(next == State::GRANTED);
  traceMark(TracePoint::SERVO);
  updateIndicators();
  traceMark(TracePoint::LED);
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
  traceMark(TracePoint::DONE);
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

// Milidetik sejak `since`, yang mulai dihitung pada panggilan pertama
static unsigned long heldFor(unsigned long& since) {
  if (since == 0) since = millis();
  return millis() - since;
}

// Aksi zona juga dari baris kelas; ESCALATE memakai durasi pelanggaran (kebijakan eskalasi, bukan klasifikasi).
// Deteksi yang berkedip tidak boleh menyalakan atau memadamkan alarm: selama peringatan/alarm, state hanya turun
// kalau semua orang patuh, atau kamera benar-benar kosong selama ZONE_EMPTY_HOLD_MS.
static State evaluateZone() {
  bool alerting = app.state == State::WARNING || app.state == State::ALARM;
  ZoneAct act = currentRule().zone;
  if (act != ZoneAct::ALARM) app.noPpeSinceMs = 0;
  if (act == ZoneAct::NORMAL) {
    if (alerting && currentRule().gate == GateAct::IDLE && heldFor(app.emptySinceMs) < ZONE_EMPTY_HOLD_MS) return app.state;
    app.violationStartMs = app.emptySinceMs = 0;
    return State::NORMAL;
  }
  app.emptySinceMs = 0;
  if (app.violationStartMs == 0) app.violationStartMs = millis();

  float d = violationSeconds();
  if (d >= ZONE_ALARM_S || app.state == State::ALARM) return State::ALARM;
  if (act == ZoneAct::ALARM && heldFor(app.noPpeSinceMs) >= ZONE_NO_PPE_HOLD_MS) return State::ALARM;
  if (d >= ZONE_WARN_S || app.state == State::WARNING) return State::WARNING;
  return State::NORMAL;  // pelanggaran singkat diabaikan (hindari alarm palsu)
}

State evaluate() {
  if (dataStale()) return State::FAULT;
  return isGate() ? evaluateGate() : evaluateZone();
}

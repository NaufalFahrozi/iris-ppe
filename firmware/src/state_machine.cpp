#include "state_machine.h"

#include "actuators.h"
#include "app.h"
#include "display.h"
#include "net_mqtt.h"
#include "report.h"
#include "trace.h"

void enterState(State next) {
  State prev = app.state;
  app.state = next;
  app.stateSince = millis();
  app.alarmAcked = false;
  app.unsureSinceMs = 0;
  Serial.printf("[STATE] %s -> %s cls=%s missing=%s persons=%d\n", stateName(prev), stateName(next),
                app.snap.cls.c_str(), missingList().c_str(), app.snap.personCount);

  // Yang dilihat dan didengar orang didahulukan; MQTT dan OLED butuh puluhan milidetik
  setGate(next == State::GRANTED);
  traceMark(TracePoint::SERVO);
  updateIndicators();
  traceMark(TracePoint::LED);
  drawWorkerDisplay();
  if (prev == State::GRANTED && (next == State::IDLE || next == State::FAULT)) {
    app.rearming = true;
    app.gateClosedMs = millis();
  }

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

// Data terus tersendat sehingga masa tahan tidak kunjung habis: gerbang tidak bisa melayani, jadi tampilkan FAULT
static bool flowBroken() {
  return !isTest() && flow.holdLeftMs > 0 && millis() - flow.holdSinceMs > BACKLOG_HOLD_MAX_MS + FAILSAFE_TIMEOUT_MS;
}

// Milidetik sejak `since`, yang mulai dihitung pada panggilan pertama
static unsigned long heldFor(unsigned long& since) {
  if (since == 0) since = millis();
  return millis() - since;
}

// Aksi gerbang diambil dari baris kelas prediksi (CLASS_TABLE)
static State evaluateGate() {
  if (app.rearming && millis() - app.gateClosedMs >= GATE_REARM_MS) app.rearming = false;
  GateAct act = currentRule().gate;
  // Patuh sesudah kosong selagi ada yang belum dinilai: bisa jadi orang lain yang mewarisi riwayat orang yang tadi pergi
  bool sure = act == GateAct::DENY || (act == GateAct::GRANT && app.snap.pending == 0);
  if (sure) app.emptySinceMs = 0;
  if (act == GateAct::DENY) return State::DENIED;  // kelas terburuk di ROI melanggar -> palang tutup
  if (flowBroken()) return State::FAULT;
  if (app.state == State::GRANTED) {
    // Orang yang hilang sekejap dari deteksi tidak menutup palang, kecuali sudah ada orang lain yang belum dinilai
    bool gone = act == GateAct::IDLE || app.emptySinceMs != 0;
    bool present = !gone || (app.snap.pending == 0 && heldFor(app.emptySinceMs) < GATE_EMPTY_HOLD_MS);
    if (grantHold() == Hold::NONE) app.unsureSinceMs = 0;
    else if (heldFor(app.unsureSinceMs) >= GATE_UNSURE_MS) present = false;
    if (OPEN_LIMIT_MS && millis() - app.stateSince >= OPEN_LIMIT_MS) present = false;
    return present ? State::GRANTED : State::IDLE;
  }
  return act == GateAct::GRANT && !app.rearming && grantHold() == Hold::NONE ? State::GRANTED : State::IDLE;
}

// Pelanggaran yang sudah pantas membunyikan alarm: lewat ZONE_ALARM_S, atau tanpa helm dan rompi sekaligus
static bool alarmDue() {
  bool noPpe = currentRule().zone == ZoneAct::ALARM && heldFor(app.noPpeSinceMs) >= ZONE_NO_PPE_HOLD_MS;
  return noPpe || violationSeconds() >= ZONE_ALARM_S;
}

// Semua yang terlihat patuh, tapi belum tentu pelanggarnya sudah lengkap: bisa jadi cuma tidak terdeteksi sekejap
static bool violatorMissing() {
  return currentRule().gate == GateAct::IDLE || app.snap.pending > 0 || app.snap.personCount < app.violationPersons;
}

// Aksi zona juga dari baris kelas; ESCALATE memakai durasi pelanggaran (kebijakan eskalasi, bukan klasifikasi).
// Deteksi yang berkedip tidak boleh menyalakan atau memadamkan alarm: selama peringatan/alarm, state hanya turun
// kalau semua orang patuh, atau pelanggarnya tidak terlihat lagi selama ZONE_EMPTY_HOLD_MS.
static State evaluateZone() {
  bool alerting = app.state == State::WARNING || app.state == State::ALARM;
  ZoneAct act = currentRule().zone;
  if (act != ZoneAct::ALARM) app.noPpeSinceMs = 0;
  if (act == ZoneAct::NORMAL) {
    if (alerting && violatorMissing() && heldFor(app.emptySinceMs) < ZONE_EMPTY_HOLD_MS) return app.state;
    app.violationStartMs = app.emptySinceMs = 0;
    return State::NORMAL;
  }
  app.emptySinceMs = 0;
  app.violationPersons = app.snap.personCount;
  if (app.violationStartMs == 0) app.violationStartMs = millis();

  float longest = max(violationSeconds(), app.snap.longestViolationS);  // bisa orang lain, bukan yang terberat
  if (alarmDue() || longest >= ZONE_ALARM_S || app.state == State::ALARM) return State::ALARM;
  if (longest >= ZONE_WARN_S || app.state == State::WARNING) return State::WARNING;
  return State::NORMAL;  // pelanggaran singkat diabaikan (hindari alarm palsu)
}

// Selama alarm ditahan, orangnya bisa berganti tanpa state berubah. Bungkaman hanya berlaku untuk pelanggaran yang sudah
// ada saat RESET ditekan; pelanggaran sesudahnya membunyikan alarm lagi dengan batas yang sama seperti biasa.
bool ackExpired() {
  if (isGate() || app.state != State::ALARM || !app.alarmAcked) return false;
  if (app.snap.afterAckViolationS >= ZONE_ALARM_S) return true;  // bisa tertutup pelanggar lain yang lebih berat
  if (app.snap.maxViolationS < 0) return false;
  long lasted = app.snap.maxViolationS * 1000, startedAfterAck = (long)(app.snap.receivedMs - app.ackedMs) - lasted;
  // noPpeSinceMs masih menghitung orang yang dibungkam, jadi orang barunya sendiri juga harus sudah selama itu
  return startedAfterAck > 0 && lasted >= (long)ZONE_NO_PPE_HOLD_MS && alarmDue();
}

State evaluate() {
  if (dataStale()) return State::FAULT;
  return isGate() ? evaluateGate() : evaluateZone();
}

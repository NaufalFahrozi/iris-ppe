// Keadaan node yang dipakai bersama semua modul, plus pertanyaan yang dijawab dari keadaan itu.
#pragma once
#include "config.h"
#include "ppe_class.h"
#include "types.h"

struct App {
  Role role = Role::GATE;
  Source source = Source::LIVE;
  State state = State::FAULT;
  unsigned long stateSince = 0;
  Snapshot snap;
  bool gateOpen = false;
  bool alarmAcked = false;            // buzzer dibungkam supervisor
  unsigned long ackedMs = 0;          // kapan dibungkam
  unsigned long violationStartMs = 0; // timer lokal pelanggaran zona
  unsigned long noPpeSinceMs = 0;     // sejak kapan kelas beraksi ALARM (tanpa_apd) terlihat terus; 0 = tidak sedang
  unsigned long emptySinceMs = 0;     // sejak kapan orang hilang selagi peringatan/alarm; 0 = tidak sedang
  unsigned long gateRearmUntil = 0;   // palang tidak boleh buka lagi sebelum waktu ini
  unsigned long lastHeartbeatMs = 0;  // 0 = belum pernah menerima heartbeat
  unsigned long lastStatusMs = 0;
};
extern App app;

inline bool isGate() { return app.role == Role::GATE; }
inline bool isTest() { return app.source == Source::TEST; }
inline const char* nodeName() { return isGate() ? NODE_GATE : NODE_ZONE; }
inline const ClassRule& currentRule() { return ruleFor(app.snap.cls); }

const char* stateName(State s);
const char* driverName(Driver d);
String topicFor(const char* leaf);   // <prefix>/<node>/<leaf>
String heartbeatTopic();
bool dataStale();                    // deteksi (atau heartbeat server, mode LIVE) berhenti melewati batas
void forgetData();                   // buang data deteksi dan hitungan waktunya; node FAULT sampai data baru masuk
float violationSeconds();            // durasi pelanggaran zona

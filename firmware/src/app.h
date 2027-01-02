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
  unsigned long emptySinceMs = 0;     // sejak kapan orang hilang selagi palang terbuka atau peringatan/alarm; 0 = tidak
  int violationPersons = 0;           // jumlah orang saat pelanggaran zona terakhir terlihat
  unsigned long unsureSinceMs = 0;    // sejak kapan kamera tidak bisa dipastikan selagi palang terbuka; 0 = pasti
  bool rearming = false;              // palang baru menutup, belum boleh dibuka sampai GATE_REARM_MS sejak gateClosedMs
  unsigned long gateClosedMs = 0;
  unsigned long lastHeartbeatMs = 0;  // 0 = belum pernah menerima heartbeat
  unsigned long lastStatusMs = 0;
};
extern App app;

// Stream pesan deteksi, terpisah dari App: sambung ulang dan pindah mode tidak boleh menghapus masa tahan.
struct Flow {
  bool started = false;               // sudah pernah menerima deteksi; lastMs baru berlaku setelah ini
  unsigned long lastMs = 0;
  unsigned long holdLeftMs = 0;       // izin ditahan sampai data mengalir selama ini lagi; 0 = tidak ditahan
  unsigned long holdSinceMs = 0;      // awal masa tahan, hanya berlaku selama holdLeftMs > 0
};
extern Flow flow;

inline bool isGate() { return app.role == Role::GATE; }
#ifdef IRIS_TEST_INPUTS
inline bool isTest() { return app.source == Source::TEST; }
#else
constexpr bool isTest() { return false; }  // rakitan fisik selalu memakai kamera
#endif
inline const char* nodeOf(Role r) { return r == Role::GATE ? NODE_GATE : NODE_ZONE; }
inline const char* nodeName() { return nodeOf(app.role); }
inline const ClassRule& currentRule() { return ruleFor(app.snap.cls); }

const char* stateName(State s);
const char* driverName(Driver d);
String topicFor(const char* leaf);   // <prefix>/<node>/<leaf>
String heartbeatTopic();
String modeTopic();                  // <prefix>/<BOARD_ID>/mode, tidak ikut berganti saat modenya pindah
bool dataStale();                    // deteksi (atau heartbeat server, mode LIVE) berhenti melewati batas
bool dataTrusted();                  // data cukup segar untuk membuka palang
Hold grantHold();                    // kenapa izin baru ditahan; NONE = boleh dibuka
void forgetData();                   // buang data deteksi dan hitungan waktunya; node FAULT sampai data baru masuk
float violationSeconds();            // durasi pelanggaran zona

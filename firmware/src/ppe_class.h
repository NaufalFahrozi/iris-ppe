// Kelas prediksi -> aksi aktuator. Aktuator dipicu oleh KELAS dari classifier lewat tabel ini,
// bukan aturan kepatuhan if-else di ESP32.
#pragma once
#include <Arduino.h>

enum class GateAct { IDLE, GRANT, DENY };
// ESCALATE: WARNING dulu, ALARM bila durasi >= ZONE_ALARM_S. ALARM: langsung, setelah ZONE_NO_PPE_HOLD_MS
enum class ZoneAct { NORMAL, ESCALATE, ALARM };

struct ClassRule {
  const char* name;     // nama kelas (huruf kecil)
  GateAct gate;
  ZoneAct zone;
  bool missingHelmet;   // untuk teks OLED/status
  bool missingVest;
};

String normalizeClass(String c);                 // huruf kecil; kurang_* disamakan dengan tanpa_*
const ClassRule& ruleFor(const String& cls);     // kelas tak dikenal -> respons terkuat (fail-safe)
const char* classFromPpe(bool person, bool helmet, bool vest);  // hanya mode TEST dan fallback tanpa prediksi
int classSeverity(const String& cls);            // untuk memilih orang terburuk pada fallback

#include "ppe_class.h"

// Satu baris per kelas classifier. Firmware hanya mencari baris kelas yang diterima lalu menjalankan aksinya.
static const ClassRule CLASS_TABLE[] = {
    {"kosong", GateAct::IDLE, ZoneAct::NORMAL, false, false},
    {"patuh", GateAct::GRANT, ZoneAct::NORMAL, false, false},
    {"tanpa_helm", GateAct::DENY, ZoneAct::ESCALATE, true, false},
    {"tanpa_rompi", GateAct::DENY, ZoneAct::ESCALATE, false, true},
    {"tanpa_apd", GateAct::DENY, ZoneAct::ALARM, true, true},
};
static const ClassRule UNKNOWN_RULE = {"?", GateAct::DENY, ZoneAct::ALARM, false, false};

String normalizeClass(String c) {
  c.trim();
  c.toLowerCase();
  if (c == "kurang_helm") return "tanpa_helm";
  if (c == "kurang_rompi") return "tanpa_rompi";
  return c;
}

const ClassRule& ruleFor(const String& cls) {
  for (const ClassRule& r : CLASS_TABLE)
    if (cls == r.name) return r;
  return UNKNOWN_RULE;
}

const char* classFromPpe(bool person, bool helmet, bool vest) {
  if (!person) return "kosong";
  if (helmet && vest) return "patuh";
  if (!helmet && !vest) return "tanpa_apd";
  return helmet ? "tanpa_rompi" : "tanpa_helm";
}

int classSeverity(const String& c) {
  if (c == "tanpa_apd") return 3;
  if (c == "tanpa_helm") return 2;
  if (c == "tanpa_rompi") return 1;
  return 0;
}

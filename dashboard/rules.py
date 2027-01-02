"""Batas waktu dan arti tiap state, supaya dashboard, simulasi, dan firmware memakai angka yang sama.

Batas waktu dibaca dari firmware/src/config.h. Kalau file-nya tidak ada atau formatnya berubah, dipakai nilai cadangan
yang sama dengan docs/design.md bagian 4.3.
"""

import re
from pathlib import Path

CONFIG_H = Path(__file__).resolve().parents[1] / "firmware" / "src" / "config.h"
_FALLBACK = {"FAILSAFE_TIMEOUT_MS": 8000, "GATE_REARM_MS": 2000, "ZONE_WARN_S": 3.0,
             "ZONE_ALARM_S": 8.0, "ZONE_EMPTY_HOLD_MS": 2000}


def read_constants(path: Path = CONFIG_H) -> dict[str, float]:
    out = dict(_FALLBACK)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for name in out:
        m = re.search(rf"\b{name}\s*=\s*([0-9.]+)", text)
        if m:
            out[name] = float(m[1])
    return out


_C = read_constants()
FAILSAFE_S = _C["FAILSAFE_TIMEOUT_MS"] / 1000
REARM_S = _C["GATE_REARM_MS"] / 1000
ZONE_WARN_S = _C["ZONE_WARN_S"]
ZONE_ALARM_S = _C["ZONE_ALARM_S"]
ZONE_EMPTY_S = _C["ZONE_EMPTY_HOLD_MS"] / 1000

# Di bawah brightness ini hasilnya diberi peringatan. Palang baru ditahan di MIN_LIGHT (vision/features.py), yang lebih
# gelap lagi. Dasarnya test set classifier: 182 baris di bawah 0,15 dijawab benar
# 73%, sedangkan 527 baris di atas 0,55 dijawab benar 84% (docs/testing-log.md)
DARK = 0.15

ITEM_LABEL = {"helmet": "Helm", "vest": "Rompi"}

# state -> (nada tampilan, label pendek)
STATE_VIEW = {
    "GRANTED": ("ok", "Terbuka"),
    "DENIED": ("stop", "Ditolak"),
    "IDLE": ("idle", "Menunggu"),
    "NORMAL": ("ok", "Aman"),
    "WARNING": ("warn", "Peringatan"),
    "ALARM": ("stop", "Alarm"),
    "FAULT": ("fault", "Kamera mati"),
    "OFFLINE": ("off", "Terputus"),
    "MOVED": ("idle", "Tidak dipakai"),  # alatnya dipindah ke titik lain, bukan rusak (store.normalize_status)
}
EVENT_LABEL = {"granted": "Izin masuk", "denied": "Ditolak", "warning": "Peringatan", "alarm": "Alarm",
               "cleared": "Selesai", "fault": "Kamera mati", "recovered": "Kamera kembali",
               "offline": "Alat terputus", "online": "Alat kembali"}  # dua terakhir dicatat store.py
DEVICE_EVENTS = ("fault", "recovered", "offline", "online")  # gangguan alat, bukan kejadian orang


def missing_text(missing) -> str:
    """["helmet","vest"] -> "Helm dan rompi"."""
    names = [ITEM_LABEL.get(m, str(m)) for m in missing or []]
    return " dan ".join([names[0], *(n.lower() for n in names[1:])]) if names else ""

"""Inferensi live classifier APD (scikit-learn) + perekam dataset CSV untuk melatihnya.

Bundel model (`models/ppe-clf.joblib`) dibuat oleh training/train_classifier.py:
    {"model": estimator sklearn, "features": [...], "classes": [...], "name": "random_forest", "trained_at": ...}
"""

import csv
import time
from collections import deque
from pathlib import Path

from features import CLASSES, FEATURES, SEVERITY, cls_from_ppe

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "ppe-clf.joblib"
SENSOR_FIELDS = ["light_pct", "light_raw", "motion", "obstacle", "temp_c", "hum"]
# Nama field sensor dari firmware boleh salah satu alias ini
_SENSOR_ALIASES = {"light_raw": ("ldr", "light_raw"), "motion": ("pir", "motion"),
                   "obstacle": ("ir", "obstacle"), "hum": ("hum", "humidity"),
                   "light_pct": ("light_pct",), "temp_c": ("temp_c",)}


class PpeClassifier:
    def __init__(self, path: Path):
        import joblib  # impor di sini agar mode rule tidak butuh scikit-learn
        bundle = joblib.load(path)
        self.model = bundle["model"]
        self.features: list[str] = bundle["features"]
        self.classes: list[str] = list(self.model.classes_)
        self.name: str = bundle.get("name", "sklearn")

    def predict_proba(self, rows: list[dict]) -> list[dict[str, float]]:
        """rows = fitur per orang (features.person_features) -> probabilitas per kelas."""
        if not rows:
            return []
        X = [[float(r.get(f, -1.0) if r.get(f) is not None else -1.0) for f in self.features] for r in rows]
        return [{c: float(p) for c, p in zip(self.classes, probs)} for probs in self.model.predict_proba(X)]


class ProbSmoother:
    """Rata-rata probabilitas per track ID dalam jendela waktu, agar kelas tidak berkedip antar-frame."""

    def __init__(self, window_s: float = 1.0, forget_s: float = 3.0):
        self.hist: dict[int, deque] = {}
        self.window_s, self.forget_s = window_s, forget_s

    def update(self, track_id: int, probs: dict[str, float], now: float) -> dict[str, float]:
        h = self.hist.setdefault(track_id, deque())
        h.append((now, probs))
        while h and now - h[0][0] > self.window_s:
            h.popleft()
        keys = probs.keys()
        return {k: sum(p[k] for _, p in h) / len(h) for k in keys}

    def prune(self, now: float) -> None:
        for tid in [t for t, h in self.hist.items() if not h or now - h[-1][0] > self.forget_s]:
            del self.hist[tid]


def node_prediction(people: list[dict], model_name: str) -> dict:
    """Prediksi level node = orang dengan pelanggaran terberat (lalu terlama). Tanpa orang -> KOSONG."""
    if not people:
        return {"cls": "KOSONG", "conf": 1.0, "model": model_name, "violation_s": 0.0}
    worst = max(people, key=lambda p: (SEVERITY.get(p["cls"], 3), p.get("violation_s", 0.0)))
    out = {"cls": worst["cls"], "conf": round(worst.get("conf", 1.0), 3), "model": model_name,
           "violation_s": worst.get("violation_s", 0.0)}
    if worst.get("probs"):
        out["probs"] = worst["probs"]
    return out


def normalize_sensors(payload: dict) -> dict:
    """Payload sensor ESP32 -> field standar (SENSOR_FIELDS); boolean jadi 0/1."""
    out = {}
    for field, aliases in _SENSOR_ALIASES.items():
        for a in aliases:
            if payload.get(a) is not None:
                v = payload[a]
                out[field] = int(v) if isinstance(v, bool) else v
                break
    return out


class DatasetLogger:
    """Menulis satu baris CSV per orang per sampel (dibatasi `rate_hz`) selama label aktif.

    Label diset dari argumen --label atau tombol keyboard (1-4); label None = jeda (tidak merekam).
    Setiap kali label berganti, nomor segmen naik. Split train/test nanti dilakukan per segmen agar frame yang
    hampir identik dari klip yang sama tidak bocor ke data uji.
    """

    COLUMNS = ["ts", "session", "segment", "node", "track_id", "label", "rule_cls", "person_count"] + FEATURES \
        + SENSOR_FIELDS

    def __init__(self, path: Path, session: str, node: str, label: str | None, rate_hz: float = 4.0,
                 single_person_only: bool = True):
        self.path, self.session, self.node = path, session, node
        self.rate_hz, self.single_person_only = rate_hz, single_person_only
        self.segment, self.rows, self.label = 0, 0, None
        self.last_write = 0.0
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists() or path.stat().st_size == 0
        self.f = open(path, "a", newline="", encoding="utf-8")
        self.w = csv.DictWriter(self.f, fieldnames=self.COLUMNS, extrasaction="ignore")
        if new:
            self.w.writeheader()
        self.set_label(label)

    def set_label(self, label: str | None) -> None:
        if label is not None and label not in CLASSES:
            raise ValueError(f"label harus salah satu dari {CLASSES}")
        if label != self.label:
            self.label = label
            if label is not None:
                self.segment += 1
            print(f"[DATA] label = {label or 'JEDA (tidak merekam)'} segmen {self.segment}", flush=True)

    def log(self, now: float, people: list[tuple[int, dict, bool, bool]], sensors: dict) -> int:
        """people = [(track_id, fitur, helm_rule, rompi_rule), ...] untuk orang di ROI. Return jumlah baris ditulis."""
        if self.label is None or not people or now - self.last_write < 1 / self.rate_hz:
            return 0
        if self.single_person_only and len(people) != 1:
            return 0  # label sesi berlaku untuk satu orang; frame dengan >1 orang dilewati agar label tidak salah
        self.last_write = now
        for tid, feats, h_rule, v_rule in people:
            self.w.writerow({"ts": round(now, 3), "session": self.session,
                             "segment": f"{self.session}-{self.segment:02d}", "node": self.node, "track_id": tid,
                             "label": self.label, "rule_cls": cls_from_ppe(h_rule, v_rule),
                             "person_count": len(people), **feats, **sensors})
        self.f.flush()
        self.rows += len(people)
        return len(people)

    def close(self) -> None:
        self.f.close()
        print(f"[DATA] {self.rows} baris ditulis ke {self.path}", flush=True)


class SensorCache:
    """Nilai sensor ESP32 terakhir dari MQTT (dipakai hanya jika umurnya <= max_age_s)."""

    def __init__(self, max_age_s: float = 10.0):
        self.values: dict = {}
        self.t = 0.0
        self.max_age_s = max_age_s

    def on_payload(self, payload) -> None:
        if not isinstance(payload, dict):
            return
        self.values, self.t = normalize_sensors(payload), time.time()

    def latest(self) -> dict:
        return self.values if time.time() - self.t <= self.max_age_s else {}

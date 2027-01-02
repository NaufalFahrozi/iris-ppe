"""Inferensi live classifier APD (scikit-learn) + perekam dataset CSV untuk melatihnya.

Bundle model (`models/ppe-clf.joblib`) dibuat oleh training/train_classifier.py:
    {"model": estimator sklearn, "features": [...], "classes": [...], "name": "logistic_regression", "trained_at": ...}
"""

import csv
from collections import deque
from pathlib import Path

import cv2

from features import CLASSES, FEATURES, SEVERITY, cls_from_ppe

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "ppe-clf.joblib"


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
    """Rata-rata probabilitas per track ID dalam time window, agar kelas tidak berkedip antar-frame."""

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


class DatasetLogger:
    """Menulis satu baris CSV per orang per sampel (dibatasi `rate_hz`) selama label aktif.

    Label diset dari argumen --label atau tombol keyboard (1-4); label None = jeda (tidak merekam).
    Setiap kali label berganti, nomor segmen naik. Split train/test nanti dilakukan per segmen agar frame yang
    hampir identik dari klip yang sama tidak bocor ke test set.
    Kolom frame_brightness (brightness seluruh frame kamera, 0..1) bukan fitur model; gunanya untuk analisis
    akurasi per kondisi cahaya di training/train_classifier.py.
    set_persons() (opsional) = kode orang yang bergiliran direkam, mis. ["C", "D"]; kode aktif ditulis di kolom person
    supaya model bisa diuji ke orang yang belum pernah dilihat. Pakai kode, bukan nama: CSV-nya ikut ke repo publik.
    """

    COLUMNS = ["ts", "session", "segment", "node", "track_id", "label", "rule_cls", "person_count"] + FEATURES \
        + ["frame_brightness", "person"]

    def __init__(self, path: Path, session: str, node: str, label: str | None, rate_hz: float = 4.0,
                 single_person_only: bool = True, frames_dir: Path | None = None):
        self.path, self.session, self.node = path, session, node
        self.rate_hz, self.single_person_only = rate_hz, single_person_only
        self.segment, self.rows, self.label, self.photo_only = 0, 0, None, False
        self.last_write = 0.0
        self.frames_dir, self.last_frame, self.frames = frames_dir, 0.0, 0
        self.persons, self.person = [], ""
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists() or path.stat().st_size == 0
        self.columns = self.COLUMNS
        if not new:  # file lama: ikuti kolomnya, supaya baris baru tidak bergeser
            with open(path, newline="", encoding="utf-8") as f:
                self.columns = next(csv.reader(f))
        self.f = open(path, "a", newline="", encoding="utf-8")
        self.w = csv.DictWriter(self.f, fieldnames=self.columns, extrasaction="ignore")
        if new:
            self.w.writeheader()
        self.set_label(label)

    def set_label(self, label: str | None) -> None:
        if label is not None and label not in CLASSES:
            raise ValueError(f"label harus salah satu dari {CLASSES}")
        self.photo_only = False
        if label != self.label:
            self.label = label
            if label is not None:
                self.segment += 1
            print(f"[DATA] label = {label or 'JEDA (tidak merekam)'} segmen {self.segment}", flush=True)

    def start(self, person: str, label: str, photo_only: bool = False) -> None:
        """Satu segmen dari record_plan.py. photo_only: simpan foto saja, tanpa baris CSV, jadi `label` boleh di luar CLASSES."""
        self.person = person
        if photo_only:
            self.segment += 1
            self.label, self.photo_only = label, True
            print(f"[DATA] foto {label} orang {person} segmen {self.segment}", flush=True)
        else:
            self.set_label(label)

    def set_persons(self, persons: list[str]) -> None:
        """Daftar kode orang; yang pertama langsung aktif."""
        if "person" not in self.columns:
            raise SystemExit(f"[DATA] {self.path} dibuat tanpa kolom person. Pakai nama file baru untuk sesi ini.")
        self.persons = [p.strip() for p in persons if p.strip()]
        self.person = self.persons[0] if self.persons else ""
        print(f"[DATA] orang = {self.person}", flush=True)

    def next_person(self) -> None:
        """Pindah ke orang berikutnya. Perekaman dijeda dulu supaya satu segmen tidak berisi dua orang."""
        if self.persons:
            self.set_label(None)
            self.person = self.persons[(self.persons.index(self.person) + 1) % len(self.persons)]
            print(f"[DATA] orang = {self.person}", flush=True)

    def log(self, now: float, people: list[tuple[int, dict, bool, bool]], frame_brightness: float | None = None) -> int:
        """people = [(track_id, fitur, helm_rule, rompi_rule), ...] untuk orang di ROI. Return jumlah baris ditulis."""
        if self.label is None or self.photo_only or not people or now - self.last_write < 1 / self.rate_hz:
            return 0
        if self.single_person_only and len(people) != 1:
            return 0  # label sesi berlaku untuk satu orang; frame dengan >1 orang dilewati agar label tidak salah
        self.last_write = now
        for tid, feats, h_rule, v_rule in people:
            self.w.writerow({"ts": round(now, 3), "session": self.session,
                             "segment": f"{self.session}-{self.segment:02d}", "node": self.node, "track_id": tid,
                             "label": self.label, "rule_cls": cls_from_ppe(h_rule, v_rule),
                             "person_count": len(people), **feats, "frame_brightness": frame_brightness,
                             "person": self.person})
        self.f.flush()
        self.rows += len(people)
        return len(people)

    def save_frame(self, now: float, image) -> None:
        """Foto mentah (tanpa anotasi) maks. 1 per detik selama label aktif, untuk memeriksa dan melatih YOLO dengan
        kamera sendiri. Tetap disimpan walau tidak ada orang terdeteksi: justru itu contoh yang meleset."""
        if self.frames_dir is None or self.label is None or now - self.last_frame < 1:
            return
        self.last_frame = now
        self.frames_dir.mkdir(parents=True, exist_ok=True)
        name = f"{self.person or 'X'}_{self.label}_{self.session}-{self.segment:02d}_{int(now * 1000)}.jpg"
        self.frames += bool(cv2.imwrite(str(self.frames_dir / name), image, [cv2.IMWRITE_JPEG_QUALITY, 95]))

    def close(self) -> None:
        self.f.close()
        if self.frames_dir:
            print(f"[DATA] {self.frames} foto disimpan di {self.frames_dir}", flush=True)
        print(f"[DATA] {self.rows} baris ditulis ke {self.path}", flush=True)

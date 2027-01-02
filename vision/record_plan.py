"""Urutan rekaman data yang dipandu di layar: program menunjukkan apa yang dipakai, menghitung waktunya, lalu lanjut sendiri.

Dipakai lewat `run_vision.py --plan` (docs/panduan-rekam-dataset.md). Operator cukup menekan SPASI setelah orangnya siap,
jadi label tidak bisa lupa diganti dan segmen selalu berhenti sebelum APD dilepas.
"""

import math
import threading
from dataclasses import dataclass

import cv2
import numpy as np

COUNTDOWN_S, RECORD_S = 3.0, 15.0


@dataclass(frozen=True)
class Step:
    label: str  # kelas classifier, atau nama foto kalau photo_only
    wear: str
    pose: str
    photo_only: bool = False  # tidak masuk CSV: barang yang memang harus disaring sebelum classifier


# Diurutkan supaya ganti APD-nya sesedikit mungkin
BRIGHT = [
    Step("PATUH", "helm proyek + rompi", "hadap kamera, gerak biasa"),
    Step("PATUH", "helm proyek + rompi", "putar pelan satu lingkaran"),
    Step("TANPA_HELM", "rompi, helm DIPEGANG di samping badan", "hadap kamera, lalu putar pelan"),
    Step("HELM_MOTOR", "rompi + HELM MOTOR", "hadap kamera, lalu putar pelan", True),
    Step("TANPA_APD", "helm dan rompi DIPEGANG di depan dada", "gerak biasa, lalu menyamping"),
    Step("TANPA_ROMPI", "helm proyek, rompi DIPEGANG di samping badan", "hadap kamera, lalu putar pelan"),
    Step("TANPA_ROMPI", "helm proyek, rompi DISAMPIRKAN di bahu", "putar pelan satu lingkaran"),
]
DIM = [
    Step("TANPA_ROMPI", "helm proyek, rompi DISAMPIRKAN di bahu", "hadap kamera, lalu putar pelan"),
    Step("TANPA_ROMPI", "helm proyek, rompi DIPEGANG di depan perut", "gerak biasa, lalu menyamping"),
    Step("TANPA_APD", "helm DIKEPIT di ketiak, rompi dipegang", "gerak biasa, lalu menyamping"),
    Step("TANPA_HELM", "rompi, helm DIKEPIT di ketiak", "hadap kamera, lalu putar pelan"),
    Step("TOPI", "rompi + TOPI BIASA", "hadap kamera, lalu putar pelan", True),
    Step("HELM_MOTOR", "rompi + HELM MOTOR (warna lain kalau ada)", "hadap kamera, lalu putar pelan", True),
    Step("PATUH", "helm proyek + rompi", "putar pelan satu lingkaran"),
]
ROUNDS = [("lampu TERANG, berdiri 3-4 m", BRIGHT), ("lampu REDUP, berdiri 2 m", DIM)]


def beep(high: bool) -> None:
    def play():
        try:
            import winsound
            winsound.Beep(1400 if high else 700, 250)
        except (ImportError, RuntimeError):
            pass
    threading.Thread(target=play, daemon=True).start()


class RecordPlan:
    """Keadaan: menunggu SPASI -> hitung mundur -> merekam -> langkah berikutnya."""

    def __init__(self, persons: list[str], logger, start: int = 1, sound=beep):
        self.logger, self.sound = logger, sound
        self.items = [(place, person, step) for place, steps in ROUNDS for person in persons for step in steps]
        self.at = min(max(start, 1), len(self.items)) - 1
        self.began: float | None = None  # waktu SPASI ditekan

    @property
    def done(self) -> bool:
        return self.at >= len(self.items)

    def key(self, key: int, now: float) -> None:
        if key == ord(" ") and not self.done:
            if self.began is None:
                self.began = now
            else:  # batal, langkah yang sama diulang
                if self.logger.label:
                    print(f"[DATA] segmen {self.logger.segment} dibatalkan. Kalau sudah lebih dari 5 detik, buang nanti dengan "
                          f"--drop-segments {self.logger.session}-{self.logger.segment:02d}", flush=True)
                self._stop()
        elif key in (ord("n"), ord("b")) and self.began is None:
            self.at = min(max(self.at + (1 if key == ord("n") else -1), 0), len(self.items))

    def step(self, now: float) -> None:
        if self.began is None:
            return
        elapsed = now - self.began
        if elapsed >= COUNTDOWN_S + RECORD_S:
            self._stop()
            self.at += 1
        elif elapsed >= COUNTDOWN_S and not self.logger.label:
            _, person, step = self.items[self.at]
            self.logger.start(person, step.label, step.photo_only)
            self.sound(True)

    def _stop(self) -> None:
        self.began = None
        if self.logger.label:
            self.logger.set_label(None)
            self.sound(False)

    def lines(self, now: float) -> list[str]:
        if self.done:
            return ["SELESAI SEMUA. Tekan q.", "Terima kasih sudah bantu!"]
        place, person, step = self.items[self.at]
        if self.began is None:
            state = "SPASI = mulai   n = lewati   b = mundur"
        elif now - self.began < COUNTDOWN_S:
            state = f"SIAP... {math.ceil(COUNTDOWN_S - (now - self.began))}"
        else:
            state = f"MEREKAM, sisa {math.ceil(COUNTDOWN_S + RECORD_S - (now - self.began))} detik (SPASI = batal)"
        return [f"{self.at + 1}/{len(self.items)}  ORANG {person}  |  {place}", step.wear, step.pose, state]

    def draw(self, frame, now: float):
        """Petunjuk ditaruh di atas gambar, bukan menimpanya, supaya kepala orangnya tetap terlihat."""
        w = frame.shape[1]
        lines, scale = self.lines(now), w / 1100
        row = int(38 * scale)
        bar = np.full((row * 4 + row // 2, w, 3), (0, 0, 150) if self.logger.label else (40, 40, 40), np.uint8)
        for i, text in enumerate(lines):
            cv2.putText(bar, text, (int(14 * scale), row * (i + 1)), cv2.FONT_HERSHEY_SIMPLEX, scale,
                        (0, 255, 255) if i == 1 else (255, 255, 255), max(1, round(2 * scale)), cv2.LINE_AA)
        return np.vstack([bar, frame])

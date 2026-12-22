"""Pembaca kamera: selalu memberi frame TERBARU beserta waktu ambilnya.

Dipakai run_vision.py untuk webcam dan stream. Bedanya dengan pembaca bawaan Ultralytics:
- pemroses dibangunkan begitu frame baru datang, tidak tidur 1/FPS dulu;
- tiap frame membawa waktu ambil (time.perf_counter), dasar pengukuran latensi;
- kalau kamera mati, tidak ada frame hitam pengganti. Iterasi berhenti memberi frame, heartbeat ikut berhenti,
  dan ESP32 masuk FAULT dalam 8 detik (gerbang terkunci), bukan mengira area kosong.
"""

import threading
import time

import cv2

RETRY_S = 1.0  # jeda sebelum membuka ulang kamera yang hilang


class LatestFrame:
    def __init__(self, source, open_capture=None):
        self.source = source
        self._open = open_capture or cv2.VideoCapture
        self._cond = threading.Condition()
        self._item = None
        self._running = True
        self.dropped = 0  # frame yang dilewati karena pemroses belum selesai (wajar)
        self.lost = 0     # berapa kali kamera hilang
        self._cap = self._open(source)
        if not self._cap.isOpened():
            raise ConnectionError(f"Kamera {source} tidak bisa dibuka. Cek nomor kamera dan apakah dipakai aplikasi lain.")
        self._thread = threading.Thread(target=self._read, daemon=True, name="camera")
        self._thread.start()

    def _read(self) -> None:
        while self._running:
            ok = self._cap.grab()
            t = time.perf_counter()  # sedekat mungkin dengan saat frame diterima dari driver
            frame = None
            if ok:
                ok, frame = self._cap.retrieve()
            if not ok or frame is None:
                self._reopen()
                continue
            with self._cond:
                self.dropped += self._item is not None
                self._item = (frame, t)
                self._cond.notify()
        self._cap.release()

    def _reopen(self) -> None:
        self.lost += 1
        print(f"[VISION] kamera {self.source} tidak memberi frame, mencoba lagi (heartbeat berhenti)", flush=True)
        self._cap.release()
        time.sleep(RETRY_S)
        if self._running:
            self._cap = self._open(self.source)

    def get(self, timeout: float = 0.5):
        """(frame, waktu ambil) yang belum pernah diberikan, atau None kalau tidak ada dalam `timeout` detik."""
        with self._cond:
            if self._item is None:
                self._cond.wait(timeout)
            item, self._item = self._item, None
            return item

    def close(self) -> None:
        self._running = False
        self._thread.join(timeout=3)

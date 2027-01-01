"""Pembaca kamera: selalu memberi frame TERBARU beserta waktu ambilnya.

Dipakai run_vision.py untuk webcam dan stream. Bedanya dengan pembaca bawaan Ultralytics:
- pemroses dibangunkan begitu frame baru datang, tidak tidur 1/FPS dulu;
- tiap frame membawa waktu ambil (time.perf_counter), dasar pengukuran latency;
- kalau kamera mati, tidak ada frame hitam pengganti. Iterasi berhenti memberi frame, heartbeat ikut berhenti,
  dan ESP32 masuk FAULT dalam 8 detik (gerbang terkunci), bukan mengira area kosong.
"""

import re
import threading
import time

import cv2
import numpy as np

RETRY_S = 1.0  # jeda sebelum membuka ulang kamera yang hilang
FROZEN_S = 3.0  # gambar persis sama selama ini = driver macet, buka ulang; kamera asli selalu punya noise antar-frame


def shown_source(source) -> str:
    """Nama kamera yang aman dicetak: skema dan host saja. Kalau letak loginnya meragukan, host pun tidak dicetak."""
    text = str(source)
    if "://" not in text:
        return text
    m = re.fullmatch(r"([\w+.-]+://)(?:[^/?#@]*@)?([\w.-]+(?::\d+)?)(?:[/?#][^@]*)?", text)
    return f"{m[1]}{m[2]}/..." if m else text.split("://")[0] + "://..."


def same_picture(a, b) -> bool:
    """Sampel jarang dulu (mikrodetik); seluruh gambar dibandingkan hanya kalau sampelnya sudah sama."""
    return a.shape == b.shape and np.array_equal(a[::16, ::16], b[::16, ::16]) and np.array_equal(a, b)


def webcam_opener(exposure=None, open_capture=cv2.VideoCapture):
    """Pembuka webcam yang memasang exposure, juga saat kamera dibuka ulang. None = otomatis, -5 = terkunci di 1/32 detik.

    Webcam JETE W7 di ruangan redup memilih exposure panjang dan turun ke 15 frame baru per detik. Terkunci di -5 ia
    memberi 30, tetapi gambarnya lebih gelap. Mode otomatis dipasang terang-terangan karena webcam mengingat setting
    terakhirnya, juga setelah program ditutup.
    """
    def opened(source):
        cap = open_capture(source)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75 if exposure is None else 0.25)  # nilai OpenCV: otomatis / manual
            if exposure is not None and not cap.set(cv2.CAP_PROP_EXPOSURE, exposure):
                print("[VISION] kamera ini menolak exposure manual", flush=True)
        return cap
    return opened


class LatestFrame:
    def __init__(self, source, open_capture=None):
        self.source = source
        self._open = open_capture or cv2.VideoCapture
        self._cond = threading.Condition()
        self._item = None
        self._running = True
        self.dropped = 0  # frame yang dilewati karena pemroses belum selesai (wajar)
        self.lost = 0     # berapa kali kamera hilang
        self.problem = None  # None = gambar masuk; "hilang" atau "diam" selama belum ada gambar baru lagi
        self._cap = self._open(source)
        if not self._cap.isOpened():
            raise ConnectionError(f"Kamera {shown_source(source)} tidak bisa dibuka. Cek nomor kamera dan apakah dipakai aplikasi lain.")
        self._thread = threading.Thread(target=self._read, daemon=True, name="camera")
        self._thread.start()

    def _read(self) -> None:
        # Gambar terakhir, dan sejak kapan ditunggu berubah. `last` sengaja tidak dikosongkan saat buka ulang: kalau
        # gambarnya masih sama, itu tetap gambar basi dan tidak boleh menghidupkan heartbeat lagi.
        last, changed = None, 0.0
        while self._running:
            ok = self._cap.grab()
            t = time.perf_counter()  # sedekat mungkin dengan saat frame diterima dari driver
            frame = None
            if ok:
                ok, frame = self._cap.retrieve()
            if not ok or frame is None:
                self.problem = "hilang"
                self._reopen("tidak memberi frame")
                changed = time.perf_counter()
                continue
            if last is not None and same_picture(frame, last):  # bukan frame baru
                if t - changed > FROZEN_S:
                    self.problem = "diam"
                    self._reopen("macet di gambar yang sama")
                    changed = time.perf_counter()
                continue
            last, changed, self.problem = frame, t, None
            with self._cond:
                self.dropped += self._item is not None
                self._item = (frame, t)
                self._cond.notify()
        self._cap.release()

    def _reopen(self, why: str) -> None:
        self.lost += 1
        print(f"[VISION] kamera {shown_source(self.source)} {why}, mencoba lagi (heartbeat berhenti)", flush=True)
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

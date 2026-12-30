"""Daftar kamera di laptop ini, dan membuka kamera lewat namanya.

    .venv\\Scripts\\python vision/cameras.py                                   # lihat daftarnya
    .venv\\Scripts\\python vision/run_vision.py --source "JETE-W7" --node gate1 # nama, atau sebagian nama yang khas

Nomor kamera bergeser tiap ada kamera yang dicolok atau dicabut, jadi nomor yang tadi webcam bisa berubah jadi kamera
HP. Nama tidak bergeser. Nomornya dicari ulang setiap kamera dibuka, juga saat disambung ulang setelah kabelnya lepas.
"""

import json
import sys
import threading
import time
from pathlib import Path
from typing import NamedTuple

import cv2

# Urutan nomor OpenCV berbeda per backend, jadi daftar dan pembukaannya harus memakai backend yang sama
BACKEND = cv2.CAP_MSMF if sys.platform == "win32" else cv2.CAP_V4L2 if sys.platform.startswith("linux") else cv2.CAP_ANY


class Cam(NamedTuple):
    index: int
    name: str        # yang dipilih orang; berakhiran "(2)" kalau ada kembarannya
    path: str = ""   # alamat perangkat dari sistem operasi, berbeda untuk tiap kamera dan colokan
    model: str = ""  # nama asli tanpa akhiran


def list_cameras() -> list[Cam]:
    """Kamera yang tercolok, urut nomor. Kosong kalau tidak bisa dibaca."""
    try:
        from cv2_enumerate_cameras import enumerate_cameras
        found = [(c.path or "", c.index, (c.name or "").strip() or f"Kamera {c.index}") for c in enumerate_cameras(BACKEND)]
    except Exception as exc:  # paket belum terpasang atau driver menolak: --source nomor tetap bisa dipakai
        print(f"[VISION] daftar kamera tidak terbaca: {exc}", flush=True)
        return []
    out, seen = [], {}
    for path, index, model in sorted(found):  # urut alamat, supaya akhiran kamera kembar tidak ikut bergeser dengan nomornya
        seen[model] = seen.get(model, 0) + 1
        out.append(Cam(index, model if seen[model] == 1 else f"{model} ({seen[model]})", path, model))
    return sorted(out)


def find_camera(text: str, cameras: list[Cam]) -> Cam | None:
    """Kamera bernama `text`: yang persis sama dulu, lalu sebagian nama kalau cuma cocok dengan satu kamera."""
    want = text.strip().casefold()
    if not want:
        return None
    exact = [c for c in cameras if c.name.casefold() == want]
    part = [c for c in cameras if want in c.name.casefold()]
    return exact[0] if exact else part[0] if len(part) == 1 else None


class NamedCamera:
    """Pembuka satu kamera, dipakai juga saat menyambung ulang. Kalau kameranya tidak ada, hasilnya capture yang tertutup.

    Kamera lain tidak pernah menggantikannya, karena palang akan menilai tempat yang salah. Kamera yang pindah colokan
    masih dikenali dari namanya, kecuali kalau pernah ada kembarannya: yang tersisa bisa jadi kamera titik lain.
    """

    def __init__(self, name: str):
        self.name, self.cam, self.twins = name, None, False

    def _find(self) -> Cam | None:
        found = list_cameras()
        if self.cam is None:
            exact = [c for c in found if c.name == self.name]
            hit = exact[0] if exact else None
        else:
            same = [c for c in found if c.model == self.cam.model]
            hit = next((c for c in same if c.path == self.cam.path), None)
            if hit is None and len(same) == 1 and not self.twins:
                hit = same[0]
        if hit:
            self.cam, self.twins = hit, self.twins or sum(c.model == hit.model for c in found) > 1
        return hit

    def __call__(self, _source=None) -> cv2.VideoCapture:
        cam = self._find()
        return cv2.VideoCapture(cam.index, BACKEND) if cam else cv2.VideoCapture()


def names_text(cameras: list[Cam]) -> str:
    return ", ".join(c.name for c in cameras) or "tidak ada"


def parse_source(text: str) -> tuple[int | str, bool]:
    """(sumber, kamera atau bukan) dari --source: nomor, alamat stream, berkas/folder, atau nama kamera."""
    if text.isdigit():
        return int(text), True
    if "://" in text or Path(text).exists():
        return text, False
    found = list_cameras()
    cam = find_camera(text, found)
    if cam is None:
        raise SystemExit(f"[VISION] kamera atau berkas \"{text}\" tidak ada. Kamera yang terbaca: {names_text(found)}")
    return cam.name, True  # nama lengkap: potongan nama hanya boleh ditebak sekali, di sini


def _stdin_open() -> bool:
    """Diintip, bukan dibaca. Di Windows, read() yang sedang menunggu mengunci stdin, dan DLL yang memeriksa stdin saat
    dimuat (SciPy) ikut macet selamanya."""
    if sys.platform == "win32":
        import ctypes
        import msvcrt
        pipe = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
        return bool(ctypes.windll.kernel32.PeekNamedPipe(pipe, None, 0, None, None, None))
    import select
    return not select.select([sys.stdin], [], [], 0)[0] or bool(sys.stdin.buffer.read(1))


class Supervised:
    """Dijalankan dashboard (--supervised): keadaan kamera dilaporkan lewat stdout, satu JSON per baris, dan program ini
    berhenti sendiri saat stdin ditutup. Dashboard yang ditutup atau mati tidak meninggalkan kamera yang masih menyala."""

    def __init__(self):
        self.stop, self._last = threading.Event(), None
        threading.Thread(target=self._wait_close, daemon=True, name="supervised").start()

    def _wait_close(self):
        while _stdin_open():
            time.sleep(0.2)
        self.stop.set()

    def report(self, state: str) -> None:
        if state != self._last:
            self._last = state
            print(f"[STATE] {json.dumps(state)}", flush=True)


if __name__ == "__main__":
    for cam in list_cameras():
        print(f"  {cam.index}  {cam.name}")

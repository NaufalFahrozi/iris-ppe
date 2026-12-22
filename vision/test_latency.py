"""Uji alat ukur latensi dan pembaca kamera, tanpa kamera, broker, GPU, atau ESP32.

    .venv\\Scripts\\python vision/test_latency.py
"""

import random
import time

import numpy as np

import camera
from camera import LatestFrame
from latency import WRAP, analyse


def synthetic(seed, offset, drift, up=(0.03, 0.4), down=(0.03, 0.6), n=600):
    """Rekaman buatan dengan jawaban yang diketahui: jam ESP32 bergeser, jaringan tidak simetris."""
    r, rows, truth = random.Random(seed), [], []
    esp = lambda t: int((t + offset + t * drift) * 1e6) % WRAP
    cls, last = "PATUH", None
    for i in range(1, n + 1):
        if i % 25 == 0:
            cls = r.choice([c for c in ("PATUH", "TANPA_HELM", "TANPA_APD") if c != cls])
        cap = 1000 + i * 0.2
        ready = cap + r.uniform(0.02, 0.05)
        pub, rx = ready + 0.001, ready + 0.001 + r.uniform(*up)
        rows.append({"k": "frame", "t": pub, "cap": cap, "ready": ready, "pub": pub, "seq": i, "raw": cls, "cls": cls})
        m, tx = {"k": "trace", "seq": i, "rx": esp(rx)}, rx + 0.001
        if cls != last:
            act, tx = rx + 0.004, rx + 0.050
            m.update(servo=esp(act), led=esp(act), done=esp(tx))
            truth.append((rx - pub, act - cap))
            last = cls
        m.update(tx=esp(tx), t=tx + r.uniform(*down))
        rows.append(m)
    rows.sort(key=lambda x: x["t"])
    return rows, truth


def test_bounds_contain_truth():
    widths = []
    for seed in range(30):
        r = random.Random(seed)
        offset = r.uniform(-900, 4000) if seed % 3 else WRAP / 1e6 - 1060  # sepertiganya melewati titik balik micros()
        rows, truth = synthetic(seed, offset, r.uniform(-40e-6, 40e-6))
        a = analyse(rows)
        assert len(a["total"]) == len(truth) > 15, (len(a["total"]), len(truth))
        for (lo, hi), (ulo, uhi), (up, total) in zip(a["total"], a["up"], truth):
            assert lo - 1e-4 <= total <= hi + 1e-4, (seed, lo, total, hi)
            assert ulo - 1e-4 <= up <= uhi + 1e-4, (seed, ulo, up, uhi)
            widths.append(hi - lo)
    print(f"  rentang selalu memuat nilai sebenarnya; lebar rata-rata {sum(widths) / len(widths) * 1000:.0f} ms")


def test_symmetric_guess_would_be_wrong():
    """Alasan memakai rentang: membagi dua waktu bolak-balik meleset jauh kalau jaringan tidak simetris."""
    rows, truth = synthetic(1, 100, 0, up=(0.02, 0.03), down=(0.3, 0.5))
    sent = {r["seq"]: r for r in rows if r["k"] == "frame"}
    acted = [r for r in rows if r["k"] == "trace" and "servo" in r]
    guess = [(r["t"] - sent[r["seq"]]["pub"] - (r["tx"] - r["rx"]) / 1e6) / 2 for r in acted]
    err = sum(abs(g - t[0]) for g, t in zip(guess, truth)) / len(truth)
    assert err > 0.1
    for (lo, hi), t in zip(analyse(rows)["up"], truth):
        assert lo - 1e-4 <= t[0] <= hi + 1e-4


def test_firmware_without_trace():
    """Firmware tanpa trace: bagian ESP32 kosong, batas atas dari status tetap ada."""
    rows, _ = synthetic(2, 0, 0)
    rows = [r for r in rows if r["k"] == "frame"]
    rows += [{"k": "status", "t": r["pub"] + 0.4, "cls": r["cls"].lower(), "state": "DENIED"} for r in rows]
    rows.sort(key=lambda x: x["t"])
    a = analyse(rows)
    assert not a["total"] and a["status_bound"] and 0.4 < min(a["status_bound"]) < 0.8


class FakeCapture:
    """Kamera 100 FPS yang putus setelah 20 frame, lalu pulih saat dibuka kedua kali."""
    opened = 0

    def __init__(self, _source):
        FakeCapture.opened += 1
        self.first, self.n = FakeCapture.opened == 1, 0

    def isOpened(self):
        return True

    def grab(self):
        time.sleep(0.01)
        self.n += 1
        return not (self.first and self.n > 20)

    def retrieve(self):
        return True, np.full((2, 2, 3), self.n, np.uint8)

    def release(self):
        pass


def test_camera_reader():
    camera.RETRY_S = 0.4
    cam = LatestFrame(0, FakeCapture)
    first = cam.get()
    time.sleep(0.08)  # pemroses lambat: harus dapat frame terbaru, bukan antrean lama
    late = cam.get()
    assert late[0][0, 0, 0] - first[0][0, 0, 0] >= 4 and time.perf_counter() - late[1] < 0.05
    assert cam.dropped >= 3
    while cam.get(timeout=0.05):
        pass
    assert cam.get(timeout=0.05) is None, "kamera putus tidak boleh menghasilkan frame"
    assert cam.lost == 1
    assert cam.get(timeout=2) is not None, "kamera harus pulih sendiri"
    cam.close()


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"OK {t.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

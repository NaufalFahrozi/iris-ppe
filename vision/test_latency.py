"""Uji alat ukur latensi dan pembaca kamera, tanpa kamera, broker, GPU, atau ESP32.

    .venv\\Scripts\\python vision/test_latency.py
"""

import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

import camera
import iris_mqtt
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


class FrozenCapture(FakeCapture):
    """Kamera 100 FPS yang tetap "berhasil" tapi gambarnya berhenti berubah setelah frame ke-20, sampai dibuka ulang."""
    opened = 0

    def __init__(self, _source):
        FrozenCapture.opened += 1
        self.stuck, self.n = FrozenCapture.opened == 1, 0

    def grab(self):
        time.sleep(0.01)
        self.n += 1
        return True

    def retrieve(self):
        return True, np.full((2, 2, 3), min(self.n, 20) if self.stuck else 100 + self.n % 100, np.uint8)


def test_frozen_picture_is_a_lost_camera():
    camera.RETRY_S, camera.FROZEN_S = 0.4, 0.2
    cam = LatestFrame(0, FrozenCapture)
    end, last = time.perf_counter() + 0.6, 0  # beku mulai ±0,2 s, dianggap hilang ±0,4 s, dibuka ulang ±0,8 s
    while time.perf_counter() < end:
        item = cam.get(timeout=0.02)
        last = item[1] if item else last
    assert time.perf_counter() - last > 0.1, "gambar beku masih diberikan sebagai frame baru"
    assert cam.lost == 1
    assert cam.get(timeout=2)[0][0, 0, 0] > 100, "kamera harus pulih sendiri"
    cam.close()


def test_exposure_is_set_again_after_reopen():
    camera.RETRY_S, FakeCapture.opened = 0.1, 0
    calls = []

    class Settable(FakeCapture):
        def set(self, prop, value):
            calls.append((prop, value))
            return True
    cam = LatestFrame(0, camera.webcam_opener(-5, Settable))
    end = time.perf_counter() + 3
    while len(calls) < 4 and time.perf_counter() < end:
        cam.get(timeout=0.05)
    cam.close()
    assert calls[:2] == calls[2:4] == [(camera.cv2.CAP_PROP_AUTO_EXPOSURE, 0.25), (camera.cv2.CAP_PROP_EXPOSURE, -5)], calls

    calls.clear()  # webcam mengingat setelan lama, jadi otomatis pun harus dipasang
    camera.webcam_opener(None, Settable)(0)
    assert calls == [(camera.cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)], calls


class StillCapture(FakeCapture):
    """Gambar yang tidak pernah berubah, juga setelah dibuka ulang."""
    opened_at = []

    def __init__(self, _source):
        StillCapture.opened_at.append(time.perf_counter())
        self.n = 0

    def grab(self):
        time.sleep(0.01)
        return True

    def retrieve(self):
        return True, np.zeros((2, 2, 3), np.uint8)


def test_still_picture_is_not_sent_again_and_not_reopened_in_a_loop():
    camera.RETRY_S, camera.FROZEN_S = 0.1, 0.4
    cam = LatestFrame(0, StillCapture)
    end, got = time.perf_counter() + 1.8, 0
    while time.perf_counter() < end:
        got += cam.get(timeout=0.02) is not None
    cam.close()
    assert got == 1, f"gambar yang sama diberikan {got} kali; heartbeat ikut jalan"
    gaps = [b - a for a, b in zip(StillCapture.opened_at, StillCapture.opened_at[1:])]
    assert len(gaps) >= 2 and min(gaps) >= 0.45, gaps


def test_camera_address_is_never_printed_with_password():
    for url in ("rtsp://admin:RAHASIA@10.0.0.5:554/s1", "rtsp://admin:RAH@SIA/x@10.0.0.5/s1?a=1",
                "rtsp://10.0.0.5:554/user=admin&password=RAHASIA&channel=1", "http://10.0.0.5/video?pwd=RAHASIA",
                "rtsp://10.0.0.5:554/s1?pwd=foo@RAHASIA", "rtsp://admin:RAH?SIA@10.0.0.5/s1", "rtsp://admin:RAHASIA"):
        shown = camera.shown_source(url)
        assert "RAH" not in shown and "SIA" not in shown and shown.startswith(url.split("/")[0]), shown

        class Closed(FakeCapture):
            def isOpened(self):
                return False
        try:
            LatestFrame(url, Closed)
        except ConnectionError as exc:
            assert "RAH" not in str(exc) and "SIA" not in str(exc), exc
    assert camera.shown_source("rtsp://admin:x@10.0.0.5:554/s1") == "rtsp://10.0.0.5:554/..."
    assert camera.shown_source(1) == "1" and camera.shown_source("rekaman/a.mp4") == "rekaman/a.mp4"


def test_one_sender_per_node():
    """Dua proses di node yang sama membuat ESP32 menerima dua putusan bergantian."""
    code = "import sys, iris_mqtt; iris_mqtt.claim_node(sys.argv[1]); print('ok', flush=True); sys.stdin.read()"
    node = f"uji{time.time_ns()}"

    def start(name):
        p = subprocess.Popen([sys.executable, "-c", code, name], cwd=Path(__file__).parent, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return p, p.stdout.readline().strip()
    first, ok = start(node)
    second, refused = start(node)
    other, ok_other = start(node + "B")
    assert (ok, refused, ok_other) == ("ok", "", "ok"), (ok, refused, ok_other)
    assert node in second.stderr.read()
    first.kill(), first.wait()  # proses mati mendadak pun melepas node
    third, again = start(node)
    assert again == "ok"
    for p in (second, other, third):
        p.communicate()


def test_unusable_lock_file_is_explained():
    with tempfile.TemporaryDirectory() as tmp:
        keep, tempfile.tempdir = tempfile.tempdir, tmp
        real_open, files = open, []

        def spy(*a, **k):
            files.append(real_open(*a, **k))
            return files[-1]
        iris_mqtt.open = spy
        try:
            iris_mqtt.claim_node("uji-a")
            iris_mqtt.claim_node("uji-a")  # dipanggil lagi di proses yang sama: tetap miliknya
            assert len(files) == 1
            lock = Path(files[0].name)
            iris_mqtt._claims.clear()  # pura-pura proses lain; files[0] masih memegang kuncinya
            for expected in ("sudah dikirimi", str(lock)):
                try:
                    iris_mqtt.claim_node("uji-a")
                    raise AssertionError("harus ditolak")
                except SystemExit as exc:
                    assert expected in str(exc), exc
                assert all(f.closed for f in files[1:]), "berkas kunci yang gagal harus ditutup"
                files[0].close()
                lock.chmod(0o444)  # read-only
        finally:
            for f in files:
                f.close()
                Path(f.name).chmod(0o644)
            del iris_mqtt.open
            iris_mqtt._claims.clear()
            tempfile.tempdir = keep


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"OK {t.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

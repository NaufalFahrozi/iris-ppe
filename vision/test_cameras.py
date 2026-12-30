"""Uji pemilihan kamera lewat nama dan mode --supervised, tanpa kamera.

    .venv\\Scripts\\python vision/test_cameras.py
"""

import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import camera  # noqa: E402
import cameras  # noqa: E402



def cam(index, name, path="", model=None):
    return cameras.Cam(index, name, path or name, model or name)


PLUGGED = [cam(0, "JETE-W7"), cam(1, "Smart Connect Camera"), cam(2, "PC Camera")]


def with_cameras(plugged, fn):
    keep, cameras.list_cameras = cameras.list_cameras, lambda: plugged
    try:
        return fn()
    finally:
        cameras.list_cameras = keep


def test_find_by_name():
    assert cameras.find_camera("JETE-W7", PLUGGED).index == 0
    assert cameras.find_camera("jete", PLUGGED).index == 0 and cameras.find_camera(" smart ", PLUGGED).index == 1
    assert cameras.find_camera("camera", PLUGGED) is None, "cocok dengan dua kamera: jangan menebak"
    assert cameras.find_camera("Camera", [cam(0, "Camera"), cam(1, "Camera HP")]).index == 0, "nama persis menang"
    assert cameras.find_camera("", PLUGGED) is None and cameras.find_camera("x", []) is None


def test_same_names_get_a_number():
    fake = types.ModuleType("cv2_enumerate_cameras")
    fake.enumerate_cameras = lambda _backend: [types.SimpleNamespace(index=i, name=n, path=p)
                                               for i, n, p in ((1, "USB", "a"), (0, "USB", "b"), (2, "", None))]
    keep = sys.modules.get("cv2_enumerate_cameras")
    sys.modules["cv2_enumerate_cameras"] = fake
    try:
        assert [c[:2] for c in cameras.list_cameras()] == [(0, "USB (2)"), (1, "USB"), (2, "Kamera 2")], "akhiran mengikuti alamat"
    finally:
        sys.modules.pop("cv2_enumerate_cameras")
        if keep:
            sys.modules["cv2_enumerate_cameras"] = keep


def opened(name, *plugged):
    """Nomor yang dibuka satu pembuka kamera setiap kali menyambung ulang; None = tidak membuka apa-apa."""
    out, keep, opener = [], cameras.cv2.VideoCapture, cameras.NamedCamera(name)
    cameras.cv2.VideoCapture = lambda *a: out.append(a[0] if a else None)
    try:
        for now in plugged:
            with_cameras(now, opener)
    finally:
        cameras.cv2.VideoCapture = keep
    return out


def test_name_follows_a_shifted_number():
    phone = cam(0, "Smart Connect Camera")
    assert opened("JETE-W7", PLUGGED, [phone, cam(1, "JETE-W7")], [phone], PLUGGED) == [0, 1, None, 0]
    assert opened("JETE-W7", PLUGGED, [phone], [phone, cam(1, "JETE-W7", "colokan lain")]) == [0, None, 1], "pindah colokan"
    assert opened("USB Camera", [cam(0, "USB Camera")], [cam(0, "HD USB Camera")]) == [0, None], "nama mirip bukan kamera yang sama"


def test_twin_never_takes_over():
    gate, zone = cam(0, "USB", "a", "USB"), cam(1, "USB (2)", "b", "USB")
    zone_alone = cam(0, "USB", "b", "USB")  # kamera gerbang dicabut: kamera zona sekarang bernama "USB"
    assert opened("USB", [gate, zone], [zone_alone], [gate, zone]) == [0, None, 0]
    assert opened("USB (2)", [gate, zone], [zone_alone]) == [1, 0], "kamera yang sama tetap dikenali walau akhirannya hilang"
    assert opened("USB", [gate], [gate, zone], [zone_alone]) == [0, 0, None], "kembarannya baru dicolok belakangan"


def test_source_argument():
    parse = cameras.parse_source
    assert parse("1") == (1, True) and parse("rtsp://host/x") == ("rtsp://host/x", False)
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        assert parse(f.name) == (f.name, False)
    assert with_cameras(PLUGGED, lambda: parse("jete")) == ("JETE-W7", True)
    try:
        with_cameras(PLUGGED, lambda: parse("rekaman-salah.mp4"))
    except SystemExit as exc:
        assert "tidak ada" in str(exc) and "JETE-W7" in str(exc)
    else:
        raise AssertionError("sumber yang tidak ada harus ditolak")


class Capture:
    """Normal, lalu gambarnya diam, lalu putus, lalu normal lagi."""
    n = 0

    def isOpened(self):
        return True

    def grab(self):
        time.sleep(0.01)
        Capture.n += 1
        return not 60 <= Capture.n < 80

    def retrieve(self):
        n = Capture.n
        return True, np.full((32, 32, 3), 7 if 20 <= n < 60 else n % 251, np.uint8)

    def release(self):
        pass


def test_reader_says_what_is_wrong():
    keep = camera.RETRY_S, camera.FROZEN_S
    camera.RETRY_S, camera.FROZEN_S = 0.02, 0.1
    cam, seen = camera.LatestFrame("x", lambda _s: Capture()), []
    try:
        end = time.time() + 5
        while seen != [None, "diam", "hilang", None] and time.time() < end:
            if not seen or seen[-1] != cam.problem:
                seen.append(cam.problem)
            time.sleep(0.001)
    finally:
        cam.close()
        camera.RETRY_S, camera.FROZEN_S = keep
    assert seen == [None, "diam", "hilang", None], seen


def test_supervised_program_stops_with_its_parent():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from cameras import Supervised\n"
            "b = Supervised(); b.report('nyala'); b.report('nyala'); b.report('hilang')\n"
            "import scipy.linalg; print('dimuat', flush=True)\n"  # di Windows macet kalau stdin sedang ditahan pembaca lain
            "b.stop.wait(); print('selesai')")
    p = subprocess.Popen([sys.executable, "-c", code, str(HERE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert [p.stdout.readline().strip() for _ in range(2)] == ['[STATE] "nyala"', '[STATE] "hilang"']
    stuck = threading.Timer(30, p.kill)
    stuck.start()
    assert p.stdout.readline().strip() == "dimuat", "library tidak bisa dimuat selama menunggu perintah berhenti"
    stuck.cancel()
    time.sleep(0.5)
    assert p.poll() is None, "berjalan terus selama induknya hidup"
    p.stdin.close()
    assert p.stdout.read().strip() == "selesai" and p.wait(10) == 0


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"OK {name}", flush=True)
    print(f"{len(tests)}/{len(tests)} lulus")

"""Uji pemilihan kamera dari dashboard dengan proses sungguhan yang meniru run_vision.py, tanpa kamera dan broker.

    .venv\\Scripts\\python dashboard/test_inputs.py
"""

import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inputs as inputs_module  # noqa: E402
from inputs import Inputs  # noqa: E402

GOOD = 'import sys; print(\'[STATE] "nyala"\', flush=True); sys.stdin.read()'
LOST = 'import sys; print(\'[STATE] "hilang"\', flush=True); sys.stdin.read()'
BUSY = 'print("ConnectionError: Kamera X tidak bisa dibuka. Cek nomor kamera")'
CRASH = 'print("[VISION] weights=iris-best.pt source=X"); raise SystemExit(3)'
HANGS = 'import time; print(\'[STATE] "nyala"\', flush=True); time.sleep(60)'  # tidak peduli stdin ditutup
ROLES = {"Webcam": GOOD, "Kamera HP": GOOD, "Lepas": LOST, "Dipakai": BUSY, "Rusak": CRASH, "Macet": HANGS}


class Bench:
    def __init__(self, folder):
        self.started = []  # (node, kamera, proses)
        self.overlap = False
        self.inputs = Inputs(["gate1", "zoneA"], [8765], Path(folder), start=self.start, names=lambda: list(ROLES))

    def start(self, node, camera, _port):
        self.overlap |= any(n == node and p.poll() is None for n, _, p in self.started)
        self.overlap |= any(c == camera and p.poll() is None for _, c, p in self.started)
        proc = subprocess.Popen([sys.executable, "-c", ROLES[camera]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        self.started.append((node, camera, proc))
        return proc

    def wait(self, node, state, limit=10):
        end = time.time() + limit
        while self.inputs.status(node)["state"] != state:
            assert time.time() < end, (node, state, self.inputs.status(node))
            time.sleep(0.01)
        return self.inputs.status(node)

    def alive(self):
        return [(n, c) for n, c, p in self.started if p.poll() is None]


def test_camera_moves_with_the_box(b):
    assert b.inputs.move("gate1", "zoneA") is None and not b.started, "tidak ada kamera yang bisa dibawa"
    b.inputs.choose("gate1", "Webcam")
    b.wait("gate1", "nyala")
    assert b.inputs.move("gate1", "zoneA") is None
    assert b.wait("zoneA", "nyala")["camera"] == "Webcam" and b.inputs.status("gate1")["state"] == "mati"
    assert b.alive() == [("zoneA", "Webcam")] and not b.overlap
    b.inputs.choose("gate1", "Kamera HP")
    b.wait("gate1", "nyala")
    assert b.inputs.move("zoneA", "gate1") is None
    assert sorted(b.alive()) == [("gate1", "Kamera HP"), ("zoneA", "Webcam")], "titik yang punya kamera sendiri tidak diganggu"


def test_choose_switch_and_turn_off(b):
    assert b.inputs.status("gate1")["state"] == "mati" and not b.started, "tidak ada kamera yang menyala sendiri"
    assert b.inputs.choose("gate1", "Webcam") is None
    assert b.inputs.status("gate1")["state"] == "menyiapkan"
    on = b.wait("gate1", "nyala")
    assert on["camera"] == "Webcam" and on["port"] == 8765
    assert b.inputs.choose("gate1", "Webcam") is None and len(b.started) == 1, "pilihan yang sama tidak mengulang"
    b.inputs.choose("gate1", "Lepas")
    b.wait("gate1", "hilang")
    assert b.alive() == [("gate1", "Lepas")] and not b.overlap, "kamera lama dilepas sebelum yang baru dibuka"
    b.inputs.choose("gate1", "Lepas")
    end = time.time() + 5
    while len(b.started) < 3:
        assert time.time() < end, "yang terputus bisa dinyalakan ulang"
        time.sleep(0.01)
    b.inputs.choose("gate1", None)
    while b.alive():
        assert time.time() < end
        time.sleep(0.01)
    assert b.inputs.status("gate1") == {"node": "gate1", "camera": None, "last": "Lepas", "state": "mati", "tone": "idle", "text": "Mati",
                                        "port": None}


def test_two_points_two_cameras(b):
    b.inputs.choose("gate1", "Webcam")
    b.inputs.choose("zoneA", "Kamera HP")
    b.wait("gate1", "nyala"), b.wait("zoneA", "nyala")
    assert "titik lain" in b.inputs.choose("zoneA", "Webcam"), "satu kamera untuk satu titik"
    assert b.inputs.status("zoneA")["camera"] == "Kamera HP"
    assert {c["name"]: c["used_by"] for c in b.inputs.cameras()}["Webcam"] == "gate1"
    b.inputs.choose("gate1", None)  # lalu langsung dipindah: pemakai lama harus selesai dulu
    assert b.inputs.choose("zoneA", "Webcam") is None
    assert b.wait("zoneA", "nyala")["camera"] == "Webcam" and not b.overlap


def test_only_listed_cameras(b):
    for name in ("rtsp://x/y", "--weights=x", "rekaman.mp4", ""):
        assert b.inputs.choose("gate1", name), name
    assert not b.started and b.inputs.status("gate1")["state"] == "mati"


def test_failure_says_why_and_can_retry(b):
    b.inputs.choose("gate1", "Dipakai")
    assert "aplikasi lain" in b.wait("gate1", "gagal")["text"]
    b.inputs.choose("gate1", "Dipakai")
    b.wait("gate1", "gagal")
    assert len(b.started) == 2, "yang gagal bisa dicoba lagi"
    assert b.inputs.choose("zoneA", "Dipakai") is None, "kamera yang gagal menyala tidak terkunci di titik itu"
    b.inputs.choose("gate1", "Rusak")
    assert b.wait("gate1", "gagal")["text"] == inputs_module.SAY["gagal"][1]


def test_fast_changes_keep_only_the_last(b):
    for name in ("Webcam", "Kamera HP", "Lepas", None, "Webcam", "Kamera HP") * 3:
        b.inputs.choose("gate1", name)
    assert b.wait("gate1", "nyala")["camera"] == "Kamera HP"
    time.sleep(0.3)
    assert b.alive() == [("gate1", "Kamera HP")] and not b.overlap


def late_first(b, act):
    """Jalankan `act` selagi antrean pergantian tertahan, lalu lepaskan perintah yang lebih baru lebih dulu."""
    real, waiting = inputs_module.threading.Thread, []

    class Held:
        def __init__(self, target, args, **_):
            self.run = lambda: target(*args)

        def start(self):
            waiting.append(self.run)

    inputs_module.threading.Thread = Held
    try:
        act()
    finally:
        inputs_module.threading.Thread = real
    for run in reversed(waiting):
        run()


def test_old_command_never_stops_the_new_camera(b):
    b.inputs.choose("gate1", "Lepas")
    b.wait("gate1", "hilang")
    late_first(b, lambda: (b.inputs.choose("gate1", "Webcam"), b.inputs.choose("gate1", "Kamera HP")))
    b.wait("gate1", "nyala")
    time.sleep(0.3)
    assert b.alive() == [("gate1", "Kamera HP")] and b.inputs.status("gate1")["state"] == "nyala" and not b.overlap


def test_moved_camera_is_released_first(b):
    for leave in (None, "Kamera HP"):  # dimatikan di gerbang, atau gerbang pindah ke kamera lain
        b.inputs.choose("gate1", "Webcam")
        b.wait("gate1", "nyala")
        late_first(b, lambda: (b.inputs.choose("gate1", leave), b.inputs.choose("zoneA", "Webcam")))
        b.wait("zoneA", "nyala")
        b.wait("gate1", "nyala" if leave else "mati")
        assert sorted(b.alive()) == [("gate1", leave)] * bool(leave) + [("zoneA", "Webcam")] and not b.overlap
        b.inputs.choose("zoneA", None)


def test_failed_point_gives_up_a_camera_used_elsewhere(b):
    b.inputs.choose("gate1", "Dipakai")
    b.wait("gate1", "gagal")
    b.inputs.choose("zoneA", "Dipakai")
    assert b.inputs.status("gate1")["state"] == "mati" and b.inputs.status("gate1")["camera"] is None


def test_stuck_program_is_killed(b):
    keep, inputs_module.STOP_S = inputs_module.STOP_S, 0.3
    try:
        b.inputs.choose("gate1", "Macet")
        b.wait("gate1", "nyala")
        b.inputs.choose("gate1", "Webcam")
        b.wait("gate1", "nyala")
        assert b.alive() == [("gate1", "Webcam")] and not b.overlap
    finally:
        inputs_module.STOP_S = keep


def test_choice_is_remembered_but_not_started(b):
    b.inputs.choose("zoneA", "Kamera HP")
    b.wait("zoneA", "nyala")
    b.inputs.close()
    assert not b.alive()
    again = Bench(b.inputs.data_dir)
    assert again.inputs.status("zoneA")["last"] == "Kamera HP" and again.inputs.status("zoneA")["state"] == "mati"
    only_gate = Inputs(["gate1"], [], b.inputs.data_dir, start=b.start, names=lambda: list(ROLES))
    only_gate.choose("gate1", "Webcam")
    only_gate.close()
    assert Bench(b.inputs.data_dir).inputs.status("zoneA")["last"] == "Kamera HP", "titik yang tidak ditampilkan tidak dilupakan"
    (b.inputs.data_dir / "cameras.json").write_text("[rusak", encoding="utf-8")
    assert Bench(b.inputs.data_dir).inputs.status("zoneA")["last"] is None


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            bench = Bench(tmp)
            try:
                fn(bench)
            finally:
                bench.inputs.close()
        print(f"  lulus {name}", flush=True)
    print(f"{len(tests)}/{len(tests)} tes lulus")

"""Kamera tiap titik, dipilih dari dashboard. Tiap kamera yang menyala = satu proses vision/run_vision.py.

    inputs.choose("gate1", "JETE-W7")   # nyalakan atau ganti; None = matikan
    inputs.status("gate1")              # {"camera", "last", "state", "tone", "text", "port"}

- Yang dipegang nama kameranya, bukan nomornya (alasannya di vision/cameras.py).
- Proses vision berhenti sendiri kalau dashboard ditutup atau mati, jadi tidak ada kamera yang tertinggal menyala.
- Kamera tidak pernah menyala sendiri. Pilihan terakhir hanya diingat, supaya menyalakannya lagi cukup satu klik.
- Vision yang dijalankan lewat terminal tetap bisa dipakai. Titiknya tidak bisa direbut dari sini (iris_mqtt.claim_node).
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "vision" / "run_vision.py"
STOP_S = 5.0    # batas berhenti baik-baik (kamera dilepas dulu); lewat dari ini dimatikan paksa
SLOW_S = 25.0   # memuat model ±10 detik; lebih lama dari ini biasanya kameranya yang tidak menjawab

SAY = {  # state -> (nada, kalimat)
    "mati": ("idle", "Mati"),
    "menyiapkan": ("wait", "Siap dalam sekitar 10 detik"),
    "nyala": ("ok", "Menyala"),
    "hilang": ("bad", "Gambarnya terputus. Cek kabelnya, nanti tersambung lagi sendiri."),
    "diam": ("bad", "Gambarnya diam. Kalau ini kamera HP, nyalakan dulu kameranya di HP."),
    "gagal": ("bad", "Program kamera berhenti. Coba nyalakan lagi."),
}
SLOW = "Kamera ini lama menjawab. Tunggu sebentar atau pilih kamera lain."
CAUSES = [  # potongan output run_vision.py -> sebab yang bisa ditindaklanjuti
    ("sudah dikirimi data", "Titik ini sudah dipakai jendela IRIS vision lain. Tutup jendela itu dulu."),
    ("tidak ada. Kamera yang terbaca", "Kameranya tidak ditemukan. Cek kabelnya."),
    ("tidak bisa dibuka", "Kamera tidak bisa dibuka. Tutup aplikasi lain yang memakainya, lalu coba lagi."),
    ("No module named", "Program kameranya belum terpasang lengkap. Lihat README."),
    ("iris-best.pt", "Bobot modelnya belum ada di folder models. Lihat README."),
    ("Tidak bisa terhubung ke", "Broker tidak terjangkau. Cek internet atau broker lokalnya."),
    ("ConnectionRefusedError", "Broker lokalnya belum menyala."),
    ("getaddrinfo", "Broker tidak terjangkau. Cek internet."),
    ("TimeoutError", "Broker tidak terjangkau. Cek internet."),
]


def list_names() -> list[str]:
    """Nama kamera yang tercolok. Kosong kalau OpenCV tidak terpasang (dashboard yang dipasang untuk simulasi saja)."""
    try:
        import cameras  # vision/cameras.py; diimpor saat perlu karena OpenCV tidak ada di requirements-sim.txt
    except ImportError:
        return []
    return [cam.name for cam in cameras.list_cameras()]


def start_vision(node: str, camera: str, port: int | None) -> subprocess.Popen:
    command = [sys.executable, str(SCRIPT), f"--source={camera}", "--node", node, "--supervised"]
    if port:
        command += ["--preview-port", str(port)]
    return subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"},
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Point:
    """Kamera satu titik. Isinya hanya diubah sambil memegang `Inputs.lock`."""

    def __init__(self, port):
        self.port, self.last = port, None
        self.camera = self.proc = self.why = None
        self.opened = None  # kamera yang dipegang `proc`; saat berganti, belum tentu sama dengan `camera`
        self.state, self.since, self.turn = "mati", 0.0, 0

    @property
    def holding(self) -> str | None:
        """Kamera yang sedang dipegang titik ini. Yang gagal menyala tidak menghalangi titik lain memakainya."""
        return None if self.state == "gagal" else self.camera


class Inputs:
    def __init__(self, nodes, ports, data_dir: Path, *, start=start_vision, names=list_names):
        ports = list(ports) + [None] * len(nodes)
        self.points = {n: Point(ports[i]) for i, n in enumerate(nodes)}
        self.lock, self._start, self._names = threading.Lock(), start, names
        # Satu pergantian dalam satu waktu untuk semua titik: kamera yang pindah titik harus dilepas pemakai lamanya dulu
        self._busy = threading.Lock()
        self.data_dir, self._file = data_dir, data_dir / "cameras.json"
        try:
            saved = json.loads(self._file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self._saved = saved if isinstance(saved, dict) else {}  # termasuk titik yang tidak ditampilkan kali ini (--nodes)
        for node, point in self.points.items():
            name = self._saved.get(node)
            point.last = name if isinstance(name, str) else None

    # ---- Dibaca layar ----
    def status(self, node: str) -> dict:
        with self.lock:
            p = self.points[node]
            tone, text = SAY[p.state]
            if p.state == "gagal":
                text = p.why or text
            elif p.state == "menyiapkan" and time.monotonic() - p.since > SLOW_S:
                text = SLOW
            return {"node": node, "camera": p.camera, "last": p.last, "state": p.state, "tone": tone, "text": text,
                    "port": p.port if p.holding else None}

    def cameras(self) -> list[dict]:
        """Semua kamera yang tercolok, dan titik yang sedang memakainya."""
        names = self._names()
        with self.lock:
            used = {p.holding: n for n, p in self.points.items() if p.holding}
        return [{"name": name, "used_by": used.get(name)} for name in names]

    # ---- Perintah ----
    def choose(self, node: str, camera: str | None) -> str | None:
        """Langsung kembali; penggantiannya berjalan di background. Hasilnya kalimat error, atau None kalau diterima."""
        if camera is not None and camera not in self._names():
            return "Kamera itu sudah tidak tercolok."
        with self.lock:
            point = self.points[node]
            if camera and any(p.holding == camera for p in self.points.values() if p is not point):
                return "Kamera itu sedang dipakai titik lain. Matikan dulu di sana."
            if camera and camera == point.camera and point.state in ("menyiapkan", "nyala"):
                return None
            point.turn += 1
            point.camera, point.why, point.since = camera, None, time.monotonic()
            point.state = "menyiapkan" if camera else "mati"
            if camera:
                point.last = camera
                for p in self.points.values():  # yang gagal menyala melepas kamera ini; jangan terus menawarkan "Coba lagi"
                    if p is not point and p.camera == camera:
                        p.camera, p.state, p.why = None, "mati", None
                self._save({**self._saved, **{n: p.last for n, p in self.points.items() if p.last}})
            turn = point.turn
        threading.Thread(target=self._switch, args=(node, point, camera, turn), daemon=True, name=f"kamera-{node}").start()
        return None

    def move(self, source: str, target: str) -> str | None:
        """Kamera ikut pindah bersama alatnya. Titik tujuan yang sudah punya kamera sendiri tidak diganggu."""
        with self.lock:
            camera, taken = self.points[source].holding, self.points[target].holding
        if not camera or taken:
            return None
        self.choose(source, None)
        return self.choose(target, camera)

    def close(self):
        for node in self.points:
            self.choose(node, None)
        with self._busy:
            for point in self.points.values():
                self._stop(point)

    # ---- Di background ----
    def _switch(self, node, point, camera, turn):
        with self._busy:
            # Antrean _busy tidak urut: perintah lama yang baru dapat giliran jangan mematikan kamera pilihan terakhir
            if turn != point.turn:
                return
            self._stop(point)
            for other in self.points.values():  # pemakai lama kamera ini, kalau perintah berhentinya sendiri masih mengantre
                if camera and other.opened == camera:
                    self._stop(other)
            with self.lock:
                if turn != point.turn or not camera:  # sudah diganti lagi selama menunggu
                    return
            try:
                proc = self._start(node, camera, point.port)
            except OSError as exc:
                print(f"[KAMERA] {node}: {exc}", flush=True)
                with self.lock:
                    if turn == point.turn:
                        point.state = "gagal"
                return
            point.proc, point.opened = proc, camera
            threading.Thread(target=self._follow, args=(node, point, proc, turn), daemon=True, name=f"log-{node}").start()

    @staticmethod
    def _stop(point):
        proc, point.proc, point.opened = point.proc, None, None
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.stdin.close()  # run_vision.py --supervised menganggapnya perintah berhenti
        except OSError:
            pass
        try:
            proc.wait(STOP_S)
        except subprocess.TimeoutExpired:  # mis. driver kamera menggantung
            proc.kill()
            proc.wait()

    def _follow(self, node, point, proc, turn):
        """Teruskan output vision ke file log, dan ambil keadaan kameranya dari baris [STATE]."""
        tail = deque(maxlen=60)
        try:
            log = open(self.data_dir / f"vision-{node}.log", "w", encoding="utf-8")
        except OSError:
            log = None
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            tail.append(line)
            if log:
                log.write(line + "\n")
                log.flush()
            if line.startswith("[STATE] "):
                state = line[8:].strip('"')
                with self.lock:
                    if turn == point.turn and state in SAY:
                        point.state = state
        code = proc.wait()
        if log:
            log.close()
        with self.lock:
            if turn == point.turn:  # berhenti sendiri, bukan karena diganti dari sini
                text = "\n".join(s for s in tail if not s.startswith("[VISION] weights="))  # baris pembuka, bukan sebab
                point.state, point.why = "gagal", next((say for part, say in CAUSES if part in text), None)
                print(f"[KAMERA] {node}: vision berhenti (kode {code}), lihat {self.data_dir / f'vision-{node}.log'}", flush=True)

    def _save(self, choices):
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            self._file.write_text(json.dumps(choices, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            print(f"[KAMERA] pilihan kamera belum bisa disimpan: {exc}", flush=True)

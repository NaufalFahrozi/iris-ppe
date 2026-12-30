"""Sumber data dashboard, satu untuk seluruh proses dan dipakai bersama semua browser yang membuka dashboard."""

import argparse
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from store import DATA_DIR, HISTORY_S, MqttSource, Store  # noqa: E402  (menambahkan vision/ ke sys.path)

from inputs import Inputs  # noqa: E402
from sim import Simulator  # noqa: E402

NODE_TITLE = {"gate1": "Gerbang masuk", "zoneA": "Zona kerja A"}  # sama dengan firmware/src/config.h
NODE_SHORT = {"gate1": "Gerbang", "zoneA": "Zona A"}  # untuk tab di layar HP
MODES = ("live", "sim")


def options(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true", help="mulai dengan data simulasi, tanpa internet, ESP32, dan kamera")
    ap.add_argument("--nodes", default=",".join(NODE_TITLE), help="node yang ditampilkan, mis. gate1")
    ap.add_argument("--preview-port", default="8765,8766",
                    help="port pratinjau kamera dari run_vision.py --preview-port; 0 = mati")
    opt, _ = ap.parse_known_args(sys.argv[1:] if argv is None else argv)
    opt.nodes = [n for n in opt.nodes.split(",") if n in NODE_TITLE] or list(NODE_TITLE)
    opt.preview_port = [int(p) for p in opt.preview_port.split(",") if p.strip().isdigit() and int(p)]
    return opt


class Hub:
    """Store dan sumbernya per mode. Dibuat saat pertama diminta, supaya simulasi tidak ikut menyentuh broker."""

    def __init__(self, opt):
        self.opt, self._lock, self._made = opt, threading.Lock(), {}
        self.inputs = Inputs(opt.nodes, opt.preview_port, DATA_DIR)  # tidak menyalakan apa pun sampai dipilih

    def get(self, mode: str) -> tuple:
        with self._lock:
            if mode not in self._made:
                if mode == "sim":  # data contoh tidak dicatat ke events.csv; riwayat 30 menitnya dibuat Simulator
                    store = Store(log_csv=False, started=time.time() - HISTORY_S)
                    self._made[mode] = store, Simulator(store)
                else:
                    store = Store(log_csv=True)
                    self._made[mode] = store, MqttSource(store)
            return self._made[mode]

    @staticmethod
    def broker_up(source) -> bool | None:
        """True/False untuk broker MQTT, None untuk simulasi karena memang tidak memakai broker."""
        return source.connected if isinstance(source, MqttSource) else None

    def close(self):
        self.inputs.close()
        for _, source in self._made.values():
            source.close() if isinstance(source, MqttSource) else source.stop()

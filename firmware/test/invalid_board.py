"""Uji data invalid di board: kirim pesan `detection` malformed lewat broker, lalu periksa balasan ESP32.

    set MQTT_TOPIC_PREFIX=sic8-montblanc/uji
    .venv\\Scripts\\python firmware/test/invalid_board.py --node gate1        (alat dalam mode gerbang)
    .venv\\Scripts\\python firmware/test/invalid_board.py --node zoneA        (alat dalam mode zona)

Board harus memakai firmware uji: `pio run -d firmware -e esp32uji -t upload --upload-port COM7`. Dijalankan pada
prefix asli skrip ini menolak. Daftar pesannya sama dengan uji laptop (invalid_cases.py). Satu pesan butuh ±13 detik
karena menunggu batas FAULT 8 detik; `--quick` hanya menjalankan yang paling penting. Hasilnya juga ditulis ke CSV.
Tambahkan --virtual untuk mencoba skripnya dengan ESP32 virtual, tanpa board.
"""

import argparse
import csv
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "vision"), str(ROOT / "firmware" / "test" / "host")]
import invalid_cases as inv  # noqa: E402
import iris_mqtt  # noqa: E402

REAL_PREFIX = "sic8-montblanc/iris"
QUICK = {"json_terpotong", "bukan_json", "objek_kosong", "terlalu_besar", "tanpa_isi_orang", "patuh_tanpa_orang",
         "jumlah_orang_teks", "cls_tak_dikenal", "durasi_teks", "durasi_tak_hingga"}
STALE_S = 8


class Bench:
    def __init__(self, node):
        self.node, self.log, self.lock, self.hb = node, [], threading.Lock(), True
        t = lambda leaf: iris_mqtt.topic(node, leaf)
        self.client = iris_mqtt.connect("uji-invalid")
        for leaf in ("status", "event"):
            self.client.message_callback_add(t(leaf), lambda _c, _u, m, leaf=leaf: self._on(leaf, m.payload))
            self.client.subscribe(t(leaf))
        threading.Thread(target=self._heartbeat, daemon=True).start()

    def _on(self, leaf, payload):
        try:
            data = json.loads(payload, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
        except ValueError:
            data = {"rusak": payload[:200].decode("utf-8", "replace")}
        with self.lock:
            self.log.append((time.time(), leaf, data))

    def _heartbeat(self):
        while self.hb:
            self.client.publish(iris_mqtt.HEARTBEAT_TOPIC, "{}")
            time.sleep(1)

    def since(self, t0):
        with self.lock:
            return [x for x in self.log if x[0] >= t0]

    def send(self, payload, seconds, until=None):
        end = time.time() + seconds
        while time.time() < end:
            self.client.publish(iris_mqtt.topic(self.node, "detection"), payload)
            time.sleep(0.2)
            if until and until():
                return True
        return until is None

    def state(self):
        with self.lock:
            return next((d["state"] for _, leaf, d in reversed(self.log) if leaf == "status" and "state" in d), None)


def baseline(bench, gate):
    good = inv.j(person_count=0 if gate else 1, persons=[],
                 prediction={"cls": "KOSONG" if gate else "TANPA_APD", "conf": 0.9, "model": "uji"})
    want = "IDLE" if gate else "ALARM"
    return bench.send(good, 15, until=lambda: bench.state() == want)


def check(bench, payload, expect, gate):
    if not baseline(bench, gate):
        return [f"keadaan awal tidak tercapai (state {bench.state()}); cek board, jumper, dan prefix"]
    time.sleep(0.5)
    t0 = time.time()
    bench.send(payload, STALE_S + 3)
    time.sleep(1.5)
    seen, problems = bench.since(t0), []
    want = "FAULT" if expect == inv.REJECT else expect[0 if gate else 1]
    if bench.state() != want:
        problems.append(f"akhir {bench.state()}, harusnya {want}")
    if any(d.get("gate") == "open" or d.get("type") == "granted" for _, _, d in seen):
        problems.append("PALANG TERBUKA")
    if any(d.get("type") == "cleared" for _, _, d in seen):
        problems.append("alarm padam sendiri")
    if any("rusak" in d for _, _, d in seen):
        problems.append("payload keluar bukan JSON sah")
    if any(d.get("state") == "OFFLINE" for _, _, d in seen):
        problems.append("board terputus dari broker")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--node", choices=["gate1", "zoneA"], default="gate1")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", nargs="*", help="nama pesan tertentu")
    ap.add_argument("--virtual", action="store_true", help="pakai ESP32 virtual")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    if iris_mqtt.PREFIX == REAL_PREFIX:
        raise SystemExit("Set MQTT_TOPIC_PREFIX=sic8-montblanc/uji dulu; skrip ini tidak boleh jalan di prefix asli.")
    board = None
    if args.virtual:
        from virtual_board import VirtualBoard
        board = VirtualBoard(args.node, quiet=True)
    bench = Bench(args.node)
    cases = [c for c in inv.CASES if (not args.quick or c[0] in QUICK) and (not args.only or c[0] in args.only)]
    print(f"{len(cases)} pesan, sekitar {len(cases) * 14 / 60:.0f} menit" + (" [ESP32 VIRTUAL]" if board else ""), flush=True)
    rows, gate = [], args.node == "gate1"
    try:
        for name, payload, expect in cases:
            p = check(bench, payload, expect, gate)
            rows.append([datetime.now().isoformat(timespec="seconds"), "virtual" if board else "board", args.node, name,
                         "LULUS" if not p else "GAGAL", "; ".join(p)])
            print(f"  {rows[-1][4]}  {name:30s} {rows[-1][5]}", flush=True)
    finally:
        bench.hb = False
        if board:
            board.close()
        bench.client.loop_stop()
        bench.client.disconnect()
    ok = sum(r[4] == "LULUS" for r in rows)
    print(f"{ok}/{len(cases)} lulus")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
    sys.exit(0 if ok == len(cases) else 1)


if __name__ == "__main__":
    main()

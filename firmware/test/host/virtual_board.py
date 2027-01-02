"""ESP32 virtual: firmware yang sama, dikompilasi di laptop, berjalan real-time dan tersambung ke broker asli.

    set MQTT_TOPIC_PREFIX=sic8-montblanc/uji
    .venv\\Scripts\\python firmware/test/host/virtual_board.py --node gate1

Berguna untuk mencoba server vision, dashboard, dan skrip uji board sebelum board-nya ada. TLS, WiFi, dan pin tetap
mock (sambungan ke broker dikerjakan paho di laptop), jadi ini BUKAN pengganti uji di board.
Build-nya setara env `esp32uji` (membalas <node>/trace). Prefix asli ditolak supaya tidak mengganggu node sungguhan.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from run_host import GATE, PIN_ROLE, PIN_SOURCE, PREFIX, ROOT, ZONE, build, current_source, export_rev

sys.path.insert(0, str(ROOT / "vision"))
import iris_mqtt  # noqa: E402


class VirtualBoard:
    def __init__(self, node=GATE, quiet=False, rev=None):
        if iris_mqtt.PREFIX == PREFIX:
            raise SystemExit("Set MQTT_TOPIC_PREFIX ke prefix uji dulu, misalnya sic8-montblanc/uji.")
        self._tmp = tempfile.TemporaryDirectory(prefix="iris-vboard-", ignore_cleanup_errors=True)
        tmp, self.quiet = Path(self._tmp.name), quiet
        export_rev(rev, tmp / "src") if rev else current_source(tmp / "src")
        if rev:  # versi lama menulis prefix langsung di config.h
            cfg = tmp / "src" / "config.h"
            cfg.write_text(cfg.read_text(encoding="utf-8").replace(f'"{PREFIX}"', f'"{iris_mqtt.PREFIX}"'), encoding="utf-8")
        exe = build(tmp / "src", tmp / "board.exe", ["-DIRIS_TRACE", f'-DIRIS_TOPIC_PREFIX="{iris_mqtt.PREFIX}"'])
        self.client = iris_mqtt.connect(f"vboard-{node}")
        self.client.on_message = lambda _c, _u, m: self.send(f"0 hex {m.topic} {m.payload.hex()}")
        self.proc = subprocess.Popen([str(exe), "--live"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                     encoding="utf-8", errors="replace", bufsize=1)
        self.send(f"0 pin {PIN_ROLE} {int(node == ZONE)}")  # firmware lama dengan kabel ROLE
        self.send(f"0 nvs zone {int(node == ZONE)}")
        self.send(f"0 pin {PIN_SOURCE} 0")
        threading.Thread(target=self._pump, daemon=True).start()

    def send(self, line):
        try:
            self.proc.stdin.write(line + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            pass  # proses sudah berhenti

    def _pump(self):
        for line in self.proc.stdout:
            _, tag, rest = (line.rstrip("\n").split(" ", 2) + ["", ""])[:3]
            if tag == "SUB":
                self.client.subscribe(rest)
            elif tag == "PUB":
                topic, retain, payload = rest.split(" ", 2)
                self.client.publish(topic, payload, retain=retain == "R")
            if not self.quiet and (tag in ("SERVO", "GPIO") or re.search(r"\[(STATE|EVENT|BOOT|MQTT)\]", rest)):
                print(f"[VBOARD] {tag} {rest}", flush=True)

    def close(self):
        self.send("0 end")
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.client.loop_stop()
        self.client.disconnect()
        self._tmp.cleanup()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--node", default=GATE, choices=[GATE, ZONE])
    ap.add_argument("--seconds", type=float, default=0, help="0 = sampai Ctrl+C")
    ap.add_argument("--rev", help="pakai firmware dari commit ini")
    args = ap.parse_args()
    board = VirtualBoard(args.node, rev=args.rev)
    try:
        t0 = time.time()
        while not args.seconds or time.time() - t0 < args.seconds:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        board.close()


if __name__ == "__main__":
    main()

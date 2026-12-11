"""Catat semua pesan MQTT IRIS (detection, status, event, heartbeat) ke JSONL, untuk analisis FPS dan latency.

Jalan sendiri di jendela terpisah selama uji; Ctrl+C untuk berhenti.
    .venv\\Scripts\\python stage3-hardware\\uji-zona\\mqtt_log.py stage3-hardware\\uji-zona\\hasil\\mqtt-xxx.jsonl
Setiap baris: {"recv": waktu terima di laptop (detik epoch), "leaf": "zoneA/status" dsb., "data": payload JSON}.
Semua waktu diambil dari jam laptop yang sama, jadi selisihnya bisa dipakai sebagai latency.
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "vision"))
import iris_mqtt  # noqa: E402

out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
f = out.open("a", encoding="utf-8")
counts: dict[str, int] = {}


def make_handler(leaf: str):
    def handle(data: dict, leaf=leaf):
        f.write(json.dumps({"recv": round(time.time(), 3), "leaf": leaf, "data": data}) + "\n")
        f.flush()
        counts[leaf] = counts.get(leaf, 0) + 1
    return handle


subs = {iris_mqtt.topic(node, leaf): make_handler(f"{node}/{leaf}")
        for node in ("gate1", "zoneA") for leaf in ("detection", "status", "event")}
subs[iris_mqtt.HEARTBEAT_TOPIC] = make_handler("heartbeat")
client = iris_mqtt.connect("uji-log", subs)
print(f"[LOG] terhubung ke {iris_mqtt.HOST}, menulis ke {out}", flush=True)
try:
    while True:
        time.sleep(10)
        print(f"[LOG] {time.strftime('%H:%M:%S')} pesan: {counts}", flush=True)
except KeyboardInterrupt:
    pass
finally:
    client.disconnect()
    f.close()
    print("[LOG] selesai", flush=True)

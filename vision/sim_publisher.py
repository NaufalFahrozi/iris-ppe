"""Simulator server vision: kirim heartbeat, detection, dan explain palsu ke MQTT (tanpa kamera/YOLO).

Dipakai untuk menguji ESP32 (mode LIVE) dan dashboard sebelum pipeline vision siap.

Contoh (dari root repo):
    .venv\\Scripts\\python vision/sim_publisher.py --node gate1 --scenario compliant
    .venv\\Scripts\\python vision/sim_publisher.py --node gate1 --scenario demo
    .venv\\Scripts\\python vision/sim_publisher.py --node zoneA --scenario zone-escalation
"""

import argparse
import time

import iris_mqtt
from features import cls_from_ppe
from ppe_classifier import node_prediction
from sim_explain import example_explain, example_probs

OK = {"helmet": True, "vest": True}
NO_VEST = {"helmet": True, "vest": False}
NO_HELMET = {"helmet": False, "vest": True}
EXPLAIN_PERIOD_S = 0.5  # topic explain paling banyak 2 kali per detik

# Tiap scenario: daftar (durasi detik, daftar orang, [gelap]). Daftar kosong = ROI kosong.
SCENARIOS = {
    "empty": [(10, [])],
    "compliant": [(10, [OK])],                                   # T1
    "missing-vest": [(10, [NO_VEST])],                           # T2
    "two-one-violator": [(10, [OK, NO_HELMET])],                 # T4
    "violator-enters": [(6, [OK]), (6, [OK, NO_VEST])],          # T5
    "zone-escalation": [(3, [OK]), (12, [NO_HELMET]), (4, [OK])],  # T6 (violation_s dihitung di sini)
    "dark": [(6, [OK]), (10, [OK], True), (8, [OK])],            # lampu mati lalu menyala: izin baru ditahan
    "demo": [(4, []), (6, [OK]), (5, []), (6, [NO_VEST]), (6, [OK, NO_HELMET]), (4, [])],
}


def run(node: str, steps: list, rate_hz: float, stop_heartbeat: bool) -> None:
    client = iris_mqtt.connect("sim")
    det_topic = iris_mqtt.topic(node, "detection")
    print(f"terhubung {iris_mqtt.HOST}:{iris_mqtt.PORT}, publish ke {det_topic}")
    violation_since: dict[int, float] = {}
    last_hb = last_explain = 0.0
    for duration, people, *dark in steps:
        persons = [{"id": i + 1, "x": round((i + 0.5) / len(people), 2), **p} for i, p in enumerate(people)]
        print(f"-> {duration}s: {persons or 'ROI kosong'}{' (gelap)' if dark else ''}")
        end = time.time() + duration
        while time.time() < end:
            now = time.time()
            for p in persons:  # durasi pelanggaran per orang (meniru timer berbasis tracking ID)
                if p["helmet"] and p["vest"]:
                    violation_since.pop(p["id"], None)
                    p["violation_s"] = 0.0
                else:
                    p["violation_s"] = round(now - violation_since.setdefault(p["id"], now), 1)
                p["cls"] = cls_from_ppe(p["helmet"], p["vest"])
                p["probs"] = example_probs(p["cls"], now)
                p["conf"] = p["probs"][p["cls"]]
            # format sama dengan server vision stage 3: probs hanya di level node, payload per orang tetap kecil
            prediction = node_prediction(persons, "sim")
            payload = iris_mqtt.detection_payload([{k: v for k, v in p.items() if k != "probs"} for p in persons])
            payload["prediction"] = prediction
            payload["frame_brightness"] = 0.05 if dark else 0.5
            if dark:
                payload["dark"] = True
            iris_mqtt.publish_json(client, det_topic, payload)
            if persons and now - last_explain >= EXPLAIN_PERIOD_S:
                worst = next(p for p in persons if p["cls"] == prediction["cls"])
                iris_mqtt.publish_json(client, iris_mqtt.topic(node, "explain"),
                                       example_explain(node, worst["id"], worst["cls"], worst["probs"], now))
                last_explain = now
            if now - last_hb >= 1:
                iris_mqtt.publish_json(client, iris_mqtt.HEARTBEAT_TOPIC, {"fps": rate_hz, "source": "sim"})
                last_hb = now
            time.sleep(1 / rate_hz)
    if stop_heartbeat:
        print("selesai; heartbeat & detection DIHENTIKAN (uji fail-safe T3)")
    client.loop_stop()
    client.disconnect()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--node", default="gate1")
    ap.add_argument("--scenario", choices=SCENARIOS, default="demo")
    ap.add_argument("--rate", type=float, default=2.0, help="detection per detik")
    ap.add_argument("--loop", action="store_true", help="ulangi scenario terus")
    args = ap.parse_args()
    iris_mqtt.claim_node(args.node)
    while True:
        run(args.node, SCENARIOS[args.scenario], args.rate, stop_heartbeat=not args.loop)
        if not args.loop:
            break


if __name__ == "__main__":
    main()

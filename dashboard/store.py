"""Penampung data dashboard IRIS: simpan pesan terbaru di memori, catat event ke CSV.

Store tidak peduli dari mana datanya. Ada dua sumber yang bisa mengisinya lewat `ingest()`:
  - MqttSource  : subscribe broker HiveMQ (data asli dari ESP32, server vision, classifier)
  - sim.Simulator : data contoh di dalam proses, tanpa internet (mode simulasi)

Topic (docs/design.md bagian 5), semua di bawah <prefix>/<node>/...:
  status, event, detection   -> dari stage 2 (ESP32 + server vision)
  detection.prediction       -> stage 3: hasil classifier sklearn {"cls","conf","model","violation_s"(,"probs")}
                                cls: PATUH | TANPA_HELM | TANPA_ROMPI | TANPA_APD | KOSONG
  sensors                    -> stage 3: sensor fisik ESP32 tiap 2 s {"ldr","light_pct","pir","ir","temp_c","hum"}
                                (field boleh tidak ada; ts ESP32 bisa 0 sebelum NTP, jadi dipakai waktu terima)
  <prefix>/server/heartbeat  -> server vision hidup
"""

import csv
import json
import os
import ssl
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path

import paho.mqtt.client as mqtt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vision"))
import iris_mqtt  # noqa: E402  (konfigurasi broker & prefix dari .env)

DATA_DIR = Path(__file__).resolve().parent / "data"
EVENT_CSV = DATA_DIR / "events.csv"
HISTORY_S = 30 * 60  # data yang disimpan di memori
LEAVES = ("status", "event", "detection", "sensors", "prediction")  # "prediction": cadangan bila hasil ML dipisah
# nama field alternatif -> nama baku (jaga-jaga kalau firmware/classifier memakai ejaan lain)
SENSOR_ALIAS = {"humidity": "hum", "light_raw": "ldr", "motion": "pir", "obstacle": "ir"}


def normalize_prediction(p: dict) -> dict | None:
    """Terima {"cls","conf"} (baku) atau {"label","confidence"}; kelas jadi huruf besar, mis. TANPA_HELM."""
    cls = p.get("cls") or p.get("label")
    if not cls:
        return None
    conf = p.get("conf", p.get("confidence"))
    return {**p, "cls": str(cls).upper(), "conf": float(conf) if isinstance(conf, (int, float)) else None}


class Store:
    def __init__(self, log_csv: bool = True):
        self.lock = threading.Lock()
        self.started = time.time()
        self.log_csv = log_csv
        self.nodes: dict[str, dict] = {}         # node -> status terakhir (+ "_rx")
        self.heartbeat: dict | None = None       # heartbeat server terakhir (+ "_rx")
        self.detections: deque = deque()         # (t, node, person_count, compliant_count)
        self.events: deque = deque()             # event dict (+ "_rx", "node")
        self.sensors: deque = deque()            # (t, node, {nama: nilai})
        self.predictions: deque = deque()        # (t, node, {"cls","conf","model",...})
        self.latest_sensors: dict[str, dict] = {}     # node -> sensor terakhir (+ "_rx")
        self.latest_prediction: dict[str, dict] = {}  # node -> prediksi terakhir (+ "_rx")

    # ---- Masukan data (dipanggil MQTT atau simulator) ----
    def ingest(self, node: str, leaf: str, data: dict, retained: bool = False, now: float | None = None):
        now = time.time() if now is None else now
        with self.lock:
            if leaf == "heartbeat":
                self.heartbeat = {**data, "_rx": now}
            elif leaf == "status":
                # status retained lama tetap ditampilkan, ditandai sebagai data lama
                self.nodes[node] = {**data, "_rx": now if not retained else now - 3600}
            elif leaf == "detection":
                persons = data.get("persons", [])
                compliant = sum(1 for p in persons if p.get("helmet") and p.get("vest"))
                self.detections.append((now, node, len(persons), compliant))
                if isinstance(data.get("prediction"), dict):
                    self._add_prediction(node, data["prediction"], now)
            elif leaf == "prediction" and not retained:
                self._add_prediction(node, data, now)
            elif leaf == "event" and not retained:
                event = {**data, "node": data.get("node", node), "_rx": now}
                self.events.append(event)
                if self.log_csv:
                    self._log_event(event)
            elif leaf == "sensors" and not retained:
                values = {SENSOR_ALIAS.get(k, k): float(v) for k, v in data.items()
                          if k not in ("ts", "node") and isinstance(v, (int, float))}  # bool ikut jadi 0/1
                self.sensors.append((now, node, values))
                self.latest_sensors[node] = {**values, "_rx": now}
            self._trim(now)

    def _add_prediction(self, node, raw, now):
        pred = normalize_prediction(raw)
        if pred:
            pred["_rx"] = now
            self.predictions.append((now, node, pred))
            self.latest_prediction[node] = pred

    def _trim(self, now):
        for q, t_of in ((self.detections, lambda x: x[0]), (self.sensors, lambda x: x[0]),
                        (self.predictions, lambda x: x[0]), (self.events, lambda x: x["_rx"])):
            while q and now - t_of(q[0]) > HISTORY_S:
                q.popleft()

    def _log_event(self, e):
        DATA_DIR.mkdir(exist_ok=True)
        new = not EVENT_CSV.exists()
        with EVENT_CSV.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "node", "type", "level", "missing", "person_count", "duration_s"])
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(e["_rx"])), e["node"], e.get("type"),
                        e.get("level"), "+".join(e.get("missing", [])), e.get("person_count"), e.get("duration_s")])

    # ---- Snapshot untuk UI (salinan, aman dibaca tanpa lock) ----
    def snapshot(self):
        with self.lock:
            return {
                "nodes": {k: dict(v) for k, v in self.nodes.items()},
                "heartbeat": dict(self.heartbeat) if self.heartbeat else None,
                "detections": list(self.detections),
                "events": list(self.events),
                "sensors": list(self.sensors),
                "predictions": list(self.predictions),
                "latest_sensors": {k: dict(v) for k, v in self.latest_sensors.items()},
                "latest_prediction": {k: dict(v) for k, v in self.latest_prediction.items()},
                "started": self.started,
            }


class MqttSource:
    """Sambungan ke broker. Tidak memblokir: kalau internet/broker mati, dashboard tetap tampil dan paho
    mencoba menyambung ulang sendiri di latar."""

    def __init__(self, store: Store):
        self.store = store
        self.error: str | None = None
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"iris-dashboard-{uuid.uuid4().hex[:6]}")
        if iris_mqtt.PORT == 8883:
            self.client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        user = os.getenv("MQTT_USERNAME")
        if user:
            self.client.username_pw_set(user, os.getenv("MQTT_PASSWORD"))
        self.client.on_connect = self._on_connect  # langganan hilang saat putus, ulangi saat tersambung lagi
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 10)
        try:
            self.client.connect_async(iris_mqtt.HOST, iris_mqtt.PORT, keepalive=30)
            self.client.loop_start()
        except Exception as exc:  # mis. DNS gagal
            self.error = str(exc)

    @property
    def connected(self) -> bool:
        return self.client.is_connected()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        for leaf in LEAVES:
            client.subscribe(f"{iris_mqtt.PREFIX}/+/{leaf}")
        client.subscribe(iris_mqtt.HEARTBEAT_TOPIC)

    def _on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return
        if not isinstance(data, dict):
            return
        parts = msg.topic.split("/")
        self.store.ingest(parts[-2], parts[-1], data, retained=msg.retain)

    def send_reset(self, node: str) -> bool:
        if not self.connected:
            return False
        iris_mqtt.publish_json(self.client, iris_mqtt.topic(node, "override"), {"cmd": "reset", "by": "dashboard"},
                               qos=1)
        return True

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()

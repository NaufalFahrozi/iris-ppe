"""Penampung data dashboard IRIS: simpan pesan terbaru di memori, catat event ke CSV.

Store tidak peduli dari mana datanya. Ada dua sumber yang bisa mengisinya lewat `ingest()`:
  - MqttSource  : subscribe broker MQTT (data asli dari ESP32, server vision, classifier)
  - sim.Simulator : data contoh di dalam proses, tanpa internet (mode simulasi)

Topic (docs/design.md bagian 5), semua di bawah <prefix>/<node>/...:
  status, event, detection   -> dari stage 2 (ESP32 + server vision)
  detection.prediction       -> stage 3: hasil classifier sklearn {"cls","conf","model","violation_s"(,"probs")}
                                cls: PATUH | TANPA_HELM | TANPA_ROMPI | TANPA_APD | KOSONG
  detection.frame_brightness -> stage 3: brightness frame kamera 0..1 (kondisi cahaya dari kamera itu sendiri)
  explain                    -> stage 4: alasan keputusan classifier untuk satu orang (maks. 2 Hz, boleh tidak ada)
  <prefix>/server/heartbeat  -> server vision hidup
"""

import atexit
import csv
import json
import math
import os
import sys
import threading
import time
import uuid
from collections import deque
from itertools import islice
from pathlib import Path

import paho.mqtt.client as mqtt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vision"))
import iris_mqtt  # noqa: E402  (konfigurasi broker & prefix dari .env)
from rules import DARK  # noqa: E402

DATA_DIR = Path(os.getenv("IRIS_DATA_DIR") or Path(__file__).resolve().parent / "data")  # diganti saat uji
EVENT_CSV = DATA_DIR / "events.csv"
HISTORY_S = 30 * 60  # data yang disimpan di memori
STATUS_STALE_S = 15  # status node lebih tua dari ini dianggap putus (ESP32 mengirim tiap 5 s)
RECENT_EVENTS = 60   # event terbaru yang ikut di latest(), untuk daftar "Kejadian terakhir"
LEAVES = ("status", "event", "detection", "explain")  # prediksi classifier ikut di dalam detection


def number(x) -> float | None:
    """Angka JSON yang sah, atau None. bool dan NaN ditolak."""
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def normalize_class(cls) -> str:
    """Nama kelas huruf besar; KURANG_* disamakan dengan TANPA_* seperti di firmware."""
    return str(cls or "").strip().upper().replace("KURANG_", "TANPA_")


def normalize_prediction(p: dict) -> dict | None:
    """Objek prediction {"cls","conf",...} dari detection; kelas jadi huruf besar, mis. TANPA_HELM."""
    cls = p.get("cls")
    if not cls:
        return None
    probs = p.get("probs") if isinstance(p.get("probs"), dict) else {}
    return {**p, "cls": normalize_class(cls), "conf": number(p.get("conf")), "violation_s": number(p.get("violation_s")),
            "probs": {k: number(v) for k, v in probs.items() if number(v) is not None}}


def normalize_explain(e: dict) -> dict | None:
    """Payload explain yang sudah diperiksa, atau None kalau bentuknya tidak bisa dipakai."""
    cls, top = e.get("cls"), e.get("top")
    if not cls or not isinstance(top, list):
        return None
    rows = [{"feature": str(r.get("feature", "")), "label": str(r.get("label") or r.get("feature") or "?"),
             "value": number(r.get("value")), "contrib": number(r.get("contrib"))}
            for r in top[:5] if isinstance(r, dict)]
    rows = [r for r in rows if r["contrib"] is not None]
    p = e.get("p") if isinstance(e.get("p"), dict) else {}
    return {"cls": normalize_class(cls), "track": e.get("track"), "top": rows,
            "p": {normalize_class(k): number(v) for k, v in p.items() if number(v) is not None}} if rows else None


def normalize_missing(missing) -> list[str]:
    """Selalu urut, supaya ["vest", "helmet"] dan ["helmet", "vest"] terhitung sebagai jenis yang sama di Rekap."""
    return sorted({m for m in missing if isinstance(m, str)}) if isinstance(missing, list) else []


def strict_json(payload) -> object:
    """json.loads tanpa NaN, Infinity, dan 1e999: ketiganya diterima Python tapi bukan JSON yang bisa dikirim ke browser."""
    def finite(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError(f"angka tidak sah: {text}")
        return value
    return json.loads(payload, parse_constant=finite, parse_float=finite)


def _text(value) -> str | None:
    return value if isinstance(value, str) else None


def _count(value) -> int:
    return int(min(max(number(value) or 0, 0), 999))


def normalize_status(data: dict) -> dict:
    """Broker publik bisa ditulisi siapa pun. Isi yang jenisnya salah dibuang, bukan membuat halaman error."""
    moved = _text(data.get("moved_to"))
    return {**data, "state": "MOVED" if moved else str(data.get("state") or "OFFLINE"), "moved_to": moved, "cls": str(data.get("cls") or ""),
            "missing": normalize_missing(data.get("missing")),
            "person_count": _count(data.get("person_count")),
            "violation_s": number(data.get("violation_s")) or 0.0, "conf": number(data.get("conf")),
            **{k: _text(data.get(k)) for k in ("gate", "driver", "source", "held", "board")}}


def normalize_event(data: dict) -> dict:
    return {**data, "type": str(data.get("type") or ""), "missing": normalize_missing(data.get("missing")),
            "level": number(data.get("level")), "person_count": _count(data.get("person_count")),
            "duration_s": number(data.get("duration_s"))}


class Store:
    def __init__(self, log_csv: bool = True, started: float | None = None):
        self.lock = threading.Lock()
        self.started = time.time() if started is None else started
        self.log_csv = log_csv
        self.log_error: str | None = None        # events.csv sedang tidak bisa ditulis, mis. dibuka di Excel
        self._unsaved: deque = deque(maxlen=5000)  # baris event yang menunggu ditulis
        if log_csv:
            atexit.register(self.flush)
        self.nodes: dict[str, dict] = {}         # node -> status terakhir (+ "_rx")
        self.heartbeat: dict | None = None       # heartbeat server terakhir (+ "_rx")
        self.latest_fps: dict[str, tuple] = {}   # node -> (waktu terima, FPS); tiap titik punya proses vision sendiri
        self.detections: deque = deque()         # (t, node, person_count, compliant_count)
        self.events: deque = deque()             # event dict (+ "_rx", "node")
        self.brightness: deque = deque()         # (t, node, brightness frame kamera 0..1)
        self.predictions: deque = deque()        # (t, node, {"cls","conf","model",...})
        self.states: deque = deque()             # [mulai, node, state, terakhir terlihat]
        self.latest_brightness: dict[str, tuple] = {}  # node -> (waktu terima, brightness)
        self.latest_prediction: dict[str, dict] = {}   # node -> prediksi terakhir (+ "_rx")
        self.latest_persons: dict[str, tuple] = {}     # node -> (waktu terima, daftar orang)
        self.latest_explain: dict[str, dict] = {}      # node -> alasan terakhir (+ "_rx")
        self.version = 0                         # naik di tiap pesan masuk; stream ke browser menunggunya

    # ---- Input data (dipanggil MQTT atau simulator) ----
    def ingest(self, node: str, leaf: str, data: dict, retained: bool = False, now: float | None = None):
        now = time.time() if now is None else now
        with self.lock:
            if leaf == "heartbeat":
                self.heartbeat = {**data, "_rx": now}
                if isinstance(data.get("node"), str):
                    self.latest_fps[data["node"]] = (now, number(data.get("fps")))
            elif leaf == "status":
                data = normalize_status(data)
                # status retained lama tetap ditampilkan, ditandai sebagai data lama
                self.nodes[node] = {**data, "_rx": now if not retained else now - 3600}
                if not retained:
                    self._log_link(node, data["state"], now)
                    self._add_state(node, data["state"], now)
            elif leaf == "detection":
                raw = data.get("persons")
                persons = [p for p in raw if isinstance(p, dict)] if isinstance(raw, list) else []
                compliant = sum(1 for p in persons if p.get("helmet") and p.get("vest"))
                self.detections.append((now, node, len(persons), compliant))
                self.latest_persons[node] = (now, persons)
                if isinstance(data.get("prediction"), dict):
                    self._add_prediction(node, data["prediction"], now)
                light = number(data.get("frame_brightness"))
                if light is not None:
                    self.brightness.append((now, node, light))
                    self.latest_brightness[node] = (now, light)
            elif leaf == "explain" and not retained:
                explain = normalize_explain(data)
                if explain:
                    self.latest_explain[node] = {**explain, "_rx": now}
            elif leaf == "event" and not retained:
                self._add_event({**normalize_event(data), "node": node, "_rx": now})
            self._write_events()
            self._trim(now)
            self.version += 1

    def _add_event(self, event):
        light = self.latest_brightness.get(event["node"])
        if event["type"] == "granted" and light and event["_rx"] - light[0] <= STATUS_STALE_S and light[1] < DARK:
            event.update(dark=True, level=1)  # izin dari gambar gelap ditandai di layar, dan sebagai peringatan di CSV
        self.events.append(event)
        if self.log_csv:
            self._log_event(event)

    def _log_link(self, node, state, now):
        """ESP32 yang mati tidak bisa melaporkan kematiannya, jadi dashboard yang mencatat dari Last Will broker."""
        last = next((s[2] for s in reversed(self.states) if s[1] == node), None)
        if last and (state == "OFFLINE") != (last == "OFFLINE"):
            self._add_event({"node": node, "type": "offline" if state == "OFFLINE" else "online", "missing": [], "_rx": now})

    def _add_state(self, node, state, now):
        last = next((s for s in reversed(self.states) if s[1] == node), None)
        if last and last[2] == state and now - last[3] <= STATUS_STALE_S:
            last[3] = now
            return
        if last and now - last[3] <= STATUS_STALE_S:
            last[3] = now  # state lama berlaku sampai saat berganti
        self.states.append([now, node, state, now])

    def _add_prediction(self, node, raw, now):
        pred = normalize_prediction(raw)
        if pred:
            pred["_rx"] = now
            self.predictions.append((now, node, pred))
            self.latest_prediction[node] = pred

    def _trim(self, now):
        for q, t_of in ((self.detections, lambda x: x[0]), (self.brightness, lambda x: x[0]),
                        (self.predictions, lambda x: x[0]), (self.events, lambda x: x["_rx"])):
            while q and now - t_of(q[0]) > HISTORY_S:
                q.popleft()
        # Diperiksa semuanya: state yang bertahan lama tetap di depan dan menahan state lama titik lain di belakangnya
        if any(now - s[3] > HISTORY_S for s in self.states):
            self.states = deque(s for s in self.states if now - s[3] <= HISTORY_S)

    def _log_event(self, e):
        self._unsaved.append([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(e["_rx"])), e["node"], e["type"],
                              e.get("level"), "+".join(e["missing"]), e.get("person_count"), e.get("duration_s")])

    def flush(self):
        with self.lock:
            self._write_events()

    def _write_events(self):
        """Tulis baris yang menunggu; dicoba di tiap pesan, tiap halaman digambar, dan saat dashboard ditutup. Error
        file tidak boleh keluar dari sini: di thread paho error itu menghentikan semua data masuk."""
        if not self._unsaved:
            return
        try:
            DATA_DIR.mkdir(exist_ok=True)
            new = not EVENT_CSV.exists() or EVENT_CSV.stat().st_size == 0
            with EVENT_CSV.open("a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["time", "node", "type", "level", "missing", "person_count", "duration_s"])
                w.writerows(self._unsaved)
            self._unsaved.clear()
            self.log_error = None
        except OSError as exc:
            if not self.log_error:
                print(f"[DASHBOARD] event belum bisa ditulis, dicoba lagi: {exc}", flush=True)
            self.log_error = str(exc)

    # ---- Snapshot untuk UI (salinan, aman dibaca tanpa lock) ----
    def latest(self):
        """Keadaan terakhir saja, tanpa menyalin riwayat 30 menit. Untuk tampilan langsung yang sering digambar."""
        with self.lock:
            self._write_events()
            return {
                "nodes": {k: dict(v) for k, v in self.nodes.items()},
                "heartbeat": dict(self.heartbeat) if self.heartbeat else None,
                "latest_fps": dict(self.latest_fps),
                "latest_brightness": dict(self.latest_brightness),
                "latest_prediction": {k: dict(v) for k, v in self.latest_prediction.items()},
                "latest_persons": dict(self.latest_persons),
                "latest_explain": {k: dict(v) for k, v in self.latest_explain.items()},
                "states": [tuple(s) for s in self.states],
                "recent": [dict(e) for e in islice(reversed(self.events), RECENT_EVENTS)],
                "started": self.started,
            }

    def snapshot(self):
        latest = self.latest()
        with self.lock:
            return {**latest, "detections": list(self.detections), "events": list(self.events),
                    "brightness": list(self.brightness), "predictions": list(self.predictions)}


class MqttSource:
    """Sambungan ke broker. Tidak memblokir: kalau internet/broker mati, dashboard tetap tampil dan paho
    mencoba menyambung ulang sendiri di background."""

    def __init__(self, store: Store):
        self.store = store
        self.error: str | None = None
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"iris-dashboard-{uuid.uuid4().hex[:6]}")
        iris_mqtt.secure(self.client)
        self.client.on_connect = self._on_connect  # subscription hilang saat putus, ulangi saat tersambung lagi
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
            data = strict_json(msg.payload)
        except (ValueError, RecursionError):  # termasuk JSON malformed, bukan UTF-8, dan nesting terlalu dalam
            return
        if not isinstance(data, dict):
            return
        parts = msg.topic.split("/")
        try:
            self.store.ingest(parts[-2], parts[-1], data, retained=msg.retain)
        except (TypeError, ValueError, AttributeError) as exc:  # broker publik: payload aneh jangan memutus koneksi
            print(f"[DASHBOARD] payload diabaikan di {msg.topic}: {exc}", flush=True)

    def send_reset(self, node: str) -> bool:
        if not self.connected:
            return False
        iris_mqtt.publish_json(self.client, iris_mqtt.topic(node, "override"), {"cmd": "reset", "by": "dashboard"},
                               qos=1)
        return True

    def send_mode(self, board: str, mode: str) -> bool:
        """Retained, supaya alat yang sedang mati ikut pindah begitu menyala. Topic-nya milik alat, bukan titiknya."""
        if not self.connected:
            return False
        iris_mqtt.publish_json(self.client, iris_mqtt.topic(board, "mode"), {"mode": mode}, qos=1, retain=True)
        return True

    def close(self):
        self.client.loop_stop()
        self.client.disconnect()
        self.store.flush()

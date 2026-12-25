"""Koneksi MQTT bersama untuk komponen Python IRIS (vision, simulator, dashboard).

Konfigurasi dari .env: MQTT_HOST, MQTT_PORT, MQTT_TOPIC_PREFIX, MQTT_USERNAME, MQTT_PASSWORD, MQTT_CA_FILE.
IRIS_BROKER=local memakai broker di laptop ini (broker/local_broker.py); tanpa itu broker publik.
Topic dan payload: docs/design.md bagian 5.
"""

import json
import os
import re
import socket
import ssl
import tempfile
import time
import uuid
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if os.getenv("IRIS_BROKER", "").lower() == "local":
    if not load_dotenv(ROOT / "broker" / "local" / "client.env", override=True):
        raise SystemExit("IRIS_BROKER=local, tapi broker lokal belum disiapkan: python broker/local_broker.py setup")
load_dotenv(ROOT / ".env")

HOST = os.getenv("MQTT_HOST", "broker.hivemq.com")
PORT = int(os.getenv("MQTT_PORT", "8883"))
PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "sic8-montblanc/iris")


def topic(node: str, leaf: str) -> str:
    """Contoh: topic("gate1", "detection") -> sic8-montblanc/iris/gate1/detection"""
    return f"{PREFIX}/{node}/{leaf}"


HEARTBEAT_TOPIC = topic("server", "heartbeat")


def secure(client: mqtt.Client) -> None:
    """TLS dan login sesuai konfigurasi, untuk broker publik maupun lokal."""
    if PORT == 8883:
        client.tls_set(ca_certs=os.getenv("MQTT_CA_FILE") or None, cert_reqs=ssl.CERT_REQUIRED)
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD"))


def connect(name: str, subscriptions: dict | None = None) -> mqtt.Client:
    """Buat client paho, sambung TLS ke broker, jalankan loop di thread latar.

    subscriptions: {topic: fungsi(dict payload)}; di-subscribe ulang otomatis setiap kali (re)connect.
    """
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"iris-{name}-{uuid.uuid4().hex[:6]}")
    for t, fn in (subscriptions or {}).items():
        client.message_callback_add(t, lambda _c, _u, msg, fn=fn: _dispatch(fn, msg))

    def on_connect(c, _userdata, _flags, reason_code, _props=None):
        if not reason_code.is_failure:
            for t in subscriptions or {}:
                c.subscribe(t)
    client.on_connect = on_connect
    client.reconnect_delay_set(1, 10)  # bawaan paho sampai 120 s; selama itu gerbang tetap terkunci
    secure(client)
    _warn_other_broker()
    client.connect(HOST, PORT, keepalive=30)
    client.loop_start()
    deadline = time.time() + 15
    while not client.is_connected() and time.time() < deadline:
        time.sleep(0.05)
    if not client.is_connected():
        raise ConnectionError(f"Tidak bisa terhubung ke {HOST}:{PORT}")
    return client


_claims = {}  # nama kunci -> berkas, tetap terbuka selama proses hidup


def claim_node(node: str) -> None:
    """Satu pengirim detection per node di laptop ini. Dua proses (jendela vision lama, atau simulator) membuat ESP32
    menerima dua putusan bergantian. Kuncinya lepas sendiri saat proses mati."""
    name = re.sub(r"\W+", "-", f"iris-{PREFIX}-{node}") + ".lock"
    if name in _claims:
        return
    path = Path(tempfile.gettempdir()) / name
    try:
        f = open(path, "a+")
    except OSError as exc:
        raise SystemExit(f"[MQTT] berkas kunci {path} tidak bisa dibuka ({exc.strerror}). Hapus berkas itu lalu coba lagi.") from None
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        raise SystemExit(f"[MQTT] node {node} sudah dikirimi data oleh vision atau simulator lain di laptop ini. "
                         "Tutup jendela itu dulu.") from None
    _claims[name] = f


def _warn_other_broker() -> None:
    """ESP32 mendahulukan broker lokal. Kalau program ini memakai broker publik, keduanya tidak akan bertemu."""
    if HOST in ("localhost", "127.0.0.1") or not (ROOT / "broker" / "local" / "server.crt").exists():
        return
    try:
        socket.create_connection(("127.0.0.1", 8883), 0.3).close()
    except OSError:
        return
    print(f"[MQTT] PERINGATAN: broker lokal menyala, tapi program ini memakai {HOST}. ESP32 bisa tersambung ke broker "
          "yang berbeda dan terkunci terus. Set IRIS_BROKER=local, atau matikan broker lokal.", flush=True)


def _dispatch(fn, msg) -> None:
    try:
        fn(json.loads(msg.payload))
    except (ValueError, TypeError) as exc:
        print(f"[MQTT] payload tidak valid di {msg.topic}: {exc}", flush=True)


def publish_json(client: mqtt.Client, topic_name: str, payload: dict, qos: int = 0, retain: bool = False) -> None:
    payload.setdefault("ts", round(time.time(), 3))
    client.publish(topic_name, json.dumps(payload), qos=qos, retain=retain)


def detection_payload(persons: list[dict]) -> dict:
    """persons: [{"id":1,"helmet":True,"vest":False,"violation_s":0.0}, ...] -> payload detection lengkap."""
    violators = [p["id"] for p in persons if not (p["helmet"] and p["vest"])]
    return {"person_count": len(persons), "persons": persons, "violators": violators}

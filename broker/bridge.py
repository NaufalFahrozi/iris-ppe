"""Jembatan antara broker lokal dan broker publik. Dijalankan local_broker.py run.

Bukan jembatan bawaan Mosquitto, karena yang itu mencari alamat broker publik di thread yang sama dengan pengiriman
pesan: saat internet mati, semua pesan lokal ikut tertahan selama pencarian. Di sini tiap sisi punya thread sendiri.

- Lokal ke publik: semua topic IRIS.
- Publik ke lokal: hanya `status` dan `event`, tanpa pesan retained yang bisa sudah basi. Node yang sedang aktif di
  broker lokal tidak bisa ditimpa dari publik, misalnya oleh Last Will `OFFLINE` dari sambungan lamanya.
"""

import os
import time
import uuid

import paho.mqtt.client as mqtt
from paho.mqtt.subscribeoptions import SubscribeOptions

INBOUND = ("status", "event")
LOCAL_NODE_S = 15  # node dianggap aktif di broker lokal selama ini sejak pesan terakhirnya


class Bridge:
    def __init__(self, prefix: str, local: dict, cloud: dict):
        """local, cloud: {"host", "port", "tls", "ca", "username", "password"}; selain host dan port boleh kosong."""
        self.prefix = prefix
        self.last_local: dict[str, float] = {}  # node -> kapan terakhir mengirim status/event lewat broker lokal
        self.local = self._client("local", local, self._on_local, [f"{prefix}/#"], retained=True)
        self.cloud = self._client("cloud", cloud, self._on_cloud, [f"{prefix}/+/{leaf}" for leaf in INBOUND], retained=False)

    def _client(self, name, cfg, on_message, topics, retained):
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"iris-bridge-{name}-{uuid.uuid4().hex[:6]}",
                        protocol=mqtt.MQTTv5)
        # noLocal: pesan yang baru diteruskan ke sisi ini tidak dikirim balik, jadi tidak berputar
        options = SubscribeOptions(qos=0, noLocal=True, retainAsPublished=True,
                                   retainHandling=SubscribeOptions.RETAIN_SEND_ON_SUBSCRIBE if retained
                                   else SubscribeOptions.RETAIN_DO_NOT_SEND)

        def on_connect(client, _userdata, _flags, reason, _props=None):
            print(f"[JEMBATAN] {name}: {'tersambung' if not reason.is_failure else reason}", flush=True)
            if not reason.is_failure:
                client.subscribe([(t, options) for t in topics])

        c.on_connect, c.on_message = on_connect, on_message
        c.on_disconnect = lambda *_: print(f"[JEMBATAN] {name}: putus, dicoba lagi", flush=True)
        if cfg.get("tls"):
            c.tls_set(ca_certs=cfg.get("ca"))
        if cfg.get("username"):
            c.username_pw_set(cfg["username"], cfg.get("password"))
        c.reconnect_delay_set(1, 10)
        c.connect_async(cfg["host"], cfg["port"], keepalive=30)
        return c

    def _node_leaf(self, topic):
        return topic.split("/")[-2:]

    def _on_local(self, _client, _userdata, msg):
        node, leaf = self._node_leaf(msg.topic)
        if leaf in INBOUND:
            self.last_local[node] = time.monotonic()
        if self.cloud.is_connected():
            self.cloud.publish(msg.topic, msg.payload, qos=0, retain=msg.retain)

    def _on_cloud(self, _client, _userdata, msg):
        node, leaf = self._node_leaf(msg.topic)
        active = time.monotonic() - self.last_local.get(node, float("-inf")) < LOCAL_NODE_S
        if leaf in INBOUND and not active and self.local.is_connected():
            self.local.publish(msg.topic, msg.payload, qos=0, retain=False)

    def start(self):
        self.local.loop_start()
        self.cloud.loop_start()

    def stop(self):
        for c in (self.local, self.cloud):
            c.disconnect()
            c.loop_stop()


def from_env(prefix: str) -> Bridge:
    """Broker lokal dari broker/local/client.env (sudah dimuat ke environment), broker publik tetap HiveMQ."""
    return Bridge(prefix,
                  {"host": os.environ["MQTT_HOST"], "port": int(os.environ["MQTT_PORT"]), "tls": True,
                   "ca": os.environ["MQTT_CA_FILE"], "username": os.environ["MQTT_USERNAME"],
                   "password": os.environ["MQTT_PASSWORD"]},
                  {"host": "broker.hivemq.com", "port": 8883, "tls": True})

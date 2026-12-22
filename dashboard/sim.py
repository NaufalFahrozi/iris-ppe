"""Mode simulasi dashboard: data contoh dibuat di dalam proses, tanpa broker, kamera, maupun ESP32.

Isinya meniru payload asli (docs/design.md bagian 5) untuk dua node:
  gate1 : orang datang ke gerbang -> GRANTED / DENIED / IDLE
  zoneA : pekerja di zona -> NORMAL -> WARNING (3 s) -> ALARM (8 s) -> cleared
Ditambah heartbeat server, prediksi classifier (detection.prediction), kecerahan frame kamera
(detection.frame_brightness), dan alasan model (topic explain).
Label & ambang sama dengan firmware/src/config.h supaya tampilan simulasi = tampilan asli.

`scene` menahan satu keadaan (dipilih di sidebar), berguna untuk latihan demo; "auto" menjalankan SCRIPT.
"""

import math
import random
import threading
import time

from rules import FAILSAFE_S, OPEN_WINDOW_S, REARM_S, ZONE_ALARM_S, ZONE_WARN_S
from sim_explain import example_explain, example_probs  # vision/, path-nya ditambahkan oleh store.py

OK, NO_VEST, NO_HELMET, NONE = (True, True), (True, False), (False, True), (False, False)
BACKFILL_S = 30 * 60  # riwayat contoh yang dibuat saat mulai, supaya halaman Riwayat tidak kosong

# (durasi detik, daftar orang (helm, rompi)); daftar kosong = tidak ada orang
SCRIPT = {
    "gate1": [(5, []), (7, [OK]), (4, []), (7, [NO_VEST]), (7, [OK, NO_HELMET]), (4, []), (6, [NONE])],
    "zoneA": [(6, [OK]), (13, [NO_HELMET]), (6, [OK, OK]), (11, [OK, NO_VEST])],
}
SERVER_DOWN = "server"
SCENES = {  # pilihan di sidebar -> (label, orang di area)
    "auto": ("Otomatis (bergantian)", None),
    "kosong": ("Area kosong", []),
    "patuh": ("APD lengkap", [OK]),
    "tanpa_helm": ("Tanpa helm", [NO_HELMET]),
    "tanpa_rompi": ("Tanpa rompi", [NO_VEST]),
    "tanpa_apd": ("Tanpa helm dan rompi", [NONE]),
    "campuran": ("Dua orang, satu tanpa helm", [OK, NO_HELMET]),
    SERVER_DOWN: ("Server vision mati", None),
}


def missing_of(people):
    miss = set()
    for helmet, vest in people:
        if not helmet:
            miss.add("helmet")
        if not vest:
            miss.add("vest")
    return sorted(miss)


def class_of(person):
    helmet, vest = person
    return "PATUH" if helmet and vest else "TANPA_HELM" if vest else "TANPA_ROMPI" if helmet else "TANPA_APD"


SEVERITY = {"TANPA_APD": 3, "TANPA_HELM": 2, "TANPA_ROMPI": 1, "PATUH": 0}  # sama dengan features.SEVERITY


class Simulator:
    connected = True  # dipakai UI seperti MqttSource
    error = None

    def __init__(self, store, rate_hz: float = 2.0, backfill_s: float = BACKFILL_S):
        self.store = store
        self.rate = rate_hz
        self.scene = "auto"
        self.t0 = time.time() - backfill_s
        self.violation_since: dict[str, float | None] = {n: None for n in SCRIPT}
        self.state: dict[str, str] = {n: "IDLE" if n.startswith("gate") else "NORMAL" for n in SCRIPT}
        self.state_since: dict[str, float] = {n: self.t0 for n in SCRIPT}
        self.rearm_until: dict[str, float] = {n: 0.0 for n in SCRIPT}
        self.last_data = self.t0
        self.last_seen: dict[str, tuple] = {n: ([], 0.0) for n in SCRIPT}  # data terakhir yang diterima ESP32
        self.last_heartbeat = 0.0
        self._stop = threading.Event()
        for i in range(int(backfill_s)):
            self._tick(self.t0 + i)
        self.thread = threading.Thread(target=self._run, daemon=True, name="iris-sim")
        self.thread.start()

    def stop(self):
        self._stop.set()

    def people_at(self, node, now):
        held = SCENES[self.scene][1]
        if held is not None:
            return held
        steps = SCRIPT[node]
        t = (now - self.t0) % sum(d for d, _ in steps)
        for duration, people in steps:
            if t < duration:
                return people
            t -= duration
        return []

    # ---- Satu langkah simulasi ----
    def _run(self):
        while not self._stop.is_set():
            self._tick(time.time())
            self._stop.wait(1 / self.rate)

    def _tick(self, now):
        server_up = self.scene != SERVER_DOWN
        if server_up:
            self.last_data = now
            if now - self.last_heartbeat >= 1.0:  # heartbeat 1 Hz
                self.store.ingest("server", "heartbeat", {"ts": now, "fps": round(random.uniform(26, 31), 1),
                                                          "source": "sim"}, now=now)
                self.last_heartbeat = now
        for node in SCRIPT:
            self._step(node, now, server_up)

    def _step(self, node, now, server_up):
        # server mati: ESP32 masih memegang data terakhir sampai batas fail-safe
        people = self.people_at(node, now) if server_up else self.last_seen[node][0]
        miss = missing_of(people)
        if not server_up:
            violation_s = self.last_seen[node][1]
        elif miss:
            since = self.violation_since[node] = self.violation_since[node] or now
            violation_s = round(now - since, 1)
        else:
            self.violation_since[node], violation_s = None, 0.0
        self.last_seen[node] = (people, violation_s)

        classes = [class_of(p) for p in people]
        label = max(classes, key=SEVERITY.get, default="KOSONG")  # orang dengan pelanggaran terberat
        probs = example_probs(label, now) if people else None
        conf = probs[label] if probs else 1.0
        if server_up:
            persons = [{"id": i + 1, "helmet": h, "vest": v, "violation_s": 0.0 if h and v else violation_s,
                        "cls": c, "conf": example_probs(c, now)[c]}
                       for i, ((h, v), c) in enumerate(zip(people, classes))]
            prediction = {"cls": label, "conf": conf, "model": "sim", "violation_s": violation_s}
            if probs:
                prediction["probs"] = probs
            self.store.ingest(node, "detection", {
                "ts": now, "person_count": len(persons), "persons": persons,
                "violators": [p["id"] for p in persons if not (p["helmet"] and p["vest"])],
                "prediction": prediction, "frame_brightness": self._brightness(node, now)}, now=now)
            if people:
                self.store.ingest(node, "explain", example_explain(node, classes.index(label) + 1, label, probs, now),
                                  now=now)

        prev = self.state[node]
        new = self._next_state(node, now, bool(people), label, violation_s)
        if new != prev:
            self.state[node], self.state_since[node] = new, now
            if prev == "GRANTED" and new == "IDLE":
                self.rearm_until[node] = now + REARM_S
            self._events(node, prev, new, now, miss, len(people), violation_s)
        self.store.ingest(node, "status", {
            "ts": now, "node": node, "mode": "gate" if node.startswith("gate") else "zone", "source": "sim",
            "state": new, "gate": "open" if new == "GRANTED" else "closed", "missing": miss,
            "person_count": len(people), "violation_s": violation_s, "cls": label.lower(), "conf": conf,
            "driver": "ml"}, now=now)

    def _next_state(self, node, now, anyone, label, violation_s):
        """State machine sederhana, versi Python dari evaluateGate/evaluateZone di firmware."""
        if now - self.last_data > FAILSAFE_S:
            return "FAULT"
        if node.startswith("gate"):
            if not anyone:
                return "IDLE"
            if label != "PATUH":
                return "DENIED"
            if self.state[node] == "GRANTED":
                return "GRANTED" if now - self.state_since[node] < OPEN_WINDOW_S else "IDLE"
            return "GRANTED" if now >= self.rearm_until[node] else "IDLE"
        if label == "TANPA_APD" or violation_s >= ZONE_ALARM_S:
            return "ALARM"
        return "WARNING" if violation_s >= ZONE_WARN_S else "NORMAL"

    def _events(self, node, prev, new, now, miss, count, violation_s):
        """Urutan event sama dengan enterState di firmware: fault/recovered dulu, baru event state."""
        types = ["fault"] if new == "FAULT" else ["recovered"] if prev == "FAULT" else []
        types += {"GRANTED": ["granted"], "DENIED": ["denied"], "WARNING": ["warning"], "ALARM": ["alarm"]}.get(new, [])
        if new == "NORMAL" and prev in ("WARNING", "ALARM"):
            types.append("cleared")
        for etype in types:
            level = {"fault": 3, "denied": 2, "alarm": 2, "warning": 1}.get(etype, 0)
            self.store.ingest(node, "event", {"ts": now, "node": node, "type": etype, "level": level, "missing": miss,
                                              "person_count": count, "duration_s": violation_s}, now=now)

    @staticmethod
    def _brightness(node, now):
        """Kecerahan frame kamera contoh (0..1): zona sedikit lebih redup, naik-turun pelan seperti awan/lampu."""
        base = 0.55 if node.startswith("gate") else 0.40
        return round(max(0.0, min(1.0, base + 0.12 * math.sin(now / 45) + random.uniform(-0.01, 0.01))), 3)

    def send_reset(self, node):
        """Sama seperti firmware: reset hanya membungkam buzzer, state tidak berubah."""
        return True

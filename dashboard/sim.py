"""Mode simulasi dashboard: data contoh dibuat di dalam proses, tanpa broker, kamera, maupun ESP32.

Isinya meniru payload asli (docs/design.md bagian 5) untuk dua node:
  gate1 : orang datang ke gerbang -> GRANTED / DENIED / IDLE
  zoneA : pekerja di zona -> NORMAL -> WARNING (3 s) -> ALARM (8 s) -> cleared
Ditambah heartbeat server, sensor fisik (suhu, kelembapan, cahaya, gerak, halangan), dan prediksi classifier\n(detection.prediction).
Label & ambang sama dengan firmware/src/config.h supaya tampilan simulasi = tampilan asli.
"""

import math
import random
import threading
import time

ZONE_WARN_S, ZONE_ALARM_S = 3.0, 8.0
OK, NO_VEST, NO_HELMET, NONE = (True, True), (True, False), (False, True), (False, False)

# (durasi detik, daftar orang (helm, rompi)); daftar kosong = tidak ada orang
SCRIPT = {
    "gate1": [(5, []), (7, [OK]), (4, []), (7, [NO_VEST]), (7, [OK, NO_HELMET]), (4, []), (6, [NONE])],
    "zoneA": [(6, [OK]), (13, [NO_HELMET]), (6, [OK, OK]), (11, [OK, NO_VEST])],
}


def missing_of(people):
    miss = set()
    for helmet, vest in people:
        if not helmet:
            miss.add("helmet")
        if not vest:
            miss.add("vest")
    return sorted(miss)


def label_of(people):
    """Meniru keluaran classifier (label = kelas, bukan aturan di ESP32)."""
    if not people:
        return "KOSONG"
    miss = missing_of(people)
    if len(miss) == 2:
        return "TANPA_APD"
    if miss == ["helmet"]:
        return "TANPA_HELM"
    if miss == ["vest"]:
        return "TANPA_ROMPI"
    return "PATUH"


LABELS = ["PATUH", "TANPA_HELM", "TANPA_ROMPI", "TANPA_APD", "KOSONG"]  # sama dengan classifier


class Simulator:
    def __init__(self, store, rate_hz: float = 2.0):
        self.store = store
        self.rate = rate_hz
        self.t0 = time.time()
        self.violation_since: dict[str, float | None] = {n: None for n in SCRIPT}
        self.state: dict[str, str] = {n: "IDLE" if n.startswith("gate") else "NORMAL" for n in SCRIPT}
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="iris-sim")
        self.thread.start()

    connected = True  # dipakai UI seperti MqttSource

    def stop(self):
        self._stop.set()

    def people_at(self, node, now):
        steps = SCRIPT[node]
        t = (now - self.t0) % sum(d for d, _ in steps)
        for duration, people in steps:
            if t < duration:
                return people
            t -= duration
        return []

    # ---- Satu langkah simulasi ----
    def _run(self):
        last_slow = 0.0
        while not self._stop.is_set():
            now = time.time()
            slow = now - last_slow >= 1.0  # heartbeat + sensor 1 Hz
            if slow:
                self.store.ingest("server", "heartbeat", {"ts": now, "fps": round(random.uniform(26, 31), 1),
                                                          "source": "sim"})
                last_slow = now
            for node in SCRIPT:
                self._step(node, now, slow)
            self._stop.wait(1 / self.rate)

    def _step(self, node, now, slow):
        people = self.people_at(node, now)
        miss = missing_of(people)
        if miss:
            since = self.violation_since[node] = self.violation_since[node] or now
            violation_s = round(now - since, 1)
        else:
            self.violation_since[node], violation_s = None, 0.0

        label = label_of(people)
        probs = self._probs(label)
        persons = [{"id": i + 1, "helmet": h, "vest": v, "violation_s": violation_s if not (h and v) else 0.0,
                    "cls": label_of([(h, v)]), "conf": probs[label]}
                   for i, (h, v) in enumerate(people)]
        self.store.ingest(node, "detection", {
            "ts": now, "person_count": len(persons), "persons": persons,
            "violators": [p["id"] for p in persons if not (p["helmet"] and p["vest"])],
            "prediction": {"cls": label, "conf": probs[label], "model": "sim", "violation_s": violation_s,
                           "probs": probs}})
        if slow:
            self.store.ingest(node, "sensors", self._sensors(node, now, people))

        # state machine sederhana (versi Python dari firmware) -> status + event
        if node.startswith("gate"):
            new = "IDLE" if not people else "DENIED" if miss else "GRANTED"
        else:
            new = ("ALARM" if violation_s >= ZONE_ALARM_S else "WARNING" if violation_s >= ZONE_WARN_S
                   else "NORMAL")
        prev = self.state[node]
        status = {"ts": now, "node": node, "mode": "gate" if node.startswith("gate") else "zone", "source": "sim",
                  "state": new, "gate": "open" if new == "GRANTED" else "closed", "missing": miss,
                  "person_count": len(people), "violation_s": violation_s, "cls": label,
                  "conf": probs[label], "driver": "ml"}
        if new != prev:
            self.state[node] = new
            etype = {"GRANTED": "granted", "DENIED": "denied", "WARNING": "warning", "ALARM": "alarm"}.get(new)
            if new == "NORMAL" and prev in ("WARNING", "ALARM"):
                etype = "cleared"
            if etype:
                level = {"denied": 2, "alarm": 2, "warning": 1}.get(etype, 0)
                self.store.ingest(node, "event", {"ts": now, "node": node, "type": etype, "level": level,
                                                  "missing": miss, "person_count": len(people),
                                                  "duration_s": violation_s})
        self.store.ingest(node, "status", status)

    @staticmethod
    def _probs(label):
        top = random.uniform(0.72, 0.97)
        rest = [random.random() for _ in LABELS[:-1]]
        scale = (1 - top) / sum(rest)
        others = [lb for lb in LABELS if lb != label]
        probs = {lb: round(r * scale, 3) for lb, r in zip(others, rest)}
        probs[label] = round(top, 3)
        return probs

    @staticmethod
    def _sensors(node, now, people):
        off = 0.0 if node.startswith("gate") else 1.0  # node zona sedikit lebih panas & redup
        drift = math.sin(now / 60)
        light = round(max(0, min(100, 62 - 18 * off + 15 * math.sin(now / 45) + random.uniform(-0.6, 0.6))), 1)
        return {"ts": now, "node": node,
                "temp_c": round(30.5 + off + 1.5 * drift + random.uniform(-0.05, 0.05), 1),
                "hum": round(68 + 3 * off - 4 * drift + random.uniform(-0.15, 0.15), 1),
                "light_pct": light, "ldr": int(light / 100 * 4095),
                "pir": 1 if people else 0,
                "ir": 1 if people and node.startswith("gate") else 0}

    def send_reset(self, node):
        self.violation_since[node] = None
        return True

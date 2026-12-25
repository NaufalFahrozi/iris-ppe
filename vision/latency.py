"""Ukur latensi kamera -> aktuator tanpa menganggap jam laptop dan ESP32 sama.

    # 1. rekam (firmware env `esp32uji`, prefix terpisah; run_vision menambah nomor urut `seq` di detection)
    set MQTT_TOPIC_PREFIX=sic8-montblanc/uji
    .venv\\Scripts\\python vision/run_vision.py --source 1 --node gate1 --show --trace hasil.jsonl
    # 2. ringkas
    .venv\\Scripts\\python vision/latency.py hasil.jsonl
    # tanpa board: ESP32 tiruan dengan jam acak, untuk menguji alat ukurnya
    .venv\\Scripts\\python vision/latency.py --fake-node gate1 --seconds 60

Jalur waktu satu keputusan (L = jam laptop perf_counter, E = jam ESP32 micros):

    L frame diambil -> L keputusan jadi -> L dikirim -> E diterima -> E servo/LED diperintah -> E trace dikirim -> L trace diterima
                                          '---- naik ----'                                   '------ turun ------'

Selisih jam o = E - L tidak pernah diasumsikan. Perjalanan naik dan turun tidak mungkin negatif, jadi tiap pesan memberi
batas: o <= diterima(E) - dikirim(L) dan o >= dikirim(E) - diterima(L). Irisan batas dari semua pesan dalam ±60 detik,
dilonggarkan 100 ppm untuk selisih laju kristal, memberi rentang o yang sempit. Laporan menampilkan rentangnya.

TIDAK terukur di sini: eksposur dan kabel USB kamera, gerak fisik servo dan nyala LED, serta jeda dari orang mengubah
APD sampai YOLO melihatnya. Cek silang dengan video HP gerak lambat: hitung frame dari helm terpasang sampai LED menyala.
"""

import argparse
import json
import random
import statistics as st
import sys
import threading
import time
from pathlib import Path

WINDOW_S, DRIFT_PPM, WRAP = 60, 100, 2 ** 32
REACT = {"GRANTED", "DENIED", "IDLE", "NORMAL", "WARNING", "ALARM"}


class TraceLog:
    """Catatan JSONL di sisi laptop. Semua waktu dari time.perf_counter()."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._f, self._lock, self.seq = path.open("w", encoding="utf-8", buffering=1), threading.Lock(), 0

    def write(self, kind: str, **data) -> None:
        with self._lock:
            if not self._f.closed:
                self._f.write(json.dumps({"k": kind, "t": time.perf_counter(), **data}) + "\n")

    def next_seq(self) -> int:
        self.seq += 1
        return self.seq

    def close(self) -> None:
        with self._lock:
            self._f.close()


# ---------- Analisis ----------
def unwrap(samples):
    """micros() ESP32 kembali ke nol tiap ±71 menit; jadikan terus naik (detik)."""
    prev = total = None
    for s in samples:
        raw = s["rx"]
        # selisih terpendek dari sampel sebelumnya; trace bisa datang sedikit tidak berurutan
        total = raw if prev is None else total + (raw - prev + WRAP // 2) % WRAP - WRAP // 2
        prev = raw
        for key in ("servo", "led", "done", "tx"):
            if s.get(key) is not None:
                s[key] = (total + (s[key] - raw) % WRAP) / 1e6
        s["rx"] = total / 1e6
    return samples


def clock_offset(samples, at):
    """(batas bawah, batas atas) selisih jam E - L di sekitar waktu laptop `at`, atau None."""
    near = [s for s in samples if abs(s["sent"] - at) <= WINDOW_S]
    if not near:
        return None
    hi = min(s["rx"] - s["sent"] + DRIFT_PPM * 1e-6 * abs(s["sent"] - at) for s in near)
    lo = max(s["tx"] - s["back"] - DRIFT_PPM * 1e-6 * abs(s["back"] - at) for s in near)
    return (lo, hi) if lo <= hi else None


def analyse(rows):
    frames = [r for r in rows if r["k"] == "frame"]
    sent = {r["seq"]: r for r in frames if r.get("seq")}
    samples = unwrap([{"seq": r["seq"], "rx": r["rx"], "tx": r["tx"], "servo": r.get("servo"), "led": r.get("led"),
                       "done": r.get("done"), "sent": sent[r["seq"]]["pub"], "back": r["t"]}
                      for r in rows if r["k"] == "trace" and r.get("seq") in sent])
    out = {"vision": [f["ready"] - f["cap"] for f in frames], "samples": samples, "smooth": [], "wait": [],
           "up": [], "inside": [], "led_inside": [], "led_old": [], "total": [], "status_bound": []}
    runs = []  # awal tiap perubahan kelas final
    for i, f in enumerate(frames[1:], 1):
        if f["cls"] != frames[i - 1]["cls"]:
            runs.append(i)
    for i in runs:
        j = i
        while j > 0 and frames[j - 1].get("raw") == frames[i]["cls"]:
            j -= 1
        if frames[i].get("raw") == frames[i]["cls"]:
            out["smooth"].append(frames[i]["ready"] - frames[j]["ready"])
        first = next((f for f in frames[i:i + 60] if f.get("seq")), None)
        if first is None or first["cls"] != frames[i]["cls"]:
            continue
        out["wait"].append(first["pub"] - frames[i]["ready"])
        back = next((r for r in rows if r["k"] == "status" and r["t"] > first["pub"]
                     and (r.get("cls") or "").upper() == first["cls"] and r.get("state") in REACT), None)
        if back and back["t"] - first["pub"] < 5:
            out["status_bound"].append(back["t"] - frames[i]["cap"])
    for s in samples:
        acted = s["servo"] or s["led"]
        if not acted:
            continue
        o = clock_offset(samples, s["sent"])
        if o is None:
            continue
        up = (max(0.0, s["rx"] - s["sent"] - o[1]), s["rx"] - s["sent"] - o[0])
        out["up"].append(up)
        if s["servo"]:
            out["inside"].append(s["servo"] - s["rx"])
        if s["led"]:
            out["led_inside"].append(s["led"] - s["rx"])
            if s["done"]:
                out["led_old"].append(s["done"] - s["rx"])
        cap = sent[s["seq"]]["cap"]
        base = s["sent"] - cap + max(s["servo"] or 0, s["led"] or 0) - s["rx"]
        out["total"].append((base + up[0], base + up[1]))
    return out


def ms(values):
    v = sorted(values)
    return f"{st.median(v) * 1000:.0f} | {v[min(len(v) - 1, int(.9 * len(v)))] * 1000:.0f} | {len(v)}" if v else "– | – | 0"


def ms_range(pairs):
    if not pairs:
        return "– | – | 0"
    lo, hi = sorted(p[0] for p in pairs), sorted(p[1] for p in pairs)
    k = min(len(lo) - 1, int(.9 * len(lo)))
    return (f"{st.median(lo) * 1000:.0f}–{st.median(hi) * 1000:.0f} | {lo[k] * 1000:.0f}–{hi[k] * 1000:.0f} | {len(lo)}")


def report(rows) -> str:
    a = analyse(rows)
    lines = ["| Bagian | Median (ms) | p90 (ms) | Sampel |", "|---|---|---|---|",
             f"| Frame diambil → keputusan jadi (YOLO, tracking, classifier) | {ms(a['vision'])} |",
             f"| Kelas mentah berubah → kelas final berubah (penghalusan, disengaja) | {ms(a['smooth'])} |",
             f"| Kelas final berubah → pesan dikirim | {ms(a['wait'])} |"]
    if a["samples"]:
        lines += [f"| Laptop → broker → ESP32 | {ms_range(a['up'])} |",
                  f"| ESP32: pesan diterima → servo diperintah | {ms(a['inside'])} |",
                  f"| ESP32: pesan diterima → LED menyala | {ms(a['led_inside'])} |",
                  f"| Pembanding: LED baru diatur setelah OLED dan MQTT (urutan firmware lama) | {ms(a['led_old'])} |",
                  f"| **Frame penentu diambil → aktuator diperintah** | {ms_range(a['total'])} |"]
    lines += [f"| Batas atas tanpa trace: frame diambil → status ESP32 kembali ke laptop | {ms(a['status_bound'])} |", "",
              "Rentang a–b = batas bawah dan atas yang pasti; lebarnya berasal dari selisih jam laptop dan ESP32.",
              "Tidak termasuk: eksposur dan USB kamera, gerak fisik servo."]
    return "\n".join(lines)


# ---------- ESP32 tiruan ----------
def fake_node(node: str, seconds: float, seed=None) -> None:
    """Menjawab detection seperti firmware uji, dengan jam yang sengaja ngawur. Mencetak offset sebenarnya."""
    import iris_mqtt
    r = random.Random(seed)
    offset, drift = r.uniform(5, 4000), r.uniform(-40e-6, 40e-6)
    t0, last = time.perf_counter(), {"cls": None}

    def clock():
        t = time.perf_counter()
        return int((t + offset + (t - t0) * drift) * 1e6) % WRAP

    def on_detection(d):
        if "seq" not in d:
            return
        msg, cls = {"seq": d["seq"], "rx": clock()}, d["prediction"]["cls"]
        if cls != last["cls"]:
            last["cls"] = cls
            time.sleep(0.002)
            msg["servo"] = clock()
            msg["led"] = clock()
            time.sleep(0.045)
            msg["done"] = clock()
        msg["tx"] = clock()
        iris_mqtt.publish_json(client, iris_mqtt.topic(node, "trace"), msg)

    client = iris_mqtt.connect(f"fake-{node}", {iris_mqtt.topic(node, "detection"): on_detection})
    print(f"[FAKE] offset jam sebenarnya {offset:.3f} s, laju {drift * 1e6:+.0f} ppm", flush=True)
    time.sleep(seconds)
    client.loop_stop()
    client.disconnect()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # tanda panah di laporan gagal dicetak kalau keluaran dialihkan ke berkas
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", nargs="?", type=Path)
    ap.add_argument("--fake-node")
    ap.add_argument("--seconds", type=float, default=60)
    args = ap.parse_args()
    if args.fake_node:
        fake_node(args.fake_node, args.seconds)
    elif args.log:
        print(report([json.loads(x) for x in args.log.read_text(encoding="utf-8").splitlines() if x.strip()]))
    else:
        ap.error("sebutkan berkas hasil --trace, atau --fake-node")


if __name__ == "__main__":
    main()

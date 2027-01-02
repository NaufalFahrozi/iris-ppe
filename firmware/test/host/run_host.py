"""Uji firmware di laptop, tanpa board: source firmware dikompilasi g++ dengan mock Arduino (mock/) dan jam simulasi.

    .venv\\Scripts\\python firmware/test/host/run_host.py                    # semua uji perilaku
    .venv\\Scripts\\python firmware/test/host/run_host.py --base a82e9d9     # bandingkan trace dengan commit lama
    .venv\\Scripts\\python firmware/test/host/run_host.py --rev a82e9d9      # uji perilaku pada commit lama ("sebelum")

--base menjalankan skenario yang sama (termasuk skenario acak dengan seed tetap) pada dua versi, lalu membandingkan
semua output-nya: log Serial, payload MQTT, pin LED dan buzzer, servo, dan isi OLED beserta waktunya.

Yang TIDAK dibuktikan di sini: TLS dan WiFi asli, real-time, listrik, dan perangkat fisik. Itu tetap diuji di board.
Butuh g++ dan library ArduinoJson dari PlatformIO (jalankan `pio pkg install -d firmware` sekali).
"""

import argparse
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
ROOT = FW.parent
PREFIX = "sic8-montblanc/iris"
GATE, ZONE = "gate1", "zoneA"
PIN_ROLE, PIN_SOURCE = 32, 33
BUTTONS = {"person": 25, "helmet": 26, "vest": 27, "reset": 14}
FAKE_LOCAL_BROKER = """constexpr const char *LOCAL_BROKER_NAME = "laptop", *LOCAL_BROKER_TLS_NAME = "laptop.local",
  *LOCAL_BROKER_IP = "192.0.2.50", *LOCAL_BROKER_USERNAME = "node", *LOCAL_BROKER_PASSWORD = "x", *LOCAL_BROKER_CA = "x";
constexpr int LOCAL_BROKER_PORT = 8883;
"""
CLASSES = ["KOSONG", "PATUH", "TANPA_HELM", "TANPA_ROMPI", "TANPA_APD"]


# ---------- Build ----------
def json_include() -> Path:
    for p in sorted((FW / ".pio" / "libdeps").glob("*/ArduinoJson/src")):
        return p
    sys.exit("ArduinoJson belum terpasang: jalankan `pio pkg install -d firmware` dulu.")


def export_rev(rev: str, dest: Path) -> None:
    names = subprocess.run(["git", "ls-tree", "--name-only", rev, "firmware/src/"], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.split()
    dest.mkdir(parents=True)
    for n in names:
        data = subprocess.run(["git", "show", f"{rev}:{n}"], cwd=ROOT, check=True, capture_output=True).stdout
        (dest / Path(n).name).write_bytes(data)


DIRECT_SERVO = "-DIRIS_GATE_MOVE_MS=0"  # logic diuji dengan servo yang langsung lompat; gerak bertahap punya ujinya sendiri
TEST_INPUTS = "-DIRIS_TEST_INPUTS"  # mode TEST (tombol) dipakai banyak skenario; versi rakitan fisik diuji terpisah
OLED = "-DIRIS_OLED"  # cuma ada di simulasi; trace-nya dipakai untuk membandingkan dengan versi lama


def build(src: Path, exe: Path, flags=(TEST_INPUTS, OLED)) -> Path:
    cmd = ["g++", "-std=gnu++17", "-O1", "-DARDUINOJSON_ENABLE_ARDUINO_STRING=1", *flags, f"-I{HERE / 'mock'}",
           f"-I{json_include()}", f"-I{src}", str(HERE / "harness.cpp"), *map(str, sorted(src.glob("*.cpp"))), "-o", str(exe)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"build gagal ({src}):\n{r.stderr[:4000]}")
    return exe


def current_source(dest: Path) -> Path:
    # secrets.h sengaja tidak ikut: trace uji tidak boleh memuat SSID asli
    shutil.copytree(FW / "src", dest, ignore=shutil.ignore_patterns("secrets.h", "local_broker.h"))
    return dest


# ---------- Skenario ----------
class Scenario:
    """Urutan kejadian: jumper, tombol, jaringan, dan pesan MQTT. Heartbeat server diisi otomatis tiap detik."""

    def __init__(self, node=GATE, source="live"):
        self.node, self.items, self.hb_off = node, [], []
        self.pin(0, PIN_ROLE, 0 if node == GATE else 1)  # build simulasi; rakitan fisik membaca NVS
        self.add(0, "nvs", f"zone {int(node == ZONE)}")
        self.pin(0, PIN_SOURCE, 0 if source == "live" else 1)

    def add(self, t, op, rest=""):
        self.items.append((int(t), f"{op} {rest}".strip()))
        return self

    def pin(self, t, pin, level):
        return self.add(t, "pin", f"{pin} {level}")

    def press(self, t, button, hold=120):
        return self.pin(t, BUTTONS[button], 0).pin(t + hold, BUTTONS[button], 1)

    def raw(self, t, leaf, payload, node=None):
        data = payload if isinstance(payload, bytes) else payload.encode()
        return self.add(t, "hex", f"{PREFIX}/{node or self.node}/{leaf} {data.hex()}")

    def det(self, t, body, node=None):
        return self.raw(t, "detection", json.dumps(body, separators=(",", ":")), node)

    def cls(self, t0, t1, cls, persons=None, step=200, violation0=None, conf=0.91):
        """Kelas yang sama terus-menerus dari t0 sampai t1, seperti dikirim run_vision.py."""
        n = persons if persons is not None else (0 if cls == "KOSONG" else 1)
        for t in range(int(t0), int(t1), step):
            p = {"cls": cls, "conf": conf, "model": "logistic_regression"}
            if violation0 is not None:
                p["violation_s"] = round(violation0 + (t - t0) / 1000, 1)
            self.det(t, {"person_count": n, "persons": [], "prediction": p})
        return self

    def text(self, end):
        items = list(self.items)
        for t in range(3000, end, 1000):
            if not any(a <= t < b for a, b in self.hb_off):
                items.append((t, f"msg {PREFIX}/server/heartbeat {{}}"))
        items.sort(key=lambda x: x[0])
        return "\n".join(f"{t} {rest}" for t, rest in items) + f"\n{end} end\n"


def run(exe: Path, text: str) -> list[str]:
    r = subprocess.run([str(exe)], input=text.encode(), capture_output=True, timeout=60)
    if r.returncode:
        sys.exit(f"harness berhenti dengan kode {r.returncode}: {r.stderr[:500]}")
    return r.stdout.decode("utf-8", "replace").splitlines()


def fixed_scenarios():
    yield "gate_basic", (Scenario().cls(4000, 6000, "PATUH").cls(6000, 9000, "KOSONG").cls(9000, 12000, "TANPA_HELM")
                         .cls(12000, 14000, "TANPA_ROMPI").cls(14000, 16000, "TANPA_APD").cls(16000, 30000, "PATUH")), 45000
    yield "zone_escalation", (Scenario(ZONE).cls(4000, 14000, "TANPA_HELM", violation0=0).cls(14000, 16000, "PATUH")
                              .cls(16000, 28000, "TANPA_ROMPI").cls(28000, 30000, "TANPA_APD").cls(30000, 33000, "KOSONG")), 45000
    s = Scenario().cls(4000, 30000, "PATUH").add(12000, "broker", "0").add(20000, "broker", "1")
    yield "broker_lost", s.add(33000, "wifi", "0").add(40000, "wifi", "1").cls(48000, 52000, "PATUH"), 60000
    s = Scenario().cls(4000, 30000, "PATUH")
    s.hb_off = [(9000, 22000)]
    yield "heartbeat_lost", s, 45000
    s = Scenario(ZONE).cls(4000, 20000, "TANPA_APD").press(6000, "reset").raw(9000, "override", '{"cmd":"reset"}')
    yield "ack", s.press(25000, "reset").raw(26000, "override", '{"cmd":"lain"}').raw(26500, "override", "bukan json"), 35000
    s = Scenario(GATE, "test")
    for i, b in enumerate(["person", "helmet", "vest", "reset", "helmet", "person", "vest", "person"]):
        s.press(3000 + i * 2500, b)
    yield "test_buttons", s.cls(5000, 8000, "PATUH"), 30000
    s = Scenario().cls(4000, 40000, "TANPA_HELM").cls(18000, 40000, "TANPA_HELM", step=199)
    s.pin(10000, PIN_ROLE, 1).pin(20000, PIN_SOURCE, 1).pin(26000, PIN_ROLE, 0).pin(30000, PIN_SOURCE, 0)
    for t in range(12000, 20000, 200):
        s.det(t, {"person_count": 2, "prediction": {"cls": "TANPA_ROMPI", "conf": 0.7, "violation_s": (t - 12000) / 1000}}, ZONE)
    yield "mode_switch", s, 45000
    s = Scenario(ZONE)  # jalur fallback: server tanpa classifier
    for t in range(4000, 20000, 200):
        s.det(t, {"person_count": 2, "persons": [{"id": 1, "helmet": True, "vest": t > 9000, "violation_s": max(0, 9 - t / 1000)},
                                                 {"id": 2, "helmet": t > 15000, "vest": True, "violation_s": (t - 4000) / 1000}]})
    yield "rule_fallback", s, 30000


def random_scenario(seed: int, gate_only=False, steady=False):
    """Pesan sah, gangguan jaringan, tombol, dan pindah mode secara acak. steady: data tidak pernah putus."""
    r = random.Random(seed)
    node, source = r.choice([GATE, ZONE]), r.choice(["live", "live", "live", "test"])
    node = GATE if gate_only else node
    s, t, end = Scenario(node, source), 3000, 90000
    while t < end - 5000:
        dur = r.choice([200, 600, 1500, 3000, 6000, 12000])
        n = r.randint(1, 4)
        c = r.choice(CLASSES)
        if r.random() < 0.15:
            for u in range(t, t + dur, 200):
                s.det(u, {"person_count": n, "persons": [{"id": i, "helmet": r.random() < .6, "vest": r.random() < .6,
                                                          "violation_s": round(r.random() * 10, 1)} for i in range(n)]})
        else:
            s.cls(t, t + dur, r.choice([c, c.lower(), " " + c]), 0 if c == "KOSONG" else n, r.choice([100, 200, 350]),
                  r.choice([None, 0, 2.5, 7.0]) if c.startswith("TANPA") else r.choice([None, 0]), round(r.random(), 3))
        t += dur + r.choice([0, 0, 0, 500, 500 if steady else 9000])
    end = t if steady else end
    for _ in range(r.randint(0, 8)):
        s.press(r.randrange(3000, end), r.choice(list(BUTTONS)), r.choice([10, 60, 300]))
    for _ in range(r.randint(0, 3)):
        s.pin(r.randrange(3000, end), PIN_SOURCE if gate_only else r.choice([PIN_ROLE, PIN_SOURCE]), r.randint(0, 1))
    if not steady and r.random() < 0.5:
        a = r.randrange(5000, end - 20000)
        op = r.choice(["wifi", "broker"])
        s.add(a, op, "0").add(a + r.choice([500, 6000, 15000]), op, "1")
    if not steady and r.random() < 0.4:
        a = r.randrange(5000, end - 20000)
        s.hb_off = [(a, a + r.choice([4000, 9500, 15000]))]
    if r.random() < 0.5:
        s.raw(r.randrange(3000, end), "override", '{"cmd":"reset"}')
    return s, end


# ---------- Bandingkan dua versi ----------
STEADY_END = {"gate_basic": 30000, "zone_escalation": 33000, "test_buttons": 30000}  # sampai data terakhir


def returns_to_test(s) -> bool:
    """SOURCE meninggalkan TEST lalu kembali. Sejak audit 25 Des nilai tombolnya sengaja mulai dari nol lagi."""
    levels = "".join(op[-1] for _, op in sorted(s.items, key=lambda x: x[0]) if op.startswith(f"pin {PIN_SOURCE} "))
    return re.search("10+1", levels) is not None


def compare(base: Path, new: Path, seeds: int, gate_only: bool, no_leds: bool, steady: bool) -> int:
    cases = [(n, s, STEADY_END.get(n, e) if steady else e) for n, s, e in fixed_scenarios() if not steady or n in STEADY_END]
    cases += [(f"random_{i}", *random_scenario(i, gate_only, steady)) for i in range(seeds)]
    # Topic mode baru ada sejak 2 Jan; build simulasi membacanya tapi tidak menurutinya
    norm = lambda tr: [x for x in tr if not (no_leds and " GPIO " in x) and not (" SUB " in x and x.endswith("/mode"))]
    if gate_only:
        cases = [c for c in cases if not any(op.startswith(f"pin {PIN_ROLE} 1") for _, op in c[1].items)]
    if steady:
        cases = [c for c in cases if not returns_to_test(c[1])]
    cases = [(n, s.text(e)) for n, s, e in cases]
    lines = states = bad = 0
    with ThreadPoolExecutor(6) as pool:
        traces = pool.map(lambda c: (c[0], norm(run(base, c[1])), norm(run(new, c[1]))), cases)
        traces = list(traces)
    for name, a, b in traces:
        lines += len(a)
        states += sum(" [STATE] " in x and "->" in x for x in a)
        if a == b:
            continue
        bad += 1
        i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        if bad <= 5:
            print(f"BEDA {name} baris {i}:\n  lama: {(a[i:i + 1] or ['(habis)'])[0][:300]}\n  baru: {(b[i:i + 1] or ['(habis)'])[0][:300]}")
    print(f"{len(cases)} skenario, {lines} baris trace, {states} perpindahan state: "
          + ("semua sama persis" if not bad else f"{bad} skenario berbeda"))
    return bad


# ---------- Pembaca trace untuk uji perilaku ----------
def events(trace):
    out = []
    for x in trace:
        m = re.match(r"(\d+) PUB \S+/event - (.*)", x)
        if m:
            out.append((int(m[1]), re.search(r'"type":"(\w+)"', m[2])[1]))  # tahan payload malformed
    return out


def state_at(trace, t):
    s = "FAULT"
    for x in trace:
        m = re.match(r"(\d+) SER \[STATE\] (\w+) -> (\w+)", x)
        if m and int(m[1]) <= t:
            s = m[3]
    return s


def servo_opened(trace):
    return any(re.match(r"\d+ SERVO [1-9]", x) for x in trace)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="commit pembanding; tanpa ini hanya uji perilaku")
    ap.add_argument("--rev", help="jalankan uji perilaku pada commit ini, bukan pada file sekarang")
    ap.add_argument("--seeds", type=int, default=300, help="jumlah skenario acak untuk --base")
    ap.add_argument("--gate-only", action="store_true",
                    help="untuk --base: hanya mode gerbang (mode zona sengaja berubah sejak Stage 4)")
    ap.add_argument("--steady", action="store_true",
                    help="untuk --base: data tidak pernah putus (palang saat putus sengaja berubah sejak Stage 4)")
    ap.add_argument("--no-leds", action="store_true",
                    help="untuk --base: abaikan LED dan buzzer (sejak Stage 4 dinyalakan sebelum MQTT dan OLED)")
    ap.add_argument("--flags", default="", help="opsi g++ tambahan untuk versi sekarang")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="iris-host-") as tmp:
        tmp = Path(tmp)
        if args.rev:
            export_rev(args.rev, tmp / "new")
        else:
            current_source(tmp / "new")
        flags = args.flags.split()
        if args.base:
            export_rev(args.base, tmp / "base")
            if "IRIS_GATE_EMPTY_HOLD_MS" not in (tmp / "base" / "config.h").read_text(encoding="utf-8"):
                flags.append("-DIRIS_GATE_EMPTY_HOLD_MS=0")  # firmware Stage 3 belum punya jeda ini
            if "IRIS_OPEN_WINDOW_MS" not in (tmp / "base" / "config.h").read_text(encoding="utf-8"):
                flags.append("-DIRIS_OPEN_WINDOW_MS=5000")  # dulu palang menutup sendiri setelah 5 s
        flags.append(DIRECT_SERVO)
        jobs = [(tmp / "new", tmp / "new.exe", [TEST_INPUTS, OLED, *flags])]
        if not args.base and (tmp / "new" / "brokers.h").exists():  # varian dengan broker lokal, isinya karangan
            shutil.copytree(tmp / "new", tmp / "lokal")
            (tmp / "lokal" / "local_broker.h").write_text(FAKE_LOCAL_BROKER, encoding="ascii")
            jobs.append((tmp / "lokal", tmp / "lokal.exe", [TEST_INPUTS, OLED, *flags]))
            if (tmp / "new" / "matrix.cpp").exists():
                physical = [f for f in flags if f != DIRECT_SERVO]
                jobs.append((tmp / "new", tmp / "alat.exe", physical))  # persis firmware rakitan fisik
                if (tmp / "new" / "gate_servo.cpp").exists():
                    jobs.append((tmp / "new", tmp / "lompat.exe", flags))  # pembanding untuk uji gerak bertahap
                if "IRIS_OLED" in (tmp / "new" / "config.h").read_text(encoding="utf-8"):
                    jobs.append((tmp / "new", tmp / "oled.exe", [OLED, *physical]))  # pembanding: alat asli + OLED
        if args.base:
            jobs.append((tmp / "base", tmp / "base.exe"))
        with ThreadPoolExecutor(3) as pool:
            new, *other = pool.map(lambda j: build(*j), jobs)
        if args.base:
            sys.exit(1 if compare(other[0], new, args.seeds, args.gate_only, args.no_leds, args.steady) else 0)
        import test_behavior
        sys.exit(test_behavior.main(new, *other))


if __name__ == "__main__":
    main()

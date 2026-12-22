"""Uji perilaku firmware di laptop. Dipanggil run_host.py."""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import invalid_cases as inv  # noqa: E402
from run_host import GATE, PIN_SOURCE, ZONE, Scenario, events, random_scenario, run, servo_opened, state_at  # noqa: E402

SEND_FROM, SEND_TO = 8000, 18000


def invalid_trace(exe, node, payload):
    """Pesan sah dulu (gerbang: ROI kosong; zona: TANPA_APD supaya alarm menyala), lalu pesan uji 5x per detik."""
    s = Scenario(node).cls(4000, SEND_FROM, "KOSONG" if node == GATE else "TANPA_APD")
    for t in range(SEND_FROM, SEND_TO, 200):
        s.raw(t, "detection", payload)
    return run(exe, s.text(SEND_TO))


def check_invalid(exe, payload, expect):
    """Kembalikan daftar masalah; kosong berarti lulus."""
    problems = []
    for node in (GATE, ZONE):
        tr = invalid_trace(exe, node, payload)
        final = state_at(tr, SEND_TO)
        want = "FAULT" if expect == inv.REJECT else expect[node == ZONE]
        if final != want:
            problems.append(f"{node}: akhir {final}, harusnya {want}")
        if servo_opened(tr):
            problems.append(f"{node}: PALANG TERBUKA")
        if any(k == "cleared" for _, k in events(tr)):
            problems.append(f"{node}: alarm padam sendiri")
        for line in tr:  # pesan keluar harus tetap JSON sah dan muat di buffer
            m = re.match(r"\d+ PUB \S+ [R-] (.*)", line)
            if m:
                try:
                    json.loads(m[1], parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
                except ValueError:
                    problems.append(f"{node}: payload keluar bukan JSON sah")
                    break
            if "publish failed" in line:
                problems.append(f"{node}: status gagal terkirim")
                break
    return problems


def test_invalid(exe):
    bad = 0
    for name, payload, expect in inv.CASES:
        p = check_invalid(exe, payload, expect)
        bad += bool(p)
        print(f"  {'LULUS' if not p else 'GAGAL'}  {name:30s} {'; '.join(p)}")
    print(f"data invalid: {len(inv.CASES) - bad}/{len(inv.CASES)} lulus")
    return bad


def zone(exe, *steps, start=4000):
    """steps: (durasi_detik, kelas[, violation_s awal]). Mengembalikan (jejak, daftar event tanpa fault/recovered)."""
    s, t = Scenario(ZONE), start
    for dur, cls, *v in steps:
        s.cls(t, t + dur * 1000, cls, violation0=v[0] if v else (0 if cls.startswith("TANPA") else None))
        t += int(dur * 1000)
    tr = run(exe, s.text(t))
    return tr, [k for _, k in events(tr) if k not in ("fault", "recovered")]


def test_zone(exe):
    cases = [
        ("tanpa_apd 0,6 s tidak membunyikan alarm", [(2, "PATUH"), (0.6, "TANPA_APD"), (4, "PATUH")], []),
        ("tanpa_apd 1,6 s membunyikan alarm", [(2, "PATUH"), (1.6, "TANPA_APD"), (4, "PATUH")], ["alarm", "cleared"]),
        ("kelas tak dikenal tetap alarm", [(2, "PATUH"), (2, "ANEH"), (2, "PATUH")], ["alarm", "cleared"]),
        ("orang hilang 1 s tidak memadamkan alarm", [(3, "TANPA_APD"), (1, "KOSONG"), (3, "TANPA_APD"), (2, "PATUH")], ["alarm", "cleared"]),
        ("orang pergi memadamkan alarm setelah 2 s", [(3, "TANPA_APD"), (4, "KOSONG")], ["alarm", "cleared"]),
        ("patuh langsung memadamkan alarm", [(3, "TANPA_APD"), (0.4, "PATUH")], ["alarm", "cleared"]),
        ("memakai helm saja belum memadamkan alarm", [(3, "TANPA_APD"), (3, "TANPA_ROMPI"), (2, "PATUH")], ["alarm", "cleared"]),
        ("eskalasi 3 s lalu 8 s", [(9, "TANPA_HELM"), (2, "PATUH")], ["warning", "alarm", "cleared"]),
        ("pelanggaran 2 s diabaikan", [(2, "TANPA_HELM"), (3, "PATUH")], []),
        ("hitungan orang yang kembali mulai dari nol", [(5, "TANPA_HELM"), (1, "KOSONG"), (1, "TANPA_HELM", 0), (2, "PATUH")], ["warning", "cleared"]),
    ]
    bad = 0
    for name, steps, want in cases:
        _, got = zone(exe, *steps)
        ok = got == want
        bad += not ok
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}" + ("" if ok else f": {got}, harusnya {want}"))
    print(f"alarm zona: {len(cases) - bad}/{len(cases)} lulus")
    return bad


def leds_at(trace, t):
    pins = {}
    for x in trace:
        m = re.match(r"(\d+) GPIO (\d+)=(\d)$", x)
        if m and int(m[1]) <= t:
            pins[int(m[2])] = int(m[3])
    return {name for pin, name in ((18, "hijau"), (17, "kuning"), (16, "merah")) if pins.get(pin)}


def test_leds(exe):
    """LED mengikuti state saat itu juga, termasuk ketika loop tertahan sambung ulang ke broker."""
    s = Scenario().cls(4000, 9000, "PATUH").cls(9000, 11000, "TANPA_HELM").cls(18000, 30000, "PATUH")
    tr = run(exe, s.add(20000, "broker", "0").add(26000, "broker", "1").text(30000))
    lock = next(int(x.split()[0]) for x in tr if "GRANTED -> FAULT" in x)
    checks = [("hijau saat diizinkan", leds_at(tr, 4500) == {"hijau"}), ("merah saat ditolak", leds_at(tr, 9500) == {"merah"}),
              ("hijau padam begitu terkunci karena broker putus", "hijau" not in leds_at(tr, lock))]
    for name, ok in checks:
        print(f"  {'LULUS' if ok else 'GAGAL'}  LED {name}")
    bad = sum(not ok for _, ok in checks)
    print(f"LED: {len(checks) - bad}/{len(checks)} lulus")
    return bad


def test_brokers(exe):
    def scenario(local, *steps):
        s = Scenario().add(0, "lokal", local).cls(4000, 60000, "PATUH")
        for t, op, v in steps:
            s.add(t, op, v)
        return run(exe, s.text(60000))

    def connected(tr):  # urutan broker yang berhasil: "lokal"/"publik"
        out, local = [], False
        for x in tr:
            if " TLS ok" in x:
                local = True
            elif " CONN ok" in x:
                out.append("lokal" if local else "publik")
                local = False
        return out

    alone = scenario("1", (0, "broker", "0"))
    checks = [
        ("broker lokal didahulukan", connected(scenario("1")) == ["lokal"]),
        ("tanpa laptop, pindah ke broker publik", connected(scenario("0")) == ["publik"]),
        ("internet mati, gerbang tetap jalan lewat broker lokal", connected(alone) == ["lokal"] and servo_opened(alone)),
        ("internet putus di tengah tidak mengganggu", connected(scenario("1", (15000, "broker", "0"))) == ["lokal"]),
        ("broker lokal mati, pindah ke publik", connected(scenario("1", (15000, "lokal", "0"))) == ["lokal", "publik"]),
    ]
    tr = scenario("1", (15000, "lokal", "0"), (15000, "broker", "0"))
    checks.append(("dua-duanya mati, gerbang terkunci", state_at(tr, 60000) == "FAULT" and [x for x in tr if " SERVO " in x][-1].endswith(" 0")))
    for name, ok in checks:
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}")
    bad = sum(not ok for _, ok in checks)
    print(f"broker: {len(checks) - bad}/{len(checks)} lulus")
    return bad


def servo_moves(trace):
    return [(int(m[1]), int(m[2])) for x in trace if (m := re.match(r"(\d+) SERVO (\d+)$", x))]


def test_disconnect(exe, local_exe):
    """Palang tidak boleh terbuka dari data lama. Semua gerakan servo diperiksa, bukan hanya keadaan akhirnya."""
    def patuh(until, *steps, resume=None):
        s = Scenario().add(0, "lokal", "1").cls(4000, until, "PATUH")
        s.hb_off = [(until, resume or 99999)]
        for t, op, v in steps:
            s.add(t, op, v)
        return s.cls(resume, 40000, "PATUH") if resume else s

    cases = [  # nama, versi firmware, skenario, palang boleh terbuka lagi mulai (None = tidak boleh)
        ("hotspot mati saat palang terbuka", exe, patuh(8000, (8000, "wifi", "0")), None),
        ("server vision mati saat palang terbuka", exe, patuh(8000), None),
        ("broker putus 0,3 s, lalu tidak ada data", exe, patuh(15000, (15000, "broker", "0"), (15300, "broker", "1")), None),
        ("broker mati seterusnya", exe, patuh(15000, (15000, "broker", "0")), None),
        ("broker putus 0,3 s, data masuk lagi", exe,
         patuh(15000, (15000, "broker", "0"), (15300, "broker", "1"), resume=24000), 24000),
    ]
    if local_exe:
        cases.append(("broker lokal mati, pindah ke publik tanpa data", local_exe, patuh(15000, (15000, "lokal", "0")), None))
    bad = 0
    for name, version, s, again in cases:
        lost = s.hb_off[0][0]
        opens = [t for t, deg in servo_moves(run(version, s.text(40000))) if deg == 90 and t > lost]
        ok = opens == [] if again is None else bool(opens) and opens[0] >= again
        bad += not ok
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}" + ("" if ok else f": terbuka di {opens}"))
    print(f"palang saat putus: {len(cases) - bad}/{len(cases)} lulus")
    return bad


def test_random_gate(exe, seeds=150):
    """Skenario acak dengan jaringan yang putus-putus: tiap kali palang terbuka, datanya harus segar dan broker tersambung."""
    def check(seed):
        s, end = random_scenario(seed, gate_only=True)
        items, wrong, opened = sorted(s.items, key=lambda x: x[0]), [], 0
        for t, deg in servo_moves(run(exe, s.text(end))):
            past = [op.split() for at, op in items if at <= t]
            live = [op for op in past if op[:2] == ["pin", str(PIN_SOURCE)]][-1][2] == "0"
            if deg != 90 or not live:
                continue
            opened += 1
            down = {op[0] for op in past if op[0] in ("wifi", "broker") and op[1] == "0"} - \
                   {op[0] for op in past if op[0] in ("wifi", "broker") and op[1] == "1"}
            fresh = any(op.startswith("hex") and "/gate1/detection" in op and t - 2100 <= at <= t for at, op in items)
            if down or not fresh:
                wrong.append(t)
        return seed, wrong, opened

    with ThreadPoolExecutor(6) as pool:
        out = list(pool.map(check, range(seeds)))
    bad = [(seed, wrong) for seed, wrong, _ in out if wrong]
    print(f"palang di {seeds} skenario acak: terbuka {sum(o for *_, o in out)} kali, "
          + (f"SALAH di {len(bad)} skenario, mis. {bad[:3]}" if bad else "selalu dari data segar"))
    return len(bad)


def test_ack(exe):
    """RESET membungkam pelanggaran yang sedang berlangsung, bukan pelanggaran orang berikutnya."""
    def beeps(*after, first="TANPA_APD"):
        s, t = Scenario(ZONE).cls(4000, 10000, first, violation0=0).press(7000, "reset"), 10000
        for dur, cls, v in after:
            s.cls(t, t + dur * 1000, cls, violation0=v)
            t += int(dur * 1000)
        tr = run(exe, s.text(t))
        on = [int(m[1]) for x in tr if (m := re.match(r"(\d+) GPIO 23=1$", x)) and int(m[1]) > 7200]
        return (on or [None])[0], [k for at, k in events(tr) if at > 7200 and k in ("alarm", "warning", "cleared")]

    cases = [  # nama, langkah setelah detik 10, buzzer harus mulai lagi di rentang ini (None = tetap diam), event
        ("orang yang sama tetap dibungkam", [(20, "TANPA_APD", 6)], None, []),
        ("orang yang sama, helm sudah dipakai", [(20, "TANPA_ROMPI", 6)], None, []),
        ("orang yang sama hilang 1 s dari kamera", [(1, "KOSONG", None), (10, "TANPA_APD", 7)], None, []),
        ("pelanggar baru tanpa helm, orang lama sudah patuh", [(20, "TANPA_HELM", 0)], (18000, 18500), ["alarm"]),
        ("pelanggar baru tanpa helm setelah kosong 1,5 s", [(1.5, "KOSONG", None), (20, "TANPA_HELM", 0)], (19500, 20000), ["alarm"]),
        ("pelanggar baru tanpa APD setelah kosong 1,5 s", [(1.5, "KOSONG", None), (20, "TANPA_APD", 0)], (12500, 13000), ["alarm"]),
        ("semua patuh, lalu pelanggar baru", [(2, "PATUH", None), (5, "TANPA_APD", 0)], (13000, 13500), ["cleared", "alarm"]),
    ]
    bad = 0
    for name, steps, want, want_events in cases:
        at, got = beeps(*steps)
        ok = got == want_events and (at is None if want is None else at is not None and want[0] <= at <= want[1])
        bad += not ok
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}" + ("" if ok else f": buzzer mulai {at}, event {got}"))
    print(f"bungkam alarm: {len(cases) - bad}/{len(cases)} lulus")
    return bad


def test_zone_reconnect(exe):
    """Broker putus sesaat tidak boleh membuat zona yang sedang dilanggar tampak aman."""
    s = Scenario(ZONE).cls(4000, 9000, "TANPA_APD", violation0=0).cls(9000, 30000, "TANPA_HELM", violation0=0)
    tr = run(exe, s.add(12000, "broker", "0").add(12100, "broker", "1").text(30000))
    states = [m[2] for x in tr if (m := re.match(r"(\d+) SER \[STATE\] \w+ -> (\w+)", x)) and int(m[1]) >= 12000]
    ok = "NORMAL" not in states and state_at(tr, 30000) == "ALARM"
    print(f"  {'LULUS' if ok else 'GAGAL'}  zona dilanggar, broker putus 0,1 s" + ("" if ok else f": {states}"))
    return int(not ok)


def main(exe, local_exe=None) -> int:
    bad = test_invalid(exe) + test_zone(exe) + test_leds(exe) + test_disconnect(exe, local_exe) + test_ack(exe)
    bad += test_zone_reconnect(exe) + test_random_gate(exe)
    if local_exe:
        bad += test_brokers(local_exe)
    return 1 if bad else 0

"""Uji perilaku firmware di laptop. Dipanggil run_host.py."""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import invalid_cases as inv  # noqa: E402
from run_host import GATE, PIN_SOURCE, PREFIX, ZONE, Scenario, events, random_scenario, run, servo_opened, state_at  # noqa: E402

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
    """steps: (durasi_detik, kelas[, violation_s awal]). Mengembalikan (trace, daftar event tanpa fault/recovered)."""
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


def test_zone_partner(exe):
    """Pelanggar hilang sekejap dari deteksi selagi ada orang lain yang patuh (rakitan asli, 2 Jan, 20.40.53-20.41.06)."""
    OK, BAD = "PATUH", "TANPA_APD"

    def play(*rows):
        """rows: (durasi_ms, jumlah orang, kelas terburuk[, pending])."""
        s, t = Scenario(ZONE), 4000
        for ms, n, cls, *pending in rows:
            for u in range(t, t + ms, 200):
                people = [{"id": 1, "helmet": True, "vest": True, "cls": OK, "violation_s": 0}][:n]
                if cls != OK:
                    people[-1 if n > 1 else 0:] = [{"id": 2, "helmet": False, "vest": False, "cls": cls, "violation_s": (u - 4000) / 1000}]
                s.det(u, {"person_count": n, "persons": people, "pending": pending[0] if pending else 0,
                          "prediction": {"cls": cls, "conf": 0.9, "violation_s": 0 if cls == OK else (u - 4000) / 1000}})
            t += ms
        return [(at, k) for at, k in events(run(exe, s.text(t))) if k in ("warning", "alarm", "cleared")]

    kinds = lambda got: [k for _, k in got]
    real = play((6400, 2, BAD), (1600, 1, OK), (800, 2, BAD), (400, 1, OK), (1200, 2, BAD), (200, 1, OK), (1400, 2, BAD),
                (200, 1, OK), (4000, 2, BAD), (4000, 1, OK))
    fixed = play((4000, 2, BAD), (2000, 2, OK))
    waiting = play((4000, 2, BAD), (1200, 2, OK, 1), (1000, 2, BAD), (2000, 2, OK))
    alone = play((4000, 1, BAD), (2000, 1, OK))
    joined = play((4000, 1, BAD), (2000, 2, OK))
    return report("pelanggar hilang di samping orang patuh", [
        ("urutan asli 2 Jan: alarm menyala sekali dan selesai sekali", kinds(real) == ["alarm", "cleared"], real),
        ("selesai 2 s setelah pelanggarnya benar-benar pergi", bool(real) and 22200 <= real[-1][0] <= 22300, real[-1:]),
        ("jumlah orang tetap dan semua lengkap: selesai saat itu juga", kinds(fixed) == ["alarm", "cleared"] and fixed[-1][0] <= 8060, fixed),
        ("masih ada yang belum dinilai: alarm ditahan", kinds(waiting) == ["alarm", "cleared"], waiting),
        ("sendirian lalu lengkap: selesai saat itu juga", kinds(alone) == ["alarm", "cleared"] and alone[-1][0] <= 8060, alone),
        ("orang patuh datang: tidak menahan alarm", kinds(joined) == ["alarm", "cleared"] and joined[-1][0] <= 8060, joined),
    ])


def leds_at(trace, t):
    pins = {}
    for x in trace:
        m = re.match(r"(\d+) GPIO (\d+)=(\d)$", x)
        if m and int(m[1]) <= t:
            pins[int(m[2])] = int(m[3])
    return {name for pin, name in ((18, "hijau"), (17, "kuning"), (16, "merah")) if pins.get(pin)}


def test_leds(exe):
    """LED mengikuti state saat itu juga, termasuk ketika loop tertahan sambung ulang ke broker."""
    s = Scenario().cls(4000, 9000, "PATUH").cls(9000, 11000, "TANPA_HELM").cls(16000, 30000, "PATUH")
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
    """RESET mute alarm pelanggaran yang sedang berlangsung, bukan pelanggaran orang berikutnya."""
    def beeps(*after, first="TANPA_APD"):
        s, t = Scenario(ZONE).cls(4000, 10000, first, violation0=0).press(7000, "reset"), 10000
        for dur, cls, v in after:
            s.cls(t, t + dur * 1000, cls, violation0=v)
            t += int(dur * 1000)
        tr = run(exe, s.text(t))
        on = [int(m[1]) for x in tr if (m := re.match(r"(\d+) GPIO 23=1$", x)) and int(m[1]) > 7200]
        return (on or [None])[0], [k for at, k in events(tr) if at > 7200 and k in ("alarm", "warning", "cleared")]

    cases = [  # nama, langkah setelah detik 10, buzzer harus mulai lagi di rentang ini (None = tetap diam), event
        ("orang yang sama tetap di-mute", [(20, "TANPA_APD", 6)], None, []),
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
    print(f"mute alarm: {len(cases) - bad}/{len(cases)} lulus")
    return bad


def test_zone_reconnect(exe):
    """Broker putus sesaat tidak boleh membuat zona yang sedang dilanggar tampak aman."""
    s = Scenario(ZONE).cls(4000, 9000, "TANPA_APD", violation0=0).cls(9000, 30000, "TANPA_HELM", violation0=0)
    tr = run(exe, s.add(12000, "broker", "0").add(12100, "broker", "1").text(30000))
    states = [m[2] for x in tr if (m := re.match(r"(\d+) SER \[STATE\] \w+ -> (\w+)", x)) and int(m[1]) >= 12000]
    ok = "NORMAL" not in states and state_at(tr, 30000) == "ALARM"
    print(f"  {'LULUS' if ok else 'GAGAL'}  zona dilanggar, broker putus 0,1 s" + ("" if ok else f": {states}"))
    return int(not ok)


def test_backlog(exe):
    """Jaringan tersendat tanpa memutus TCP: pesan yang tertahan datang sekaligus. Umurnya sudah lewat walau baru diterima."""
    def stalled(after):
        s = Scenario().cls(4000, 8000, "KOSONG")
        s.hb_off = [(8000, 18000)]
        for i in range(50):  # detik 8-18 di kamera: orang patuh lewat, lalu area kosong; semuanya tiba di detik 18
            if i % 5 == 0:
                s.add(18000, "msg", f"{PREFIX}/server/heartbeat {{}}")
            s.cls(18000, 18001, "PATUH" if i < 40 else "KOSONG")
        return [t for t, deg in servo_moves(run(exe, s.cls(18100, 26000, after).text(26000))) if deg == 90]

    empty, waiting = stalled("KOSONG"), stalled("PATUH")
    checks = [("antrean pesan lama tidak membuka palang", empty == [], empty),
              ("orang yang masih menunggu tetap dibukakan", bool(waiting) and 20000 <= waiting[0] <= 21500, waiting)]
    return report("antrean pesan", checks)


def opens(exe, s, end):
    return [t for t, deg in servo_moves(run(exe, s.text(end))) if deg == 90]


def burst(s, t, n, cls="PATUH", hb=True):
    """n pesan yang tertahan di jaringan, tiba bersamaan di t."""
    for i in range(n):
        if hb and i % 5 == 0:
            s.add(t, "msg", f"{PREFIX}/server/heartbeat {{}}")
        s.cls(t, t + 1, cls)
    return s


def oled_titles(trace, a, b):
    """Judul OLED yang terlihat di rentang a..b, termasuk yang sudah terpampang di a."""
    shown = [(int(m[1]), m[2]) for x in trace if (m := re.match(r"(\d+) OLED .*?\|0,16x2:([^|]*)", x))]
    before = [title for t, title in shown if t <= a]
    return set(before[-1:]) | {title for t, title in shown if a < t <= b}


def test_hold(exe):
    """Masa tahan izin setelah data tersendat: hanya habis oleh data yang benar-benar mengalir."""
    def stalled(until):  # area kosong sampai detik 8, lalu tidak ada pesan apa pun sampai `until`
        s = Scenario().cls(4000, 8000, "KOSONG")
        s.hb_off = [(8000, until)]
        return s

    single = Scenario().cls(4000, 7801, "KOSONG").cls(12000, 12001, "PATUH")
    silent = burst(stalled(18000), 18000, 60)
    second = stalled(40000)  # jeda kedua 2,1 s di tengah masa tahan 8 s
    second.cls(40000, 40001, "PATUH").cls(42100, 52000, "PATUH")
    second.hb_off = [(8000, 40000)]
    reconnect = stalled(25000).add(20000, "broker", "0").add(23000, "broker", "1")
    burst(reconnect, 25500, 30).cls(25600, 30000, "KOSONG")
    switch = stalled(18000).pin(17800, PIN_SOURCE, 1).pin(17900, PIN_SOURCE, 0)
    burst(switch, 18000, 40).cls(18100, 24000, "KOSONG")
    healthy_switch = Scenario().cls(4000, 20000, "KOSONG").cls(20000, 24000, "PATUH")
    healthy_switch.pin(10000, PIN_SOURCE, 1).pin(16000, PIN_SOURCE, 0)

    slow = Scenario().cls(4000, 8000, "KOSONG").cls(10100, 50000, "PATUH", step=2100).cls(50000, 60000, "PATUH")
    slow_trace = run(exe, slow.text(60000))
    slow_opens = [t for t, deg in servo_moves(slow_trace) if deg == 90]
    zone_slow = Scenario(ZONE).cls(4000, 40000, "TANPA_APD", step=3000, violation0=0)

    got = {k: opens(exe, s, e) for k, s, e in (
        ("single", single, 20000), ("silent", silent, 24000), ("second", second, 52000), ("reconnect", reconnect, 30000),
        ("switch", switch, 24000), ("healthy", healthy_switch, 24000))}
    checks = [
        ("satu pesan setelah jeda, lalu sunyi, tidak membuka", got["single"] == [], got["single"]),
        ("antrean lalu sunyi tidak membuka", got["silent"] == [], got["silent"]),
        ("jeda kedua tidak memperpendek masa tahan", bool(got["second"]) and got["second"][0] >= 48000, got["second"]),
        ("sambung ulang tidak menghapus masa tahan", got["reconnect"] == [], got["reconnect"]),
        ("LIVE ke TEST ke LIVE tidak menghapus masa tahan", got["switch"] == [], got["switch"]),
        ("pindah mode saat data lancar tidak menambah masa tahan", bool(got["healthy"]) and got["healthy"][0] <= 20100, got["healthy"]),
        ("jeda berulang: tertutup dan akhirnya FAULT", all(t > 50000 for t in slow_opens) and state_at(slow_trace, 49000) == "FAULT",
         f"{slow_opens}, {state_at(slow_trace, 49000)}"),
        ("jeda berulang selesai: palang melayani lagi", any(50000 < t < 54000 for t in slow_opens), slow_opens),
        ("jeda berulang tidak mute alarm zona", state_at(run(exe, zone_slow.text(40000)), 39000) == "ALARM", ""),
    ]
    s = stalled(28000)
    trace = run(exe, s.cls(28000, 40000, "PATUH").text(40000))
    first = next((t for t, deg in servo_moves(trace) if deg == 90), 0)
    held = oled_titles(trace, 28100, first - 10)
    checks.append(("OLED tidak menulis SIAP selama izin ditahan", first > 30000 and held == {"TUNGGU"}, (first, held)))
    normal = oled_titles(run(exe, Scenario().cls(4000, 12000, "KOSONG").text(12000)), 5000, 12000)
    checks.append(("OLED tetap SIAP saat data lancar", normal == {"SIAP"}, normal))
    return report("masa tahan", checks)


def test_ack_hidden(exe):
    """RESET, lalu pelanggar baru yang selalu tertutup pelanggar lain yang lebih berat."""
    def people(t, *rows):
        return [{"id": i, "x": 0.5, "helmet": c != "TANPA_HELM", "vest": c != "TANPA_ROMPI", "cls": c, "violation_s": round(v, 1)} for i, c, v in rows]

    def beeps(rows_at, end=30000):
        s = Scenario(ZONE).press(13000, "reset")
        for t in range(4000, end, 200):
            ps = people(t, *rows_at(t / 1000))
            worst = max(ps, key=lambda p: (["PATUH", "TANPA_ROMPI", "TANPA_HELM"].index(p["cls"]), p["violation_s"]))
            s.det(t, {"person_count": len(ps), "persons": ps, "prediction": {"cls": worst["cls"], "conf": 0.9, "violation_s": worst["violation_s"]}})
        tr = run(exe, s.text(end))
        return [int(m[1]) for x in tr if (m := re.match(r"(\d+) GPIO 23=1$", x)) and int(m[1]) > 13200], tr

    old = lambda t: (1, "TANPA_HELM", t - 4)
    crowd = lambda t: (10 + int((t - 14) // 5), "TANPA_HELM", (t - 14) % 5)  # tanpa helm, berganti orang tiap 5 s
    hidden, _ = beeps(lambda t: [old(t)] if t < 14 else [(2, "TANPA_ROMPI", t - 14), crowd(t)])
    beside, _ = beeps(lambda t: [old(t)] if t < 14 else [old(t), (2, "TANPA_ROMPI", t - 14)])
    same, _ = beeps(lambda t: [old(t)] if t < 14 else [old(t), (2, "PATUH", 0)])
    _, tr = beeps(lambda t: [(1, "PATUH", 10 + t), (2, "TANPA_HELM", max(0, t - 9))], end=10500)
    calm = [k for _, k in events(tr) if k in ("warning", "alarm")]
    return report("mute dan orang lain", [
        ("pelanggar baru yang tertutup orang lain tetap berbunyi", bool(hidden) and 22000 <= hidden[0] <= 22500, hidden[:2]),
        ("pelanggar baru di samping yang di-mute tetap berbunyi", bool(beside) and 22000 <= beside[0] <= 22500, beside[:2]),
        ("orang yang sama tetap di-mute", same == [], same[:2]),
        ("durasi milik orang patuh tidak dihitung", calm == [], calm)])


def test_rollover_zero(exe):
    """Kejadian tepat saat millis() bernilai 0 tidak boleh dianggap "tidak ada kejadian" (hanya berarti di Windows)."""
    rearm = stale = 0
    for d in range(-30, 40, 10):
        got = opens(exe, Scenario().add(0, "jam", str(2 ** 32 - 9200 + d)).cls(4200, 8200, "PATUH").cls(8200, 9400, "KOSONG")
                    .cls(9400, 20000, "PATUH"), 20000)  # palang menutup di 9200
        rearm += len(got) < 2 or got[1] - got[0] < 6900
        s = Scenario().add(0, "jam", str(2 ** 32 - 18000 + d)).cls(4000, 8000, "KOSONG")
        s.hb_off = [(8000, 18000)]
        stale += bool(opens(exe, burst(s, 18000, 40).cls(18100, 24000, "KOSONG"), 24000))
    return report("millis() tepat nol", [("jeda tutup 2 s tetap berlaku", rearm == 0, f"{rearm} dari 7 melompati"),
                                         ("masa tahan tetap berlaku", stale == 0, f"{stale} dari 7 terbuka")])


def test_test_mode(exe, local_exe):
    """Mode TEST: nilai tombol tidak boleh terbawa, dan tombol tetap terbaca walau broker tidak ada."""
    s = Scenario(GATE, "test")
    for i, b in enumerate(("person", "helmet", "vest")):
        s.press(3000 + i * 500, b)
    s.pin(8000, PIN_SOURCE, 0).cls(8200, 30000, "KOSONG").pin(20000, PIN_SOURCE, 1)  # jumper SOURCE copot di detik 20
    opens = [t for t, deg in servo_moves(run(exe, s.text(30000))) if deg == 90]
    checks = [("jumper SOURCE copot tidak membuka palang", bool(opens) and opens[-1] < 8000, opens)]
    if local_exe:
        s = Scenario(GATE, "test").add(0, "lokal", "0").add(0, "broker", "0")
        for i in range(30):
            s.press(10000 + i * 1000, "reset", 300)
        seen = sum("[INPUT] reset" in x for x in run(local_exe, s.text(41000)))
        checks.append(("tombol terbaca selama broker dicari", seen >= 10, f"{seen} dari 30 tekanan"))
    return report("mode TEST", checks)


def test_rollover(exe):
    """millis() kembali ke nol setelah 49,7 hari. Di Linux unsigned long 64 bit, jadi hanya benar-benar diuji di Windows."""
    s = Scenario().add(0, "jam", str(2 ** 32 - 20000)).cls(4000, 30000, "PATUH").cls(30000, 46000, "KOSONG").cls(46000, 60000, "PATUH")
    opens = [t for t, deg in servo_moves(run(exe, s.text(60000))) if deg == 90]
    return report("millis() berputar", [("gerbang tetap melayani setelah hari ke-49", bool(opens) and opens[-1] > 45000, opens)])


def test_masked_violation(exe):
    """Pelanggar lama tidak boleh lolos dari alarm karena ada pelanggar baru yang lebih berat."""
    s = Scenario(ZONE)
    for t in range(4000, 24000, 200):
        a = round((t - 4000) / 1000, 1)  # A tanpa rompi terus; mulai detik ke-6 selalu ada orang lain tanpa helm, ganti tiap 5 s
        people = [{"id": 1, "helmet": True, "vest": False, "violation_s": a, "cls": "TANPA_ROMPI"}]
        if a >= 6:
            people.append({"id": 2 + int((a - 6) // 5), "helmet": False, "vest": True, "violation_s": round((a - 6) % 5, 1), "cls": "TANPA_HELM"})
        worst = people[-1]
        s.det(t, {"person_count": len(people), "persons": people,
                  "prediction": {"cls": worst["cls"], "conf": 0.9, "violation_s": worst["violation_s"]}})
    at = [t for t, k in events(run(exe, s.text(24000))) if k == "alarm"]
    return report("pelanggar tertutup", [("alarm di detik ke-8 pelanggar pertama", bool(at) and 12000 <= at[0] <= 12500, at)])


def report(title, checks):
    for name, ok, got in checks:
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}" + ("" if ok else f": {got}"))
    bad = sum(not ok for _, ok, _ in checks)
    print(f"{title}: {len(checks) - bad}/{len(checks)} lulus")
    return bad


def test_people_unsure(exe):
    """Orang hilang sekejap saat palang terbuka, dan orang yang baru masuk (`pending`) yang belum sempat dinilai."""
    def servo(rows, end=20000):
        s = Scenario().cls(3000, 6000, "KOSONG")
        for a, b, cls, n, pending in rows:
            for t in range(a, b, 200):
                s.det(t, {"person_count": n, "persons": [], "pending": pending, "prediction": {"cls": cls, "conf": 0.9}})
        tr = run(exe, s.text(end))
        return [(int(m[1]), int(m[2])) for x in tr if (m := re.match(r"(\d+) SERVO (\d+)", x)) and int(m[1]) > 3000], tr

    blink, _ = servo([(6000, 7000, "PATUH", 1, 0), (7000, 7800, "KOSONG", 0, 0), (7800, 12000, "PATUH", 1, 0)], 12000)
    gone, _ = servo([(6000, 7000, "PATUH", 1, 0), (7000, 12000, "KOSONG", 0, 0)], 12000)
    swapped, _ = servo([(6000, 7000, "PATUH", 1, 0), (7000, 8000, "KOSONG", 0, 1), (8000, 9000, "TANPA_HELM", 1, 0)], 9000)
    deny, _ = servo([(6000, 7000, "PATUH", 1, 0), (7000, 7400, "KOSONG", 0, 0), (7400, 9000, "TANPA_HELM", 1, 0)], 9000)
    second, tr = servo([(6000, 7000, "PATUH", 1, 1), (7000, 9000, "TANPA_HELM", 2, 0)], 9000)
    late, _ = servo([(6000, 7000, "PATUH", 1, 1), (7000, 9000, "PATUH", 2, 0)], 9000)
    stay, _ = servo([(6000, 36000, "PATUH", 1, 0), (36000, 40000, "KOSONG", 0, 0)], 40000)
    unknown, _ = servo([(6000, 7000, "PATUH", 1, 0), (7000, 14000, "PATUH", 2, 1)], 14000)
    near = lambda got, want: len(got) == len(want) and all(d == e and 0 <= t - w <= 60 for (t, d), (w, e) in zip(got, want))
    return report("orang belum pasti", [
        ("hilang 0,8 s: palang tetap terbuka", near(blink, [(6000, 90)]), blink),
        ("orangnya diam 30 s: terbuka terus, menutup 1 s setelah pergi", near(stay, [(6000, 90), (37000, 0)]), stay),
        ("orang kedua tidak kunjung dinilai: menutup setelah 3 s", near(unknown[:2], [(6000, 90), (10000, 0)]), unknown),
        ("pergi: palang menutup setelah 1 s", near(gone, [(6000, 90), (8000, 0)]), gone),
        ("pergi dan digantikan orang baru: langsung menutup", near(swapped, [(6000, 90), (7000, 0)]), swapped),
        ("pelanggar menutup seketika di tengah masa tunggu", near(deny, [(6000, 90), (7400, 0)]), deny),
        ("orang kedua tanpa helm baru masuk: tidak pernah terbuka", second == [], second),
        ("OLED menulis TUNGGU selama menunggu", oled_titles(tr, 6100, 6990) == {"TUNGGU"}, oled_titles(tr, 6100, 6990)),
        ("orang kedua ternyata patuh: baru terbuka", near(late, [(7000, 90)]), late),
    ])


def test_review_v2(exe):
    """Empat cacat yang ditemukan tinjauan 25 Des di versi sebelumnya."""
    s = Scenario().cls(4000, 8000, "KOSONG").cls(10000, 10100, "KOSONG").cls(42000, 46000, "TANPA_APD")
    s.hb_off = [(10000, 42000)]
    tr = run(exe, s.text(46000))
    denied = [t for t, k in events(tr) if k == "denied"]
    pair = run(exe, Scenario().cls(4000, 7900, "KOSONG").cls(12000, 12100, "PATUH").cls(14000, 14100, "PATUH").text(20000))
    s = Scenario(ZONE).cls(4000, 10000, "KOSONG").pin(10000, 32, 0)
    s.raw(11200, "detection", '{"person_count":1,"persons":[],"prediction":{"cls":"PATUH","conf":0.9}}', GATE)
    role = run(exe, s.text(16000))
    s = Scenario(ZONE).press(13000, "reset").raw(22050, "override", '{"cmd":"reset"}')
    for t in range(4000, 24000, 200):
        a = t / 1000
        ps = [{"id": 1, "helmet": False, "vest": True, "cls": "TANPA_HELM", "violation_s": a - 4}]
        if a >= 14:
            ps.append({"id": 2, "helmet": True, "vest": False, "cls": "TANPA_ROMPI", "violation_s": round(a - 14, 1)})
        s.det(t, {"person_count": len(ps), "persons": ps, "prediction": {"cls": "TANPA_HELM", "conf": 0.9, "violation_s": a - 4}})
    twice = [t for t, k in events(run(exe, s.text(24000))) if k == "alarm" and t > 20000]
    return report("tinjauan ulang", [
        ("pelanggar langsung ditolak begitu data pulih", bool(denied) and denied[-1] < 42100, denied),
        ("dua pesan lama berjarak 2 s tidak membuka palang", not servo_opened(pair), None),
        ("satu pesan setelah pindah ke gerbang tidak membuka palang", not servo_opened(role), None),
        ("RESET kedua tetap mute", len(twice) == 1, twice),
    ])


def test_review_v3(exe):
    """Empat cacat yang ditemukan tinjauan gabungan 25 Des."""
    def gate(*rows, end):
        s = Scenario().cls(3000, 5000, "KOSONG")
        for a, b, cls, pending in rows:
            for t in range(a, b, 200):
                s.det(t, {"person_count": int(cls != "KOSONG"), "persons": [], "pending": pending, "prediction": {"cls": cls, "conf": 0.9}})
        return run(exe, s.text(end))

    def closes(tr):
        return [t for t, deg in servo_moves(tr) if deg == 0 and t > 5000]

    def buzzer(s, end):
        return [int(m[1]) for x in run(exe, s.text(end)) if (m := re.match(r"(\d+) GPIO 23=1$", x)) and int(m[1]) > 10200]

    # Orang baru di tempat orang lama mewarisi riwayat patuhnya, jadi sempat terbaca PATUH dengan pending 1
    swap = closes(gate((5000, 7000, "PATUH", 0), (7000, 7200, "KOSONG", 0), (7200, 7600, "PATUH", 1), (7600, 9000, "TANPA_HELM", 0), end=9000))
    passing = closes(gate((5000, 7000, "PATUH", 0), (7000, 7800, "KOSONG", 0), (7800, 8000, "PATUH", 1), (8000, 12000, "KOSONG", 0), end=12000))
    beside = closes(gate((5000, 6000, "PATUH", 0), (6000, 7000, "PATUH", 1), (7000, 12000, "PATUH", 0), end=12000))

    s = Scenario(ZONE).press(10000, "reset")  # A tanpa APD di-mute; B tanpa APD masuk di detik 11 dan selalu tertutup A
    for t in range(4000, 20000, 200):
        ps = [{"id": 1, "helmet": False, "vest": False, "cls": "TANPA_APD", "violation_s": t / 1000 - 4}]
        if t >= 11000:
            ps.append({"id": 2, "helmet": False, "vest": False, "cls": "TANPA_APD", "violation_s": t / 1000 - 11})
        s.det(t, {"person_count": len(ps), "persons": ps, "prediction": {"cls": "TANPA_APD", "conf": 0.9, "violation_s": t / 1000 - 4}})
    hidden = buzzer(s, 20000)

    s = Scenario(ZONE).press(10000, "reset").cls(4000, 11000, "TANPA_APD", violation0=0)
    flicker = buzzer(s.cls(11000, 11200, "TANPA_APD", violation0=0).cls(11200, 17000, "TANPA_HELM", violation0=0.2), 17000)

    tr = gate((5000, 6000, "KOSONG", 1), (6000, 8000, "KOSONG", 0), end=8000)
    held = [(int(m[1]), json.loads(m[2]).get("held")) for x in tr if (m := re.match(r"(\d+) PUB \S+/status [R-] (.*)", x))]
    told = [t for t, h in held if h == "people"]
    cleared = [t for t, h in held if h is None and t >= 6000]
    return report("tinjauan gabungan", [
        ("orang lain di tempat orang yang pergi: langsung menutup", bool(swap) and swap[0] <= 7260, swap),
        ("orang lain yang cuma melintas tidak memperpanjang", bool(passing) and passing[0] <= 7860, passing),
        ("orang kedua masuk di samping yang patuh: tetap terbuka", beside == [], beside),
        ("tanpa APD kedua yang tertutup yang di-mute: bunyi setelah 1 s", bool(hidden) and 12000 <= hidden[0] <= 12300, hidden[:2]),
        ("kedip tanpa APD 0,2 s setelah RESET tidak berbunyi", flicker == [], flicker[:2]),
        ("dashboard langsung tahu izin ditahan dan dilepas", bool(told and cleared) and told[0] <= 5060 and cleared[0] <= 6060, held),
    ])


def test_dark(exe):
    """Server bilang gambarnya terlalu gelap (`dark`): izin baru ditahan, pelanggar tetap ditolak, zona tidak bilang aman."""
    def go(rows, end, role=GATE):
        s = Scenario(role)
        for a, b, cls, dark in rows:
            for t in range(a, b, 200):
                s.det(t, {"person_count": int(cls != "KOSONG"), "persons": [], "prediction": {"cls": cls, "conf": 0.9}, **dark}, role)
        return run(exe, s.text(end))

    def near(got, want):
        return len(got) == len(want) and all(d == e and 0 <= t - w <= 60 for (t, d), (w, e) in zip(got, want))

    gelap, terang = {"dark": True}, {}
    moves = lambda tr: [(t, d) for t, d in servo_moves(tr) if t > 3000]
    tr = go([(3000, 5000, "KOSONG", terang), (5000, 9000, "PATUH", gelap), (9000, 13000, "PATUH", terang)], 13000)
    status = [(int(m[1]), json.loads(m[2])) for x in tr if (m := re.match(r"(\d+) PUB \S+/status [R-] (.*)", x))]
    held = [t for t, d in status if d.get("held") == "dark"]
    freed = [t for t, d in status if d["state"] == "GRANTED"]
    open_then_dark = moves(go([(3000, 5000, "KOSONG", terang), (5000, 6000, "PATUH", terang), (6000, 15000, "PATUH", gelap)], 15000))
    deny = go([(3000, 5000, "KOSONG", terang), (5000, 7000, "TANPA_HELM", gelap)], 7000)
    odd = [moves(go([(3000, 5000, "KOSONG", terang), (5000, 7000, "PATUH", {"dark": v})], 7000)) for v in (False, None, "ya", 1, [])]
    zone = go([(3000, 6000, "KOSONG", terang), (6000, 9000, "KOSONG", gelap), (9000, 19000, "TANPA_HELM", gelap)], 19000, ZONE)
    green = [(int(m[1]), int(m[2])) for x in zone if (m := re.match(r"(\d+) GPIO 18=(\d)$", x))]
    return report("gambar gelap", [
        ("patuh saat gelap: tidak terbuka, begitu terang terbuka", near(moves(tr), [(9000, 90)]), moves(tr)),
        ("status langsung menyebut sebabnya", bool(held and freed) and held[0] <= 5060 and freed[0] <= 9060, (held[:1], freed[:1])),
        ("OLED menulis TUNGGU", oled_titles(tr, 5200, 8900) == {"TUNGGU"}, oled_titles(tr, 5200, 8900)),
        ("lampu mati selagi terbuka: menutup setelah 3 s, tidak terbuka lagi", near(open_then_dark, [(5000, 90), (9000, 0)]), open_then_dark),
        ("tanpa helm saat gelap tetap ditolak", state_at(deny, 7000) == "DENIED", state_at(deny, 7000)),
        ("field `dark` yang bukan true dianggap tidak gelap", all(near(m, [(5000, 90)]) for m in odd), odd),
        ("zona gelap: hijau padam, OLED menulis GELAP", bool(green) and green[-1][1] == 0 and oled_titles(zone, 6200, 8900) == {"GELAP"},
         (green[-2:], oled_titles(zone, 6200, 8900))),
        ("zona gelap: alarm tetap jalan", any(k == "alarm" for _, k in events(zone)), events(zone)[-2:]),
    ])


def test_beep_codes(exe):
    """Tiap pelanggaran punya kode bunyi sendiri."""
    def sound(s, a, b):
        edges = [(int(m[1]), int(m[2])) for x in run(exe, s.text(b)) if (m := re.match(r"(\d+) GPIO 23=(\d)$", x)) and int(m[1]) >= a]
        return [(t, edges[i + 1][0] - t) for i, (t, v) in enumerate(edges[:-1]) if v == 1]

    def cycle(beeps, start, length):
        return [round(d, -1) for t, d in beeps if start <= t < start + length]

    gate = lambda cls: Scenario().cls(4000, 6000, "KOSONG").cls(6000, 12000, cls)
    helm, vest, none = (sound(gate(c), 6000, 12000) for c in ("TANPA_HELM", "TANPA_ROMPI", "TANPA_APD"))
    enter = sound(gate("PATUH"), 6000, 12000)
    swap = sound(Scenario().cls(4000, 6000, "KOSONG").cls(6000, 7000, "TANPA_HELM").cls(7000, 12000, "TANPA_ROMPI"), 7000, 12000)
    alarm = sound(Scenario(ZONE).cls(4000, 20000, "TANPA_HELM", violation0=0), 4000, 16000)
    quiet = sound(gate("TANPA_ROMPI").press(8000, "reset"), 8200, 12000)
    near = lambda got, want: len(got) == len(want) and all(abs(g - w) <= 20 for g, w in zip(got, want))
    return report("kode bunyi", [
        ("tanpa helm: 2 bip pendek", near(cycle(helm, 6000, 1500), [120] * 2), helm[:4]),
        ("tanpa rompi: 3 bip pendek", near(cycle(vest, 6000, 1700), [120] * 3), vest[:5]),
        ("tanpa helm dan rompi: bip panjang", near(cycle(none, 6000, 1900), [700] * 2), none[:3]),
        ("masuk: satu bip, tidak berulang", near([d for _, d in enter], [120]), enter),
        ("berganti pelanggaran: kode baru mulai dari awal", near(cycle(swap, 7000, 1700), [120] * 3), swap[:4]),
        ("alarm zona: cepat tanpa jeda", len(alarm) > 10 and near([d for _, d in alarm[:10]], [100] * 10), alarm[:3]),
        ("RESET mendiamkan", quiet == [], quiet),
    ])


# ---------- Firmware rakitan fisik: layar pekerja, tanpa mode TEST ----------
def matrix_word(columns) -> dict:
    """Kata -> gambar 32x8, dihitung terpisah dari firmware dari tabel huruf yang sama."""
    font = {m[1]: [int(c, 16) for c in m[3].split(", ")[:int(m[2])]] for m in
            re.finditer(r"\{'(\w)', (\d), \{([^}]+)\}\}", columns)}

    def draw(word):
        cols = [c for letter in word for c in font[letter] + [0]][:-1]
        cols = [0] * ((32 - len(cols)) // 2) + cols
        cols += [0] * (32 - len(cols))
        return "/".join("".join("#" if c >> row & 1 else "." for c in cols) for row in range(8))
    words = ["", "SIAP", "MASUK", "PAKAI", "HELM", "ROMPI", "tunggu", "TUTUP", "PUTUS", "AMAN", "LAMPU"]
    return {draw(w): w for w in words}


HELM = ["#...#.#####.#.....#...#", "#...#.#.....#.....##.##", "#...#.#.....#.....#.#.#", "#####.####..#.....#.#.#"]


def test_board_build(exe):
    names = matrix_word((Path(__file__).resolve().parents[2] / "src" / "matrix.cpp").read_text(encoding="utf-8"))

    def shown(scenario, end):
        tr = run(exe, scenario.text(end))
        return [(int(m[1]), names.get(m[2], m[2])) for x in tr if (m := re.match(r"(\d+) MATRIX (.*)", x))], tr

    s = (Scenario().cls(4000, 8000, "KOSONG").cls(8000, 9000, "PATUH").cls(9000, 15000, "TANPA_HELM")
         .cls(15000, 21000, "TANPA_APD").cls(21000, 23000, "KOSONG"))
    gate, tr = shown(s, 40000)
    words = [w for _, w in gate]
    denied = next(t for t, w in gate if w == "PAKAI")
    zone, _ = shown(Scenario(ZONE).cls(4000, 6000, "PATUH").cls(6000, 16000, "TANPA_ROMPI", violation0=0), 30000)
    dim = Scenario().cls(4000, 6000, "KOSONG")
    for t in range(6000, 9000, 200):
        dim.det(t, {"person_count": 1, "persons": [], "dark": True, "prediction": {"cls": "PATUH", "conf": 0.9}})
    dim, _ = shown(dim, 8900)
    # Rakitan fisik: D33 lepas dan pin bekas tombol ditekan-tekan tidak boleh mengubah apa pun
    loose = Scenario(GATE, "test").cls(4000, 8000, "KOSONG")
    for i, b in enumerate(("person", "helmet", "vest")):
        loose.press(4500 + 500 * i, b)
    _, quiet = shown(loose, 8000)
    art = next(x for x in names if names[x] == "HELM").split("/")
    return report("firmware rakitan fisik", [
        ("urutan kata di gerbang", words[:8] == ["", "TUTUP", "SIAP", "MASUK", "PAKAI", "HELM", "PAKAI", "HELM"], words[:9]),
        ("helm dan rompi bergantian", ["PAKAI", "HELM", "ROMPI", "PAKAI"] == [w for t, w in gate if t >= denied][-6:-2] or ["PAKAI", "HELM", "ROMPI"] == words[-6:-3], words),
        ("tiap kata tampil 0,8 s", 790 <= gate[words.index("HELM")][0] - denied <= 850, gate[words.index("HELM")][0] - denied),
        ("data putus: TUTUP", words[-1] == "TUTUP", words[-3:]),
        ("kata zona", [w for _, w in zone][1:6] == ["PUTUS", "AMAN", "PAKAI", "ROMPI", "PAKAI"] and zone[-1][1] == "PUTUS", zone),
        ("gelap: layar menulis LAMPU", [w for _, w in dim][-2:] == ["SIAP", "LAMPU"], dim),
        ("semua gambar dikenali", set(words) | {w for _, w in zone} <= set(names.values()), None),
        ("huruf HELM tegak dan tidak terbalik", all(a in b for a, b in zip([HELM[0], HELM[3]], [art[0], art[3]])), art),
        ("tanpa mode TEST: D33 lepas tetap LIVE", state_at(quiet, 8000) == "IDLE" and not servo_opened(quiet)
         and not any("source=TEST" in x for x in quiet), state_at(quiet, 8000)),
    ])


# ---------- Pindah gerbang/zona dari dashboard ----------
def test_mode_command(board, sim):
    MODE = f"{PREFIX}/board1/mode"

    def order(s, t, payload):
        return s.add(t, "hex", f"{MODE} {payload.encode().hex()}")

    def statuses(tr):
        return [(int(m[1]), m[2], json.loads(m[3])) for x in tr if (m := re.match(r"(\d+) PUB \S+/(\w+)/status R (.*)", x))]

    # Palang terbuka, lalu dipindah ke zona
    s = order(Scenario().cls(4000, 6000, "KOSONG").cls(6000, 10000, "PATUH"), 8000, '{"mode":"zone"}')
    for t in range(10000, 22000, 200):
        s.det(t, {"person_count": 1, "persons": [], "prediction": {"cls": "TANPA_HELM", "conf": 0.9, "violation_s": (t - 10000) / 1000}}, ZONE)
    there = run(board, s.text(22000))
    moved = [(t, n, d) for t, n, d in statuses(there) if "moved_to" in d]
    shut = [(t, d) for t, d in servo_moves(there) if t > 8000]
    boots = lambda tr: next(x for x in tr if "[BOOT]" in x)
    named = [n for t, n, d in statuses(there) if t > 8100]

    # Kembali ke gerbang: data patuh pertama tidak langsung membuka palang
    s = order(Scenario(ZONE).cls(4000, 8000, "PATUH"), 8000, '{"mode":"gate"}')
    for t in range(9000, 20000, 200):
        s.det(t, {"person_count": 1, "persons": [], "prediction": {"cls": "PATUH", "conf": 0.9}}, GATE)
    back = run(board, s.text(20000))
    joined = next(int(x.split()[0]) for x in back if " CONN ok" in x and int(x.split()[0]) > 8000)
    opened = [t for t, d in servo_moves(back) if d > 0]

    same = order(order(Scenario().cls(4000, 12000, "PATUH"), 7000, '{"mode":"gate"}'), 9000, '{"mode":"gate"}')
    same = run(board, same.text(12000))
    odd = Scenario().cls(4000, 14000, "PATUH")
    for i, payload in enumerate(('{"mode":"lain"}', '{"mode":1}', "{}", "bukan json", '["zone"]', '{"mode":null}')):
        order(odd, 6000 + 1000 * i, payload)
    odd = run(board, odd.text(14000))
    switch = run(sim, order(Scenario().cls(4000, 9000, "KOSONG"), 6000, '{"mode":"zone"}').text(9000))
    return report("pindah mode dari dashboard", [
        ("menyala di mode yang tersimpan", "node=gate1" in boots(there) and "node=zoneA" in boots(back), (boots(there), boots(back))),
        ("palang langsung menutup", bool(shut) and shut[0][0] <= 8060 and shut[0][1] < 90 and any(d == 0 and t <= 8560 for t, d in shut), shut[:2]),
        ("node lama pamit, bukan tampak rusak", len(moved) == 1 and moved[0][1] == GATE and moved[0][2] == {"node": GATE, "state": "OFFLINE", "moved_to": ZONE}, moved),
        ("sesudahnya hanya mengirim sebagai zona", bool(named) and set(named) == {ZONE}, set(named)),
        ("aturan zona berlaku: peringatan lalu alarm", [k for _, k in events(there)][-2:] == ["warning", "alarm"], events(there)),
        ("pilihan disimpan sekali", [x.split(" ", 1)[1] for x in there if " NVS " in x] == ["NVS zone=1"], None),
        ("kembali ke gerbang: data pertama tidak langsung membuka palang", bool(opened) and opened[0] - joined >= 1500, (joined, opened[:1])),
        ("perintah yang sama tidak memutus apa pun", not any(" DISC" in x or " NVS " in x for x in same), None),
        ("perintah aneh diabaikan", not any(" DISC" in x or " NVS " in x for x in odd) and state_at(odd, 14000) == "GRANTED", state_at(odd, 14000)),
        ("simulasi tetap mengikuti switch ROLE", not any(" DISC" in x for x in switch), None),
        ("status menyebut nama alatnya", all(d.get("board") == "board1" for _, _, d in statuses(same)), None),
    ])


# ---------- Palang bergerak bertahap ----------
def test_smooth_servo(smooth, direct):
    def moves(s, end, after=3000):
        tr = run(smooth, s.text(end))
        return [(t, d) for t, d in servo_moves(tr) if t > after], tr

    def state_time(tr, state):
        return next(int(m[1]) for x in tr if (m := re.match(rf"(\d+) SER \[STATE\] \w+ -> {state} ", x)))

    opening, tr = moves(Scenario().cls(4000, 6000, "KOSONG").cls(6000, 8000, "PATUH"), 8000)
    granted, degs = state_time(tr, "GRANTED"), [d for _, d in opening]
    turned, tr2 = moves(Scenario().cls(4000, 6000, "KOSONG").cls(6000, 6200, "PATUH").cls(6200, 9000, "TANPA_HELM"), 9000)
    denied = state_time(tr2, "DENIED")
    peak = max(d for _, d in turned)
    down = [(t, d) for t, d in turned if t > denied]
    # Broker putus saat palang terbuka: loop() tertahan handshake TLS, palang tetap harus sampai tertutup
    lost, tr3 = moves(Scenario().cls(4000, 6000, "KOSONG").cls(6000, 12000, "PATUH").add(8000, "broker", "0"), 12000)
    fault = next(int(m[1]) for x in tr3 if (m := re.match(r"(\d+) SER \[STATE\] GRANTED -> FAULT ", x)))
    blocked = next(int(x.split()[0]) for x in tr3 if " CONN gagal" in x)
    shut = next(t for t, d in lost if t > fault and d == 0)
    same = worst = 0
    for seed in range(60):
        text = (lambda s: s[0].text(s[1]))(random_scenario(seed))
        a, b = run(smooth, text), run(direct, text)
        same += [x for x in a if " SERVO " not in x] == [x for x in b if " SERVO " not in x]
        # Setelah 600 ms tanpa perintah baru, palang bertahap harus berada tepat di posisi yang diperintahkan
        orders, steps = servo_moves(b), servo_moves(a)
        for (t, goal), (t2, _) in zip(orders, orders[1:]):
            if t2 - t > 600:
                worst += [d for at, d in steps if at <= t + 540][-1] != goal
    return report("palang bergerak bertahap", [
        ("boot langsung ke posisi tutup", servo_moves(tr)[0][1] == 0 and len(servo_moves(tr)) == 1 + len(opening), servo_moves(tr)[:2]),
        ("membuka sekitar 0,5 detik", 480 <= opening[-1][0] - granted <= 540 and degs[-1] == 90, opening[-1][0] - granted),
        ("tiap langkah kecil dan searah", all(0 <= b - a <= 4 for a, b in zip([0] + degs, degs)), degs),
        ("tutup di tengah gerakan: langsung berbalik", 0 < peak < 90 and down[0][1] < peak and down[0][0] - denied <= 40
         and all(a[1] >= b[1] for a, b in zip(down, down[1:])) and down[-1][1] == 0, (peak, denied, down[:2])),
        ("tetap menutup selagi TLS menahan loop()", shut - fault <= 540 and shut < blocked, (fault, shut, blocked)),
        ("log, MQTT, LED, layar sama dengan servo yang lompat", same == 60, same),
        ("selalu berakhir di posisi yang diperintahkan", worst == 0, worst),
    ])


def test_without_oled(board, with_oled):
    """Alat asli tidak memasang OLED: selain isi OLED, semua output-nya harus sama persis."""
    same = titles = drawn = 0
    for seed in range(60):
        text = (lambda s: s[0].text(s[1]))(random_scenario(seed))
        a, b = run(board, text), run(with_oled, text)
        drawn += sum(" OLED " in x for x in a)
        titles += sum(" OLED " in x for x in b)
        same += a == [x for x in b if " OLED " not in x]
    return report("alat asli tanpa OLED", [
        ("tidak ada perintah ke OLED", drawn == 0 and titles > 0, (drawn, titles)),
        ("log, MQTT, LED, buzzer, palang, layar sama dengan versi ber-OLED", same == 60, same),
    ])


def main(exe, local_exe=None, board_exe=None, direct_exe=None, oled_exe=None) -> int:
    bad = test_invalid(exe) + test_zone(exe) + test_zone_partner(exe) + test_leds(exe) + test_disconnect(exe, local_exe) + test_ack(exe)
    bad += test_zone_reconnect(exe) + test_random_gate(exe)
    bad += test_backlog(exe) + test_test_mode(exe, local_exe) + test_rollover(exe) + test_masked_violation(exe)
    bad += test_hold(exe) + test_ack_hidden(exe) + test_rollover_zero(exe)
    bad += test_people_unsure(exe) + test_review_v2(exe) + test_review_v3(exe) + test_dark(exe) + test_beep_codes(exe)
    if local_exe:
        bad += test_brokers(local_exe)
    if board_exe:
        bad += test_board_build(board_exe) + test_mode_command(board_exe, exe)
    if direct_exe:
        bad += test_smooth_servo(board_exe, direct_exe)
    if oled_exe:
        bad += test_without_oled(board_exe, oled_exe)
    return 1 if bad else 0

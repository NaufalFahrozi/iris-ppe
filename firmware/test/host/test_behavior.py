"""Uji perilaku firmware di laptop. Dipanggil run_host.py."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import invalid_cases as inv  # noqa: E402
from run_host import GATE, ZONE, Scenario, events, run, servo_opened, state_at  # noqa: E402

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


def main(exe) -> int:
    return 1 if test_invalid(exe) else 0

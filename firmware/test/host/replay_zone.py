"""Putar ulang rekaman uji zona 10 Desember lewat firmware lama dan baru, lalu bandingkan alarmnya.

    .venv\\Scripts\\python firmware/test/host/replay_zone.py --rev a82e9d9     # "sebelum" (Stage 3) vs berkas sekarang

Masukan: pesan detection dan heartbeat asli beserta waktu terimanya. Ini putar ulang di laptop, BUKAN uji board:
jeda jaringan ke ESP32 tidak ikut, dan orang di rekaman bereaksi terhadap alarm versi lama.
Kolom "board saat direkam" adalah event yang benar-benar dikirim ESP32 waktu itu, untuk mengecek ketepatan putar ulang.
Yang dihitung hanya rentang saat board online (status periodiknya, tiap 5 detik, sampai ke laptop).
"""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from run_host import ROOT, ZONE, Scenario, build, current_source, events, export_rev, run

LOG = ROOT / "stage3-hardware" / "uji-zona" / "hasil" / "mqtt-20261210-1802.jsonl"
OFFSET = 5000  # ms; memberi waktu node tersambung dulu


def scenario(msgs):
    s, t0 = Scenario(ZONE), msgs[0]["recv"]
    end = OFFSET + int((msgs[-1]["recv"] - t0) * 1000)
    s.hb_off = [(0, end + 1)]  # heartbeat diambil dari rekaman, bukan dibuat otomatis
    for m in msgs:
        t = OFFSET + (m["recv"] - t0) * 1000
        if m["leaf"] == "zoneA/detection":
            s.det(t, m["data"])
        elif m["leaf"] == "heartbeat":
            s.raw(t, "heartbeat", "{}", node="server")
    return s.text(end)


def online_window(msgs):
    """Rentang terpanjang (ms sejak awal rekaman) tanpa jeda status > 7 detik dan tanpa FAULT."""
    t0, best, start, prev = msgs[0]["recv"], (0, 0), None, None
    for m in msgs:
        if m["leaf"] != "zoneA/status":
            continue
        t, ok = (m["recv"] - t0) * 1000, m["data"]["state"] not in ("FAULT", "OFFLINE")
        if start is not None and (not ok or t - prev > 7000):
            start = None
        if ok:
            start, prev = (t if start is None else start), t
            best = max(best, (start, t), key=lambda w: w[1] - w[0])
    return best


def summary(evs):
    """evs: [(ms, type)]. Satu episode = dari warning/alarm pertama sampai cleared (atau fault)."""
    episodes, start, kinds = [], None, set()
    for t, k in evs:
        if k in ("warning", "alarm"):
            start = t if start is None else start
            kinds.add(k)
        elif start is not None and k in ("cleared", "fault"):
            episodes.append((start, t, "alarm" in kinds))
            start, kinds = None, set()
    gaps = [b[0] - a[1] for a, b in zip(episodes, episodes[1:])]
    return {
        "peringatan (event warning)": sum(k == "warning" for _, k in evs),
        "alarm (event alarm)": sum(k == "alarm" for _, k in evs),
        "episode peringatan/alarm": len(episodes),
        "episode yang padam dalam 2 detik": sum(b - a <= 2000 for a, b, _ in episodes),
        "menyala lagi dalam 3 detik setelah padam": sum(g <= 3000 for g in gaps),
        "total detik peringatan/alarm": round(sum(b - a for a, b, _ in episodes) / 1000),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rev", default="a82e9d9", help="commit pembanding")
    ap.add_argument("--log", type=Path, default=LOG)
    args = ap.parse_args()
    msgs = [json.loads(x) for x in args.log.read_text(encoding="utf-8").splitlines() if x.strip()]
    text = scenario(msgs)
    a, b = online_window(msgs)
    print(f"rentang online: detik {a / 1000:.0f} sampai {b / 1000:.0f}\n")
    keep = lambda evs, shift: [(t - shift, k) for t, k in evs if a <= t - shift <= b]
    real = [((m["recv"] - msgs[0]["recv"]) * 1000, m["data"]["type"]) for m in msgs if m["leaf"] == "zoneA/event"]
    with tempfile.TemporaryDirectory(prefix="iris-replay-") as tmp:
        tmp = Path(tmp)
        export_rev(args.rev, tmp / "old")
        current_source(tmp / "new")
        with ThreadPoolExecutor(2) as pool:
            old, new = pool.map(lambda n: events(run(build(tmp / n, tmp / f"{n}.exe"), text)), ("old", "new"))
    cols = [("board saat direkam", summary(keep(real, 0))), (f"putar ulang {args.rev}", summary(keep(old, OFFSET))), ("putar ulang sekarang", summary(keep(new, OFFSET)))]
    print("| | " + " | ".join(n for n, _ in cols) + " |\n|---" + "|---" * len(cols) + "|")
    for k in cols[0][1]:
        print(f"| {k} | " + " | ".join(str(c[k]) for _, c in cols) + " |")


if __name__ == "__main__":
    main()

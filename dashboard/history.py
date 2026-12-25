"""Rekap untuk pengawas K3 dari log event: pelanggaran per jam dan lama pelanggaran zona.

Sumbernya dashboard/data/events.csv (mode Live) atau event di memori (mode Simulasi), dengan kolom yang sama:
time, node, type, level, missing, person_count, duration_s.
"""

from functools import lru_cache
from pathlib import Path

import pandas as pd

from rules import DEVICE_EVENTS

COLUMNS = ["time", "node", "type", "level", "missing", "person_count", "duration_s"]
VIOLATIONS = ("denied", "alarm")  # definisi "pelanggaran" yang sama dengan sejak Stage 2
SAME_EPISODE = pd.Timedelta(minutes=10)
KINDS = {"helmet": "Helm", "vest": "Rompi", "helmet+vest": "Helm dan rompi"}


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.reindex(columns=COLUMNS)
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    df["level"] = pd.to_numeric(df["level"], errors="coerce")
    df["person_count"] = pd.to_numeric(df["person_count"], errors="coerce")
    duration = pd.to_numeric(df["duration_s"], errors="coerce")
    df["duration_s"] = duration.where(duration.between(0, 86400), 0.0)  # di luar sehari pasti baris rusak
    df["missing"] = df["missing"].fillna("").astype(str).map(lambda m: "+".join(sorted(set(filter(None, m.split("+"))))))
    # dua dashboard yang terbuka di laptop yang sama menulis event yang sama ke satu berkas
    df = df.dropna(subset=["time"]).drop_duplicates()
    return df.sort_values("time", kind="stable").reset_index(drop=True)


@lru_cache(maxsize=2)
def _read(path: str, _mtime: float, _size: int) -> pd.DataFrame:
    return _clean(pd.read_csv(path, encoding="utf-8", on_bad_lines="skip"))


def load_csv(path: Path) -> pd.DataFrame:
    """Log event dari berkas; dibaca ulang hanya kalau berkasnya berubah. Kosong kalau tidak ada."""
    try:
        st = path.stat()
        return _read(str(path), st.st_mtime, st.st_size).copy()
    except (OSError, ValueError):
        return _clean(pd.DataFrame(columns=COLUMNS))


def from_events(events: list[dict]) -> pd.DataFrame:
    return _clean(pd.DataFrame([{**e, "time": pd.Timestamp.fromtimestamp(e["_rx"]),
                                 "missing": "+".join(e.get("missing") or [])} for e in events], columns=COLUMNS))


def select(df: pd.DataFrame, days: int | None, node: str | None, now: pd.Timestamp) -> pd.DataFrame:
    """days=1 berarti hari ini saja, None berarti semua."""
    if days:
        df = df[df["time"] >= now.normalize() - pd.Timedelta(days=days - 1)]
    return df[df["node"] == node] if node else df


def per_hour(df: pd.DataFrame) -> pd.DataFrame:
    """Jumlah pelanggaran per jam dalam sehari (0-23) menurut APD yang kurang."""
    v = df[df["type"].isin(VIOLATIONS)]
    table = pd.crosstab(v["time"].dt.hour, v["missing"].map(KINDS)) if len(v) else pd.DataFrame()
    return table.reindex(index=range(24), columns=list(KINDS.values()), fill_value=0).rename_axis("jam")


def hour_totals(df: pd.DataFrame) -> pd.Series:
    """Semua pelanggaran per jam, termasuk yang APD-nya tidak tercatat, supaya jumlahnya sama dengan daftar kejadian."""
    v = df[df["type"].isin(VIOLATIONS)]
    return v["time"].dt.hour.value_counts().reindex(range(24), fill_value=0).rename_axis("jam")


def zone_episodes(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Pelanggaran zona yang sudah selesai (kolom start, end, node, missing, seconds, alarmed) dan jumlah yang terputus.

    Mulai = waktu event warning/alarm pertama dikurangi duration_s-nya; selesai = event `cleared` berikutnya.
    Kalau di tengahnya ada gangguan atau `cleared`-nya tidak tercatat (dashboard ditutup), ujungnya tidak diketahui, jadi
    tidak dihitung. Gerbang tidak ikut karena ESP32 tidak mengirim event saat orang yang ditolak pergi.
    """
    done, cut, open_ = [], 0, {}
    for e in df.itertuples():
        cur = open_.get(e.node)
        started = e.time - pd.Timedelta(seconds=e.duration_s)
        # `warning` hanya dikirim dari NORMAL. `alarm` bisa menyusul di kejadian yang sama, tapi tidak kalau pelanggarannya
        # baru mulai lama setelah event terakhir. Keduanya berarti `cleared` yang lama tidak tercatat.
        if cur is not None and (e.type == "warning" or e.type == "alarm" and started - cur["last"] > SAME_EPISODE):
            cut += 1
            cur = None
        if e.type in ("warning", "alarm"):
            if cur is None:
                cur = open_[e.node] = {"start": started, "node": e.node,
                                       "missing": e.missing, "alarmed": False}
            cur["last"] = e.time
            cur["alarmed"] |= e.type == "alarm"
            cur["missing"] = max(cur["missing"], e.missing, key=len)
        elif cur is not None and e.type == "cleared":
            done.append({**cur, "end": e.time, "seconds": (e.time - cur["start"]).total_seconds()})
            del open_[e.node]
        elif cur is not None and e.type in DEVICE_EVENTS:
            cut += 1
            del open_[e.node]
    return pd.DataFrame(done, columns=["start", "end", "node", "missing", "alarmed", "seconds"]), cut


DURATION_BINS = [(0, 8, "3–7"), (8, 15, "8–14"), (15, 30, "15–29"), (30, 60, "30–59"), (60, float("inf"), "60+")]


def duration_counts(episodes: pd.DataFrame) -> list[tuple[str, int]]:
    s = episodes["seconds"]
    return [(label, int(((s >= a) & (s < b)).sum())) for a, b, label in DURATION_BINS]

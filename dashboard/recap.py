"""Isi halaman Rekap K3 dan Model: temuan, perbandingan, angka, dan daftar kejadian. Tanpa browser (diuji di test_recap.py)."""

import math
import time

import pandas as pd

import history
import view
from rules import EVENT_LABEL, ITEM_LABEL, ZONE_WARN_S
from sim import past_events
from store import EVENT_CSV, HISTORY_S

RANGES = {
    "sesi": ("30 menit", None),
    "hari": ("Hari ini", 1),
    "kemarin": ("Kemarin", 2),
    "7": ("7 hari", 7),
    "14": ("14 hari", 14),
    "30": ("30 hari", 30),
    "semua": ("Semua", None),
    "tanggal": ("Pilih tanggal", 1),
}
RANGE_TEXT = {
    "sesi": "dalam 30 menit terakhir",
    "hari": "hari ini",
    "kemarin": "kemarin",
    "7": "dalam 7 hari",
    "14": "dalam 14 hari",
    "30": "dalam 30 hari",
    "semua": "sejak pertama dicatat",
    "tanggal": "pada tanggal ini",
}
TIME_PARTS = {"pagi": (0, 11), "siang": (11, 15), "sore": (15, 24)}
APD_KEYS = ("helmet", "vest")
LOG_ROWS = 200
BIN_S = 60
KINDS = tuple(history.KINDS.values())
MONTHS = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
DAYS_ID = "Sen Sel Rab Kam Jum Sab Min".split()  # pandas dayofweek: 0=Sen .. 6=Min


def _parse_date(value: str | None) -> pd.Timestamp | None:
    if not value or not isinstance(value, str):
        return None
    stamp = pd.to_datetime(value, format="%Y-%m-%d", errors="coerce")
    return None if pd.isna(stamp) else stamp.normalize()


def _parse_hour(value) -> int | None:
    if value is None or value == "":
        return None
    try:
        h = int(value)
    except (TypeError, ValueError):
        return None
    return h if 0 <= h <= 23 else None


def _apd_list(missing: str) -> list[str]:
    return [k for k in missing.split("+") if k in APD_KEYS]


def _raw_table(snap, *, sim: bool, span: str, now: pd.Timestamp) -> pd.DataFrame:
    """Semua event mentah sebelum dipotong rentang waktu.

    Putaran otomatis simulasi berganti tiap beberapa detik, jadi di rekap harian ia tidak dihitung: jam sekarang akan
    tampak puluhan kali lebih buruk daripada jam lain. Keadaan yang sengaja dipilih orang tetap masuk.
    """
    events = snap["events"]
    if sim and span != "sesi":
        events = past_events(now.to_pydatetime().timestamp(), today=True) + [e for e in events if e.get("held", True)]
        events.sort(key=lambda e: e["_rx"])
    return history.from_events(events) if sim or span == "sesi" else history.load_csv(EVENT_CSV)


def filter_events(df: pd.DataFrame, *, part: str | None = None, apd: str | None = None,
                  hour: int | None = None, day: str | None = None,
                  from_day: str | None = None, to_day: str | None = None) -> pd.DataFrame:
    """Filter tambahan untuk bagian hari (pagi/siang/sore), jenis APD, jam tertentu, atau satu/rentang tanggal."""
    if df.empty:
        return df
    out = df
    if part in TIME_PARTS:
        lo, hi = TIME_PARTS[part]
        out = out[(out["time"].dt.hour >= lo) & (out["time"].dt.hour < hi)]
    h = _parse_hour(hour)
    if h is not None:
        out = out[out["time"].dt.hour == h]
    if apd in APD_KEYS:
        out = out[out["missing"].apply(lambda m: apd in _apd_list(m))]
    day_ts = _parse_date(day)
    if day_ts is not None:
        out = out[(out["time"] >= day_ts) & (out["time"] < day_ts + pd.Timedelta(days=1))]
    else:
        a, b = _parse_date(from_day), _parse_date(to_day)
        if a is not None:
            out = out[out["time"] >= a]
        if b is not None:
            out = out[out["time"] < b + pd.Timedelta(days=1)]
    return out


def _select_span(raw: pd.DataFrame, span: str, now: pd.Timestamp, date: str | None = None) -> pd.DataFrame:
    if span == "sesi":
        return raw[raw["time"] >= now - pd.Timedelta(seconds=HISTORY_S)]
    if span == "tanggal":
        target = _parse_date(date) or now.normalize()
        return raw[(raw["time"] >= target) & (raw["time"] < target + pd.Timedelta(days=1))]
    df = history.select(raw, RANGES[span][1], None, now)
    return df[df["time"] < now.normalize()] if span == "kemarin" else df


def events_table(snap, *, sim: bool, span: str, nodes, now: pd.Timestamp,
                 date: str | None = None, part: str | None = None,
                 apd: str | None = None, hour: int | None = None, day: str | None = None,
                 from_day: str | None = None, to_day: str | None = None) -> pd.DataFrame:
    """Event yang masuk hitungan. Simulasi dan "30 menit" memakai memori; sisanya events.csv."""
    raw = _raw_table(snap, sim=sim, span=span, now=now)
    raw = raw[raw["node"].isin(nodes)]
    df = _select_span(raw, span, now, date=date)
    return filter_events(df, part=part, apd=apd, hour=hour, day=day, from_day=from_day, to_day=to_day)


def _seconds(s: float) -> str:
    return f"{int(s)} detik" if s < 90 else f"{s / 60:.0f} menit"


def _short_day(day: pd.Timestamp, today: pd.Timestamp) -> str:
    if day == today:
        return "Hari ini"
    if day == today - pd.Timedelta(days=1):
        return "Kemarin"
    return f"{DAYS_ID[day.dayofweek]} {day.day}"


def _long_day(day: pd.Timestamp) -> str:
    return f"{DAYS_ID[day.dayofweek]}, {day.day} {MONTHS[day.month - 1]}"


def _gate_stats(df: pd.DataFrame) -> tuple[int, int, int | None]:
    g = df[df["node"] == "gate1"]
    denied = int((g["type"] == "denied").sum())
    granted = int((g["type"] == "granted").sum())
    total = denied + granted
    return denied, total, (round(100 * denied / total) if total else None)


def compare_period(raw_nodes: pd.DataFrame, cur_df: pd.DataFrame, *, span: str, nodes,
                   now: pd.Timestamp, date: str | None = None, part: str | None = None,
                   apd: str | None = None, hour: int | None = None) -> dict:
    """Bandingkan jumlah pelanggaran dengan rentang sebelumnya yang sama panjang.

    Hari ini belum selesai, jadi dibandingkan sampai jam yang sama saja (baik untuk rentang 1 hari maupun N hari).
    Tidak pernah menulis "membaik" atau "memburuk". Kalau data masa sebelumnya tidak ada, tidak membandingkan.
    """
    cur_v = int(cur_df["type"].isin(history.VIOLATIONS).sum())
    cur_gd, cur_gt, cur_gp = _gate_stats(cur_df) if "gate1" in nodes else (0, 0, None)
    today = now.normalize()
    tod = now - today  # waktu berjalan sejak tengah malam hari ini

    prev_start = prev_end = None
    prev_label = ""
    if span == "hari":
        prev_start = today - pd.Timedelta(days=1)
        prev_end = prev_start + tod
        prev_label = "kemarin jam segini"
    elif span == "kemarin":
        prev_start = today - pd.Timedelta(days=2)
        prev_end = today - pd.Timedelta(days=1)
        prev_label = "sehari sebelumnya"
    elif span == "tanggal":
        target = _parse_date(date) or today
        prev_start = target - pd.Timedelta(days=1)
        prev_end = prev_start + tod if target == today else target
        prev_label = "kemarin jam segini" if target == today else "sehari sebelumnya"
    elif span in ("7", "14", "30"):
        n = int(span)
        # Rentang saat ini = [today-(n-1)d 00:00 .. now]; rentang pembanding tepat sama panjangnya:
        # [today-(2n-1)d 00:00 .. (today-n d) + tod]
        prev_start = today - pd.Timedelta(days=2 * n - 1)
        prev_end = today - pd.Timedelta(days=n) + tod
        prev_label = f"{n} hari sebelumnya"

    base = {
        "total": cur_v, "prev_total": None, "prev_label": "",
        "gate_denied": cur_gd, "gate_total": cur_gt, "gate_pct": cur_gp,
        "prev_gate_denied": None, "prev_gate_total": None, "prev_gate_pct": None,
        "short": f"{cur_v} pelanggaran", "extra": "",
    }
    if prev_start is None:
        return base

    prev_window = raw_nodes[(raw_nodes["time"] >= prev_start) & (raw_nodes["time"] < prev_end)]
    if prev_window.empty:
        return base

    prev_df = filter_events(prev_window, part=part, apd=apd, hour=hour)
    prev_v = int(prev_df["type"].isin(history.VIOLATIONS).sum())
    short = f"{cur_v} pelanggaran, {prev_label} {prev_v}"
    prev_gd, prev_gt, prev_gp = _gate_stats(prev_df) if "gate1" in nodes else (0, 0, None)
    extra = ""
    if span in ("7", "14", "30") and "gate1" in nodes and cur_gp is not None and prev_gp is not None:
        extra = f". Ditolak di gerbang {cur_gp}%, sebelumnya {prev_gp}%"
    return {
        "total": cur_v, "prev_total": prev_v, "prev_label": prev_label,
        "gate_denied": cur_gd, "gate_total": cur_gt, "gate_pct": cur_gp,
        "prev_gate_denied": prev_gd if prev_gt else None, "prev_gate_total": prev_gt if prev_gt else None,
        "prev_gate_pct": prev_gp, "short": short, "extra": extra,
    }


def _day_range(df: pd.DataFrame, span: str, now: pd.Timestamp, date: str | None) -> list[pd.Timestamp]:
    today = now.normalize()
    if span == "hari":
        return [today]
    if span == "kemarin":
        return [today - pd.Timedelta(days=1)]
    if span == "tanggal":
        return [_parse_date(date) or today]
    if span == "sesi":
        return [today]
    if span in ("7", "14", "30"):
        n = int(span)
        return [today - pd.Timedelta(days=n - 1 - i) for i in range(n)]
    if df.empty:
        return [today]
    first = df["time"].min().normalize()
    last = max(today, df["time"].max().normalize())
    return list(pd.date_range(first, last, freq="D"))


def _working_hours(df: pd.DataFrame, part: str | None) -> list[int]:
    if part in TIME_PARTS:
        lo, hi = TIME_PARTS[part]
        default_lo, default_hi = (max(lo, 7), min(hi - 1, 16)) if lo <= 16 else (lo, min(hi - 1, 21))
        if not df.empty:
            hrs = df["time"].dt.hour
            default_lo = min(default_lo, int(hrs.min()))
            default_hi = max(default_hi, int(hrs.max()))
        return list(range(max(lo, default_lo), min(hi, default_hi + 1)))
    shown = set(range(7, 17))
    if not df.empty:
        shown |= {int(h) for h in df["time"].dt.hour}
    # Celah pendek tetap digambar; tiga jam kosong berturut-turut atau lebih (misalnya dini hari) dilewati.
    ordered = sorted(shown)
    for a, b in zip(ordered, ordered[1:]):
        if b - a <= 3:
            shown |= set(range(a, b))
    return sorted(shown)


def daily_history(raw_nodes: pd.DataFrame, *, span: str, now: pd.Timestamp,
                  date: str | None = None, limit: int = 14) -> list[dict]:
    """Riwayat pelanggaran per hari (paling banyak 14 hari terakhir) mengikuti filter lokasi.

    Hari tanpa catatan sama sekali di lokasi terpilih diberi has_data=False dan violations=None
    supaya tidak keliru digambar sebagai 0.
    """
    if raw_nodes.empty:
        return []
    today = now.normalize()
    first_day = raw_nodes["time"].min().normalize()
    last_day = max(today, raw_nodes["time"].max().normalize())
    start_day = max(first_day, last_day - pd.Timedelta(days=limit - 1))
    days = list(pd.date_range(start_day, last_day, freq="D"))
    selected_set = {d.strftime("%Y-%m-%d") for d in _day_range(raw_nodes, span, now, date)}

    day_str = raw_nodes["time"].dt.strftime("%Y-%m-%d")
    has_data_days = set(day_str.unique())
    viol_counts = (
        raw_nodes[raw_nodes["type"].isin(history.VIOLATIONS)]
        .groupby(day_str)
        .size()
        .to_dict()
    )

    # Hari ini belum selesai, jadi satu hari di masa pembanding cuma dihitung sampai jam yang sama (lihat compare_period).
    back = int(span) if span in ("7", "14", "30") else 1 if span == "hari" else None
    cut_day = today - pd.Timedelta(days=back) if back else None
    cut_count = 0
    if cut_day is not None:
        same = raw_nodes[(raw_nodes["time"] >= cut_day) & (raw_nodes["time"] < cut_day + (now - today))]
        cut_count = int(same["type"].isin(history.VIOLATIONS).sum())

    out = []
    for d in days:
        key = d.strftime("%Y-%m-%d")
        present = key in has_data_days
        out.append({
            "date": key,
            "day": int(d.day),
            "weekday": DAYS_ID[d.dayofweek],
            "short": f"{d.day} {MONTHS[d.month - 1]}",
            "long": _long_day(d),
            "has_data": present,
            "violations": int(viol_counts.get(key, 0)) if present else None,
            "selected": key in selected_set,
            "compared": cut_count if present and d == cut_day else None,
        })
    return out


def shelf_grid(df: pd.DataFrame, *, nodes: list[str], titles: dict, span: str,
               now: pd.Timestamp, date: str | None = None, part: str | None = None) -> tuple[list[dict], int]:
    """Hitungan cekungan per lokasi, per jam, per jenis APD untuk papan rak Rekap.

    Kejadian tanpa helm sekaligus rompi dihitung pada helm maupun rompi, sehingga total cekungan
    bisa lebih banyak daripada jumlah kejadian pelanggaran.
    """
    viol = df[df["type"].isin(history.VIOLATIONS)]
    hours = _working_hours(viol if not viol.empty else df, part)
    target_day = _day_range(df, span, now, date)[0]
    is_today = (span == "hari") or (span == "tanggal" and target_day == now.normalize())

    counts: dict[tuple[str, int, str], int] = {}
    missing_total = 0
    for row in viol.itertuples():
        h = int(row.time.hour)
        for apd in _apd_list(row.missing):
            key = (row.node, h, apd)
            counts[key] = counts.get(key, 0) + 1
            missing_total += 1

    # Urutan rak: Zona kerja A dulu, lalu Gerbang masuk (sesuai d/rekap.html), plus node lain bila ada.
    ordered = [n for n in ("zoneA", "gate1") if n in nodes] + [n for n in nodes if n not in ("zoneA", "gate1")]
    shelves = []
    for loc in ordered:
        shelves.append({
            "node": loc,
            "title": titles.get(loc, loc),
            "hours": [
                {
                    "hour": h,
                    "label": f"{h:02d}.00",
                    "helmet": counts.get((loc, h, "helmet"), 0),
                    "vest": counts.get((loc, h, "vest"), 0),
                    "pending": is_today and h > now.hour,
                }
                for h in hours
            ],
        })
    return shelves, missing_total


def _where_phrase(node: str, titles: dict) -> str:
    return "di gerbang" if node == "gate1" else f"di {titles.get(node, node)}"


def findings(df: pd.DataFrame, *, span: str, titles: dict, now: pd.Timestamp,
             date: str | None = None, part: str | None = None, limit: int = 4) -> list[dict]:
    """Hitung temuan utama di Python (sama dengan logika d/rekap.html): satu APD, satu lokasi, satu jam, berulang.

    - Rentang multi-hari (7, 14, 30, semua): minimal 3 kejadian di lebih dari 1 hari berbeda.
    - Rentang 1 hari (hari, kemarin, tanggal) dan sesi (30 menit): minimal 2 kejadian pada lokasi & APD yang sama.
    - Kejadian tanpa helm sekaligus rompi ikut dihitung pada helm maupun rompi.
    - Paling banyak `limit` temuan (default 4, bergantian lewat tombol "Berikutnya").
    """
    viol = df[df["type"].isin(history.VIOLATIONS)]
    if viol.empty:
        return []

    today = now.normalize()
    yesterday = today - pd.Timedelta(days=1)
    now_hour = now.hour
    single_day = span in ("hari", "kemarin", "tanggal")
    is_sesi = span == "sesi"
    days = _day_range(df, span, now, date)

    buckets: dict[tuple, list] = {}
    for row in viol.itertuples():
        items = _apd_list(row.missing)
        if not items:
            continue
        day_key = row.time.strftime("%Y-%m-%d")
        h = int(row.time.hour)
        for apd in items:
            key = (row.node, apd, None if (single_day or is_sesi) else h)
            buckets.setdefault(key, []).append((row.time, day_key, h))

    ranked = []
    for (node, apd, h), rows in buckets.items():
        cnt = len(rows)
        distinct_days = len({r[1] for r in rows})
        if single_day or is_sesi:
            if cnt < 2:
                continue
            present_hours = sorted({r[2] for r in rows})
            peak = max(present_hours, key=lambda hr: (sum(1 for r in rows if r[2] == hr), -hr))
            ranked.append((cnt, distinct_days, peak, node, apd, rows))
        else:
            if cnt < 3 or distinct_days < 2:
                continue
            ranked.append((cnt, distinct_days, h, node, apd, rows))

    ranked.sort(key=lambda x: (-x[0], -x[1], x[2], x[3], x[4]))
    out = []
    for rank, (cnt, distinct_days, h, node, apd, rows) in enumerate(ranked[:limit]):
        apd_name = ITEM_LABEL[apd].lower()
        node_title = titles.get(node, node)
        where = _where_phrase(node, titles)
        kapan = "Hari ini" if h > now_hour else "Besok"
        if is_sesi:
            heading = f"Cek {apd_name} {where}"
            ket = f"{cnt} kali tanpa {apd_name} dalam 30 menit terakhir, terbanyak jam {h}"
            next_title = f"{apd_name} {where}, jam {h}"
        elif single_day:
            target_day = days[0]
            day_word = "hari ini" if target_day == today else "kemarin" if target_day == yesterday else _long_day(target_day)
            heading = f"{kapan} jam {h}, cek {apd_name} {where}"
            ket = f"{cnt} kali tanpa {apd_name} {day_word}, terbanyak jam {h}"
            next_title = f"{apd_name} {where}, jam {h}"
        else:
            heading = f"{kapan} jam {h}, cek {apd_name} {where}"
            prefix = "Paling sering terulang: " if rank == 0 else ""
            ket = f"{prefix}{cnt} kali dalam {len(days)} hari, di {distinct_days} hari berbeda"
            next_title = f"{apd_name} {where}, jam {h}"

        out.append({
            "node": node, "node_title": node_title, "where": where, "apd": apd, "apd_label": apd_name,
            "hour": None if (single_day or is_sesi) else h, "peak_hour": h,
            "single_day": single_day or is_sesi, "count": cnt, "days_hit": distinct_days, "total_days": len(days),
            "heading": heading, "summary": ket, "next_title": next_title,
        })
    return out


def summary(df: pd.DataFrame, span: str) -> dict:
    """Rangkuman yang disusun dari template: tiap kalimat hanya muncul kalau angkanya ada."""
    hours, (episodes, _) = history.per_hour(df), history.zone_episodes(df)
    kinds, per = hours.sum(), history.hour_totals(df)
    total = int(per.sum())
    when = RANGE_TEXT.get(span, "")
    if df.empty:
        return {"title": f"Belum ada kejadian {when}", "lines": [], "total": 0}
    if not total:
        return {"title": f"Tidak ada pelanggaran {when}", "lines": [f"{len(df)} kejadian tercatat."], "total": 0}
    top = kinds[kinds == kinds.max()].index
    title = f"{total} pelanggaran {when}" + ("" if not kinds.max() else f", paling sering tanpa {top[0].lower()}"
                                             if len(top) == 1 else ", jenisnya berimbang")
    denied, alarm = (int((df["type"] == t).sum()) for t in ("denied", "alarm"))
    parts = [f"{n} {what}" for n, what in ((denied, "ditolak di gerbang"), (alarm, "alarm di zona")) if n]
    lines = [f"{' dan '.join(parts)}."[:1].upper() + f"{' dan '.join(parts)}."[1:]]
    granted = int((df["type"] == "granted").sum())
    if granted and denied:
        lines.append(f"{100 * denied / (granted + denied):.0f}% dari {granted + denied} keputusan di gerbang ditolak.")
    if span != "sesi" and per.max() < total and (per == per.max()).sum() == 1:
        lines.append(f"Pelanggaran terbanyak pukul {per.idxmax():02d}.00\u2060–\u2060{per.idxmax():02d}.59, {int(per.max())} kejadian.")
    if len(episodes):
        lines.append(f"Di zona, separuh kejadian selesai dalam {_seconds(episodes['seconds'].median())}, paling lama "
                     f"{_seconds(episodes['seconds'].max())}.")
    dark = int(((df["type"] == "granted") & (df["level"] == 1)).sum())
    if dark:
        lines.append(f"{dark} izin masuk diberikan saat gambar gelap.")
    broken = int(df["type"].isin(("fault", "offline")).sum())
    if broken:
        lines.append(f"Kamera atau alatnya terputus {broken} kali. Selama itu pelanggaran tidak tercatat.")
    return {"title": title, "lines": lines, "total": total}


def _bins(now: float):
    first = int((now - HISTORY_S) // BIN_S) * BIN_S
    return range(first, int(now // BIN_S) * BIN_S + 1, BIN_S)


def session_series(snap, nodes, now: float) -> dict:
    """Per menit selama 30 menit: porsi orang ber-APD lengkap, dan pelanggaran menurut APD yang kurang."""
    bins = _bins(now)
    seen = {b: [0, 0] for b in bins}
    for t, node, persons, compliant in snap["detections"]:
        b = int(t // BIN_S) * BIN_S
        if node in nodes and b in seen:
            seen[b][0] += persons
            seen[b][1] += compliant
    broken = {b: dict.fromkeys(KINDS, 0) for b in bins}
    for e in snap["events"]:
        b, kind = int(e["_rx"] // BIN_S) * BIN_S, history.KINDS.get("+".join(sorted(e["missing"])))
        if e["node"] in nodes and e["type"] in history.VIOLATIONS and b in broken and kind:
            broken[b][kind] += 1
    label = lambda b: time.strftime("%H.%M", time.localtime(b))  # noqa: E731
    return {"labels": [label(b) for b in bins],
            "comply": [round(100 * c / n) if n else None for n, c in seen.values()],
            "kinds": {k: [v[k] for v in broken.values()] for k in KINDS}}


def violation_rows(df: pd.DataFrame, titles: dict, episodes=None, limit: int = LOG_ROWS) -> list[dict]:
    """Daftar pelanggaran (denied & alarm) terbaru di atas untuk drawer 'Semua catatan'."""
    viol = df[df["type"].isin(history.VIOLATIONS)]
    rows = []
    for e in viol.iloc[::-1].head(limit).itertuples():
        items = _apd_list(e.missing)
        what = "Tanpa " + " dan ".join(ITEM_LABEL[k].lower() for k in items) if items else "APD belum tercatat"
        sec = None
        if e.type == "alarm" and episodes is not None and len(episodes):
            # Cocokkan episode zona yang memuat waktu alarm ini
            m = episodes[(episodes["node"] == e.node) & (episodes["start"] <= e.time) & (episodes["end"] >= e.time)]
            if len(m):
                sec = float(m.iloc[0]["seconds"])
        kind_text = "Ditolak masuk" if e.type == "denied" else (f"Alarm, {_seconds(sec)}" if sec is not None else "Alarm")
        day_ts = e.time.normalize()
        rows.append({
            "day": day_ts.strftime("%Y-%m-%d"),
            "day_label": _long_day(day_ts),
            "time": e.time.strftime("%H.%M"),
            "hour": int(e.time.hour),
            "node": e.node,
            "node_title": titles.get(e.node, e.node),
            "apds": items,
            "what": what,
            "kind": kind_text,
        })
    return rows


def recap(snap, *, sim: bool, span: str, nodes, titles, now: float,
          date: str | None = None, part: str | None = None, apd: str | None = None,
          hour: int | None = None, day: str | None = None,
          from_day: str | None = None, to_day: str | None = None) -> dict:
    stamp = pd.Timestamp.fromtimestamp(now)
    raw = _raw_table(snap, sim=sim, span=span, now=stamp)
    raw_nodes = raw[raw["node"].isin(nodes)]
    span_df = _select_span(raw_nodes, span, stamp, date=date)
    df = filter_events(span_df, part=part, apd=apd, hour=hour, day=day, from_day=from_day, to_day=to_day)
    episodes, cut = history.zone_episodes(df)
    # Lama tiap alarm dicari sebelum disaring: event `cleared` tidak menyebut APD, jadi ikut terbuang oleh filter APD
    lasted = history.zone_episodes(span_df)[0]
    hours = history.per_hour(df)
    hourly_totals = history.hour_totals(df).tolist()
    viol_count = int(df["type"].isin(history.VIOLATIONS).sum())
    shelves, missing_total = shelf_grid(df, nodes=list(nodes), titles=titles, span=span, now=stamp, date=date, part=part)
    hist_raw = raw_nodes if span != "sesi" else _raw_table(snap, sim=sim, span="14", now=stamp)
    if span == "sesi":
        hist_raw = hist_raw[hist_raw["node"].isin(nodes)]
        if hist_raw.empty and not raw_nodes.empty:
            hist_raw = raw_nodes
    date_bounds = (
        {"min": raw_nodes["time"].min().strftime("%Y-%m-%d"), "max": max(stamp, raw_nodes["time"].max()).strftime("%Y-%m-%d")}
        if not raw_nodes.empty else {"min": stamp.strftime("%Y-%m-%d"), "max": stamp.strftime("%Y-%m-%d")}
    )

    out = {
        "span": span, **summary(df, span), "log": log_rows(df, titles, lasted), "count": len(df),
        "violations_total": viol_count, "missing_total": missing_total, "violations": violation_rows(df, titles, lasted),
        "hourly": {"labels": [f"{h:02d}" for h in hours.index], "totals": hourly_totals},
        "shelves": shelves,
        "daily_history": daily_history(hist_raw, span=span, now=stamp, date=date),
        "findings": findings(df, span=span, titles=titles, now=stamp, date=date, part=part),
        "compare": compare_period(raw_nodes, df, span=span, nodes=nodes, now=stamp, date=date, part=part,
                                  apd=apd, hour=hour),
        "date_bounds": date_bounds,
        "durations": [{"label": k, "n": n} for k, n in history.duration_counts(episodes)] if len(episodes) else [],
        "alarmed": int(episodes["alarmed"].sum()) if len(episodes) else 0, "cut": cut, "from": f"{ZONE_WARN_S:.0f}",
        "chart": None,
    }
    if span == "sesi":
        out["session"] = session_series(snap, nodes, now)
    else:
        out["chart"] = {"labels": [f"{h:02d}" for h in hours.index], "kinds": {k: hours[k].tolist() for k in KINDS}}
    return out


def log_rows(df: pd.DataFrame, titles, episodes=None, limit=LOG_ROWS) -> list[dict]:
    """Catatan terbaru di atas. Lama pelanggaran baru diketahui saat selesai, jadi hanya ditulis di baris itu."""
    lasted = {} if episodes is None else {(e.node, e.end): e.seconds for e in episodes.itertuples()}
    rows = []
    for e in df.iloc[::-1].head(limit).itertuples():
        device = e.type in history.DEVICE_EVENTS
        count = "" if device or not e.person_count > 0 else str(e.person_count).removesuffix(".0")
        seconds = lasted.get((e.node, e.time)) if e.type == "cleared" else None
        rows.append({"time": f"{e.time.day} {MONTHS[e.time.month - 1]} {e.time:%H.%M.%S}", "node": titles.get(e.node, e.node),
                     "tone": "warn" if e.type == "granted" and e.level == 1 else view.EVENT_TONE.get(e.type, "off"),
                     "label": EVENT_LABEL.get(e.type, str(e.type)) + (f", {_seconds(seconds)}" if seconds is not None else "")
                     + (", gambar gelap" if e.type == "granted" and e.level == 1 else ""),
                     "what": "" if device else history.KINDS.get(e.missing, ""),
                     "count": count})
    return rows


def hours_csv(df: pd.DataFrame) -> str:
    hours = history.per_hour(df)
    totals = history.hour_totals(df)
    unknown = totals - hours.sum(axis=1)
    if unknown.any():  # kolom ini hanya muncul kalau memang ada, supaya Total tetap bisa dijumlah ulang
        hours = hours.assign(**{"APD tidak tercatat": unknown})
    return hours.assign(Total=totals).to_csv()


# ---------- Halaman Model ----------

def _date(value) -> str:
    stamp = pd.to_datetime(value, errors="coerce")
    return "" if pd.isna(stamp) else f"{stamp.day} {MONTHS[stamp.month - 1]} {stamp.year}"


def model_page(metrics: dict, snap, nodes, titles, now: float) -> dict:
    out = {"ready": False, "session": model_session(snap, nodes, titles, now)}
    name = metrics.get("selected_model")
    chosen, rule = (metrics.get("models") or {}).get(name) or {}, metrics.get("rule_baseline") or {}
    report, matrix = chosen.get("report") or {}, chosen.get("confusion_matrix") or []
    classes = [c for c in view.MODEL_CLASSES if c in report]
    if not classes or len(matrix) != len(classes) or any(len(r) != len(classes) for r in matrix):
        return out
    total, right = sum(map(sum, matrix)), sum(matrix[i][i] for i in range(len(matrix)))
    if not total:
        return out
    bad_rows = [i for i, c in enumerate(classes) if c != "PATUH"]
    ok_at = classes.index("PATUH") if "PATUH" in classes else None
    bad_total = sum(sum(matrix[i]) for i in bad_rows)
    unsafe = sum(matrix[i][ok_at] for i in bad_rows) if ok_at is not None else None
    ok_total = sum(matrix[ok_at]) if ok_at is not None else None
    false_alarm = (ok_total - matrix[ok_at][ok_at]) if ok_at is not None else None
    weak = min(classes, key=lambda c: report[c]["recall"])
    cols = ("accuracy", "precision_macro", "recall_macro", "f1_macro")
    rows = [{"name": view.MODEL_LABEL.get(k, k), "used": k == name, "values": [v.get(c) for c in cols]}
            for k, v in metrics["models"].items()]
    if rule:
        rows.append({"name": "Aturan geometri lama", "used": False, "values": [rule.get(c) for c in cols]})
    date = _date(metrics.get("generated_at"))
    lines = [f"Hasil uji asli{' ' + date if date else ''}, pada {total} baris yang tidak ikut melatih."]
    if unsafe is not None:
        worst = max(bad_rows, key=lambda i: matrix[i][ok_at])
        lines.append(f"{unsafe} dari {bad_total} baris yang APD-nya kurang keliru dianggap lengkap"
                     + (f", {matrix[worst][ok_at]} di antaranya {view.class_label(classes[worst]).lower()}." if unsafe else "."))
    note = ""
    if weak != "PATUH" and ok_at is not None:
        row = matrix[classes.index(weak)]
        note = f", tapi {sum(row) - row[ok_at]} dari {sum(row)} tetap dianggap kurang APD"
    weakest = f"{view.class_label(weak)} hanya {report[weak]['recall'] * 100:.0f}% yang dikenali tepat{note}."
    reason = ""
    if isinstance(rule.get("f1_macro"), float) and rule["f1_macro"] > chosen.get("f1_macro", 0):
        reason = "Aturan geometri lama masih sedikit lebih baik di test set ini, tapi tidak bisa menyebut confidence prediksinya."
    split_same_people = "segmen" in str(metrics.get("split") or "")
    if split_same_people:
        lines.append("Orang di test set juga ada di training set, jadi hasil untuk orang baru belum diketahui.")
    basis = "Satu baris adalah satu orang di satu gambar. Di gerbang, keputusan diambil dari rata-rata 1 detik."
    people_count = metrics.get("people_count")
    if not isinstance(people_count, int) or isinstance(people_count, bool) or people_count < 1:
        people_count = None
    return {
        **out, "ready": True, "ok_at": ok_at,
        "title": f"Model benar pada {right} dari {total} baris test set ({100 * right / total:.0f}%)",
        "lines": lines, "basis": basis, "weakest": weakest, "reason": reason,
        "classes": [view.class_label(c) for c in classes], "matrix": matrix,
        "recall": [report[c]["recall"] for c in classes], "compare": rows,
        "tested_at": date, "total": total, "right": right,
        "bad_total": bad_total, "missed": unsafe, "ok_total": ok_total, "false_alarm": false_alarm,
        "split_same_people": split_same_people, "people_count": people_count,
    }


def model_session(snap, nodes, titles, now: float) -> dict:
    """30 menit terakhir: kelas yang dipilih model dan cahaya di gambar, per titik. Posisi dalam persen lebar grafik."""
    start = now - HISTORY_S
    at = lambda t: round(100 * (t - start) / HISTORY_S, 2)  # noqa: E731
    out = []
    for node in nodes:
        runs = [{"cls": view.class_label(c), "key": c, "left": at(a), "width": round(max(0.08, at(b) - at(a)), 2)}
                for c, a, b in class_runs(snap["predictions"], node, start)]
        step, buckets = HISTORY_S / 180, {}
        for t, n, v in snap["brightness"]:
            if n == node and t >= start:
                buckets.setdefault(int((t - start) // step), []).append(v)
        light = [[round(100 * (i + 0.5) / 180, 2), round(100 * min(v), 1)] for i, v in sorted(buckets.items())]
        out.append({"title": titles.get(node, node), "runs": runs, "light": light})
    ticks = [{"at": at(t), "label": time.strftime("%H.%M", time.localtime(t))}
             for t in range(math.ceil(start / 600) * 600, int(now) + 1, 600)]
    return {"nodes": out, "ticks": ticks, "dark": round(100 * view.DARK)}


MAX_HOLD_S = 3


def class_runs(predictions, node, start):
    """Prediksi berurutan dengan kelas yang sama digabung: [(kelas, mulai, selesai)]."""
    runs = []
    for t, n, p in predictions:
        if n != node or t < start:
            continue
        if runs and t - runs[-1][2] <= MAX_HOLD_S:
            runs[-1][2] = t
            if runs[-1][0] == p["cls"]:
                continue
        runs.append([p["cls"], t, t])
    return runs

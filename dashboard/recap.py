"""Isi halaman Rekap K3 dan Model: angka, kalimat, dan deret grafik. Tanpa browser, jadi bisa diuji di test_view.py."""

import math
import time

import pandas as pd

import history
import view
from rules import EVENT_LABEL, ZONE_WARN_S
from sim import past_events
from store import EVENT_CSV, HISTORY_S

RANGES = {"sesi": ("30 menit", None), "hari": ("Hari ini", 1), "kemarin": ("Kemarin", 2), "7": ("7 hari", 7), "30": ("30 hari", 30),
          "semua": ("Semua", None)}
RANGE_TEXT = {"sesi": "dalam 30 menit terakhir", "hari": "hari ini", "kemarin": "kemarin", "7": "dalam 7 hari", "30": "dalam 30 hari",
              "semua": "sejak pertama dicatat"}
LOG_ROWS = 200
BIN_S = 60
KINDS = tuple(history.KINDS.values())


def events_table(snap, *, sim: bool, span: str, nodes, now: pd.Timestamp) -> pd.DataFrame:
    """Event yang masuk hitungan. Simulasi dan "30 menit" memakai memori; sisanya events.csv."""
    events = snap["events"] if span == "sesi" or not sim else past_events(now.timestamp()) + snap["events"]
    raw = history.from_events(events) if sim or span == "sesi" else history.load_csv(EVENT_CSV)
    raw = raw[raw["node"].isin(nodes)]
    if span == "sesi":
        return raw[raw["time"] >= now - pd.Timedelta(seconds=HISTORY_S)]
    df = history.select(raw, RANGES[span][1], None, now)
    return df[df["time"] < now.normalize()] if span == "kemarin" else df


def _seconds(s: float) -> str:
    return f"{int(s)} detik" if s < 90 else f"{s / 60:.0f} menit"


def summary(df: pd.DataFrame, span: str) -> dict:
    """Rangkuman yang disusun dari templat: tiap kalimat hanya muncul kalau angkanya ada."""
    hours, (episodes, _) = history.per_hour(df), history.zone_episodes(df)
    kinds, per, total = hours.sum(), hours.sum(axis=1), int(hours.to_numpy().sum())
    when = RANGE_TEXT[span]
    if df.empty:
        return {"title": f"Belum ada kejadian {when}", "lines": [], "total": 0}
    if not total:
        return {"title": f"Tidak ada pelanggaran {when}", "lines": [f"{len(df)} kejadian tercatat."], "total": 0}
    top = kinds[kinds == kinds.max()].index
    title = f"{total} pelanggaran {when}, " + (f"paling sering tanpa {top[0].lower()}" if len(top) == 1 else "jenisnya berimbang")
    # rincian yang bisa dijumlahkan kembali menjadi angka di judul
    known = df[df["missing"].isin(history.KINDS)]
    denied, alarm = (int((known["type"] == t).sum()) for t in ("denied", "alarm"))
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
        lines.append(f"Kamera atau kotaknya terputus {broken} kali. Selama itu pelanggaran tidak tercatat.")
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
            # menit tanpa orang dikirim None, supaya garisnya putus dan tidak terlihat seperti 0%
            "comply": [round(100 * c / n) if n else None for n, c in seen.values()],
            "kinds": {k: [v[k] for v in broken.values()] for k in KINDS}}


def recap(snap, *, sim: bool, span: str, nodes, titles, now: float) -> dict:
    stamp = pd.Timestamp.fromtimestamp(now)
    df = events_table(snap, sim=sim, span=span, nodes=nodes, now=stamp)
    episodes, cut = history.zone_episodes(df)
    out = {"span": span, **summary(df, span), "log": log_rows(df, titles, episodes), "count": len(df),
           "durations": [{"label": k, "n": n} for k, n in history.duration_counts(episodes)] if len(episodes) else [],
           "alarmed": int(episodes["alarmed"].sum()) if len(episodes) else 0, "cut": cut, "from": f"{ZONE_WARN_S:.0f}", "chart": None}
    if span == "sesi":
        out["session"] = session_series(snap, nodes, now)
    else:
        hours = history.per_hour(df)
        out["chart"] = {"labels": [f"{h:02d}" for h in hours.index], "kinds": {k: hours[k].tolist() for k in KINDS}}
    return out


MONTHS = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()


def log_rows(df: pd.DataFrame, titles, episodes=None, limit=LOG_ROWS) -> list[dict]:
    """Catatan terbaru di atas. Lama pelanggaran baru diketahui saat selesai, jadi hanya ditulis di baris itu."""
    lasted = {} if episodes is None else {(e.node, e.end): e.seconds for e in episodes.itertuples()}
    rows = []
    for e in df.iloc[::-1].head(limit).itertuples():
        device = e.type in history.DEVICE_EVENTS
        count = "" if device or not e.person_count > 0 else str(e.person_count).removesuffix(".0")
        seconds = lasted.get((e.node, e.time)) if e.type == "cleared" else None
        rows.append({"time": f"{e.time.day} {MONTHS[e.time.month - 1]} {e.time:%H.%M.%S}", "node": titles.get(e.node, e.node),
                     "tone": "warn" if e.type == "granted" and e.level == 1 else view.EVENT_TONE.get(e.type, "off"), "label": EVENT_LABEL.get(e.type, str(e.type)) + (f", {_seconds(seconds)}" if seconds is not None else "")
                     + (", gambar gelap" if e.type == "granted" and e.level == 1 else ""),
                     "what": "" if device else history.KINDS.get(e.missing, ""),
                     "count": count})
    return rows


def hours_csv(df: pd.DataFrame) -> str:
    hours = history.per_hour(df)
    return hours.assign(Total=hours.sum(axis=1)).to_csv()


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
    if not classes or len(matrix) != len(classes):
        return out
    total, right = sum(map(sum, matrix)), sum(matrix[i][i] for i in range(len(matrix)))
    bad_rows = [i for i, c in enumerate(classes) if c != "PATUH"]
    ok_at = classes.index("PATUH") if "PATUH" in classes else None
    unsafe = sum(matrix[i][ok_at] for i in bad_rows) if ok_at is not None else None
    weak = min(classes, key=lambda c: report[c]["recall"])
    cols = ("accuracy", "precision_macro", "recall_macro", "f1_macro")
    rows = [{"name": view.MODEL_LABEL.get(k, k), "used": k == name, "values": [v.get(c) for c in cols]}
            for k, v in metrics["models"].items()]
    if rule:
        rows.append({"name": "Aturan geometri Stage 2", "used": False, "values": [rule.get(c) for c in cols]})
    date = _date(metrics.get("generated_at"))
    lines = [f"Hasil uji asli{' ' + date if date else ''}, pada {total} baris yang tidak ikut melatih."]
    if unsafe is not None:
        worst = max(bad_rows, key=lambda i: matrix[i][ok_at])
        lines.append(f"{unsafe} dari {sum(sum(matrix[i]) for i in bad_rows)} baris yang APD-nya kurang keliru dianggap lengkap"
                     + (f", {matrix[worst][ok_at]} di antaranya {view.class_label(classes[worst]).lower()}." if unsafe else "."))
    note = ""
    if weak != "PATUH" and ok_at is not None:  # salah nama kelas tidak sama bahayanya dengan salah dianggap lengkap
        row = matrix[classes.index(weak)]
        note = f", tapi {sum(row) - row[ok_at]} dari {sum(row)} tetap dianggap kurang APD"
    weakest = f"{view.class_label(weak)} hanya {report[weak]['recall'] * 100:.0f}% yang dikenali tepat{note}."
    reason = ""
    if isinstance(rule.get("f1_macro"), float) and rule["f1_macro"] > chosen.get("f1_macro", 0):
        reason = "Aturan geometri Stage 2 masih sedikit lebih baik di data uji ini, tapi tidak bisa menyebut seberapa yakin tebakannya."
    # Pembagian per segmen rekaman membuat orang yang sama ada di data latih dan data uji
    if "segmen" in str(metrics.get("split")):
        lines.append("Orang di data uji juga ada di data latih, jadi hasil untuk orang baru belum diketahui.")
    basis = "Satu baris adalah satu orang di satu gambar. Di gerbang, keputusan diambil dari rata-rata 1 detik."
    return {**out, "ready": True, "ok_at": ok_at, "title": f"Model benar pada {right} dari {total} baris uji ({100 * right / total:.0f}%)",
            "lines": lines, "basis": basis, "weakest": weakest, "reason": reason, "classes": [view.class_label(c) for c in classes], "matrix": matrix,
            "recall": [report[c]["recall"] for c in classes], "compare": rows}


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


MAX_HOLD_S = 3  # jeda antar-prediksi lebih lama dari ini digambar sebagai celah


def class_runs(predictions, node, start):
    """Prediksi berurutan dengan kelas yang sama digabung: [(kelas, mulai, selesai)]."""
    runs = []
    for t, n, p in predictions:
        if n != node or t < start:
            continue
        if runs and t - runs[-1][2] <= MAX_HOLD_S:
            runs[-1][2] = t  # kelas sebelumnya berlaku sampai prediksi ini
            if runs[-1][0] == p["cls"]:
                continue
        runs.append([p["cls"], t, t])
    return runs



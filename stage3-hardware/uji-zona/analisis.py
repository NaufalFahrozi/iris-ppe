"""Ringkas hasil uji zona: FPS vision, latency sampai ESP32, waktu eskalasi, dan akurasi model di data uji baru.

    .venv\\Scripts\\python stage3-hardware\\uji-zona\\analisis.py            (pakai file terbaru di hasil/)
    .venv\\Scripts\\python stage3-hardware\\uji-zona\\analisis.py --stamp 20261210-1400

Masukan dari folder hasil/ (dibuat uji-zona.ps1):
- mqtt-<stamp>.jsonl  : semua pesan MQTT dengan waktu terima di laptop (mqtt_log.py)
- fitur-<stamp>.csv   : fitur per orang + label dari tombol 1-4 (run_vision --log-csv); boleh tidak ada
Keluaran: laporan-<stamp>.md di folder yang sama.

Catatan metode:
- FPS diambil dari heartbeat vision (rata-rata bergerak FPS loop deteksi, dikirim tiap 1 detik); 5 detik
  pertama setelah vision start tidak dihitung.
- Latency = waktu terima status ESP32 dikurangi waktu terima detection pertama yang membawa kelas baru, keduanya
  diukur jam laptop yang sama. Hanya transisi yang memang langsung (tanpa jeda eskalasi yang disengaja) yang dihitung:
  ke NORMAL, ke ALARM karena tanpa_apd, ke GRANTED/DENIED, dan DENIED ke IDLE. Angkanya mencakup perjalanan
  broker -> ESP32 -> broker -> laptop, jadi sedikit lebih besar dari latency aktuasi sebenarnya.
- Logger CSV hanya menulis saat tepat satu orang di frame (label berlaku untuk satu orang).
- Akurasi dihitung per baris CSV memakai model yang sama (models/ppe-clf.joblib), tanpa penghalusan 1 detik.
  Data ini tidak dipakai melatih model, jadi ini uji tambahan yang terpisah dari split test di metrics.md.
"""

import argparse
import json
import statistics as st
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "hasil"
IMMEDIATE = {"NORMAL", "GRANTED", "DENIED"}


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def fps_section(msgs):
    hb = [m for m in msgs if m["leaf"] == "heartbeat" and m["data"].get("fps")]
    # lewati 5 detik pertama tiap kali vision (re)start: FPS rata-rata bergerak masih naik dari nol
    fps, run_start, prev = [], None, None
    for m in hb:
        if prev is None or m["recv"] - prev > 5:
            run_start = m["recv"]
        if m["recv"] - run_start >= 5:
            fps.append(m["data"]["fps"])
        prev = m["recv"]
    if not fps:
        return ["Tidak ada heartbeat vision yang tercatat."]
    return [f"- Sampel heartbeat: {len(fps)} (sekitar 1 per detik, 5 detik pertama tiap start dilewati)",
            f"- FPS rata-rata {st.mean(fps):.1f}, median {st.median(fps):.1f}, "
            f"persentil 5 {pct(fps, 0.05):.1f}, minimum {min(fps):.1f}, maksimum {max(fps):.1f}"]


def latency_section(msgs, node):
    det = [m for m in msgs if m["leaf"] == f"{node}/detection" and m["data"].get("prediction")]
    stat = [m for m in msgs if m["leaf"] == f"{node}/status"]
    # awal setiap "run" kelas di detection: waktu pertama kelas baru muncul
    starts, prev = [], None
    for m in det:
        c = m["data"]["prediction"]["cls"].lower()
        if c != prev:
            starts.append((m["recv"], c))
            prev = c
    lat, prev_state = [], None
    for m in stat:
        s, c = m["data"].get("state"), (m["data"].get("cls") or "").lower()
        changed = prev_state is not None and s != prev_state
        immediate = s in IMMEDIATE or (s == "ALARM" and c == "tanpa_apd") or (s == "IDLE" and prev_state == "DENIED")
        if changed and immediate:
            cand = [t for t, k in starts if k == c and t <= m["recv"]]
            if cand:
                lat.append((m["recv"] - cand[-1]) * 1000)
        prev_state = s
    if not lat:
        return [f"Belum ada transisi langsung di node {node} yang bisa diukur."]
    ok = [x for x in lat if x < 3000]
    lines = [f"- Transisi terukur: {len(lat)} ({len(lat) - len(ok)} dibuang karena > 3 s, kemungkinan jeda lain)"]
    if ok:
        lines.append(f"- Latency median {st.median(ok):.0f} ms, persentil 90 {pct(ok, 0.9):.0f} ms, "
                     f"minimum {min(ok):.0f} ms, maksimum {max(ok):.0f} ms")
    return lines


def escalation_section(msgs, node):
    ev = [m["data"] for m in msgs if m["leaf"] == f"{node}/event"]
    if not ev:
        return [f"Tidak ada event dari node {node}."]
    lines = ["| Waktu | Event | Kelas | APD kurang | Durasi pelanggaran (s) |", "|---|---|---|---|---|"]
    for e in ev:
        t = e.get("ts")
        when = time.strftime("%H:%M:%S", time.localtime(t)) if isinstance(t, (int, float)) and t > 1e9 else "-"
        lines.append(f"| {when} | {e.get('type')} | {e.get('cls', '-')} | {'+'.join(e.get('missing', [])) or '-'} "
                     f"| {e.get('duration_s', '-')} |")
    warn = [float(e["duration_s"]) for e in ev if e.get("type") == "warning"]
    alarm = [float(e["duration_s"]) for e in ev if e.get("type") == "alarm" and e.get("cls") != "tanpa_apd"]
    lines.append("")
    if warn:
        lines.append(f"- Peringatan muncul pada durasi {', '.join(f'{x:.1f}' for x in warn)} s (target 3 s)")
    if alarm:
        lines.append(f"- Alarm eskalasi muncul pada durasi {', '.join(f'{x:.1f}' for x in alarm)} s (target 8 s)")
    return lines


def accuracy_section(csv_path: Path):
    if not csv_path.exists():
        return ["Tidak ada CSV fitur (tombol label 1-4 tidak dipakai)."]
    import joblib
    import pandas as pd
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

    df = pd.read_csv(csv_path)
    df = df[df["label"].notna() & (df["label"] != "")]
    if df.empty:
        return ["CSV ada, tapi belum ada baris berlabel."]
    bundle = joblib.load(ROOT / "models" / "ppe-clf.joblib")
    X = df[bundle["features"]].apply(pd.to_numeric, errors="coerce").fillna(-1.0)
    y = df["label"]
    pred = bundle["model"].predict(X.values)
    labels = sorted(set(y) | set(pred))
    cm = confusion_matrix(y, pred, labels=labels)
    lines = [f"- Baris berlabel: {len(df)} dari {df['segment'].nunique()} segmen; model `{bundle.get('name')}`",
             f"- Model: akurasi {accuracy_score(y, pred):.3f}, macro F1 {f1_score(y, pred, average='macro'):.3f}"]
    if "rule_cls" in df:
        rule = df["rule_cls"].fillna("")
        lines.append(f"- Aturan lama: akurasi {accuracy_score(y, rule):.3f}, "
                     f"macro F1 {f1_score(y, rule, average='macro', labels=labels):.3f}")
    lines += ["", "Confusion matrix model (baris = label benar, kolom = prediksi):", "",
              "| | " + " | ".join(labels) + " |", "|---" * (len(labels) + 1) + "|"]
    lines += [f"| {lab} | " + " | ".join(str(v) for v in row) + " |" for lab, row in zip(labels, cm)]
    lines += ["", "```", classification_report(y, pred, zero_division=0), "```"]
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stamp", default=None, help="mis. 20261210-1400; default file mqtt terbaru")
    ap.add_argument("--node", default="zoneA")
    args = ap.parse_args()
    if args.stamp is None:
        files = sorted(OUT.glob("mqtt-*.jsonl"))
        if not files:
            raise SystemExit("Belum ada file mqtt-*.jsonl di hasil/")
        args.stamp = files[-1].stem.removeprefix("mqtt-")
    msgs = load_jsonl(OUT / f"mqtt-{args.stamp}.jsonl")
    report = [f"# Hasil uji {args.node} ({args.stamp})", "",
              f"Pesan MQTT tercatat: {len(msgs)}", "",
              "## FPS server vision", "", *fps_section(msgs), "",
              f"## Latency vision ke ESP32 ({args.node})", "", *latency_section(msgs, args.node), "",
              f"## Event dan eskalasi ({args.node})", "", *escalation_section(msgs, args.node), "",
              "## Akurasi model di data uji baru", "", *accuracy_section(OUT / f"fitur-{args.stamp}.csv"), ""]
    text = "\n".join(report)
    (OUT / f"laporan-{args.stamp}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()

"""Dari mana kesalahan classifier berasal? Dasar rekomendasi rekaman data berikutnya.

    .venv\\Scripts\\python training/error_analysis.py      # kurang dari 1 menit

Memakai prediksi saat tiap segmen disisihkan (leave-one-segment-out), jadi tidak ada baris yang dinilai oleh model yang
pernah melihat segmennya. Juga merinci fold sesi/orang dan mencatat calon tambahan yang dicoba SESUDAH hasil
compare_classifiers.py terlihat. Hasil: docs/assets/classifier-stage4/errors.md dan errors.json.
"""

import argparse
import json
import sys
from pathlib import Path

import compare_classifiers as cc  # harus pertama: membatasi jumlah thread sebelum numpy dimuat
import classifier_eval as ce
import numpy as np
import pandas as pd
from train_classifier import clean, load

from features import CLASSES, MODEL_FEATURES, ppe_from_cls
from ppe_models import rule_flags

CLS = np.array(CLASSES, dtype=object)
POSTHOC = list(cc.posthoc_candidates())


def held_out(name, X, y, seg, groups) -> np.ndarray:
    p = np.zeros((len(y), 4))
    for tr, te in cc.group_folds(groups):
        p[te] = cc.proba(cc.fit_candidate(name, X[tr], y[tr], seg[tr]), X[te])
    return p


def causes(df, y) -> pd.DataFrame:
    """Per baris: apakah hasil deteksi YOLO untuk helm/rompi bertentangan dengan yang sebenarnya dipakai."""
    X = df[MODEL_FEATURES].to_numpy(dtype=float)
    hz, vz = rule_flags(X)
    worn = np.array([ppe_from_cls(c) for c in y])
    out = {}
    for item, col, zone, w in (("helm", "hel_conf", hz, worn[:, 0]), ("rompi", "vest_conf", vz, worn[:, 1])):
        seen = df[col].to_numpy() > 0
        out[f"{item} dipakai, tidak terdeteksi"] = w & ~seen
        out[f"{item} dipakai, terdeteksi di luar zona"] = w & seen & ~zone
        out[f"{item} tidak dipakai, terdeteksi di zona pakai"] = ~w & zone
    return pd.DataFrame(out)


def timeline(g: pd.DataFrame, parts: int = 20) -> str:
    """Deteksi sepanjang segmen: H = helm terlihat, V = rompi, B = dua-duanya, . = tidak ada, _ = tidak ada baris."""
    span = g["ts"].max() - g["ts"].min()
    part = ((g["ts"] - g["ts"].min()) / (span + 1e-9) * parts).astype(int).clip(0, parts - 1)
    out = ""
    for k in range(parts):
        r = g[part == k]
        h, v = (r["hel_conf"] > 0).mean() >= 0.5, (r["vest_conf"] > 0).mean() >= 0.5
        out += "_" if r.empty else "B" if h and v else "H" if h else "V" if v else "."
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data/ppe-clf/raw/sesi[12].csv")
    ap.add_argument("--out-dir", type=Path, default=ce.ROOT / "docs" / "assets" / "classifier-stage4")
    args = ap.parse_args()
    df, _ = clean(load(args.data), 0.4)
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    X = df[MODEL_FEATURES].to_numpy(dtype=float)
    y, seg = df["label"].to_numpy(dtype=object), df["segment"].to_numpy(dtype=object)
    rule = df["rule_cls"].to_numpy(dtype=object)
    take = ce.takes(df).to_numpy()
    res = {}

    # 1. Sebab kesalahan
    p_lr = held_out("lr17", X, y, seg, seg)
    lr = CLS[p_lr.argmax(1)]
    c = causes(df, y)
    conflict = c.any(axis=1).to_numpy()
    res["causes"] = {
        "rows": len(df), "rows_detection_conflict": int(conflict.sum()),
        "rule_errors": int((rule != y).sum()), "rule_errors_with_conflict": int(((rule != y) & conflict).sum()),
        "lr17_errors": int((lr != y).sum()), "lr17_errors_with_conflict": int(((lr != y) & conflict).sum()),
        "lr17_fixes_rule": int(((lr == y) & (rule != y)).sum()), "lr17_breaks_rule": int(((lr != y) & (rule == y)).sum()),
        "by_cause": {k: {"rows": int(v.sum()), "lr17_wrong": int((v & (lr != y)).sum()),
                         "segments": pd.Series(seg[v.to_numpy()]).value_counts().head(3).rename(
                             lambda s: s.replace("gate1-20261209-", "")).to_dict()} for k, v in c.items()},
    }

    # 2. Recall per kelas & salah paling berbahaya (pelanggar dianggap PATUH), setelah penghalusan live
    live = {"rule": ce.live_decisions(df), "lr17": ce.live_decisions(df, p_lr, CLASSES)}
    bad = y != "PATUH"
    res["live_loso"] = {n: {"recall": {k: round(float(np.mean(p[y == k] == k)), 3) for k in CLASSES},
                            "violator_as_patuh": round(float(np.mean(p[bad] == "PATUH")), 3),
                            "patuh_rejected": round(float(np.mean(p[~bad] != "PATUH")), 3)} for n, p in live.items()}

    # 3. Per putaran: cahaya, jarak, dan porsi benar
    res["takes"] = [{"take": int(t), "segments": int(g["segment"].nunique()),
                     "light": round(float(g["frame_brightness"].median()), 2),
                     "person_height": round(float(g["p_h"].median()), 2),
                     **{f"{n}_{k}": (round(float(np.mean(q[m & (y == k)] == k)), 2) if (m & (y == k)).any() else None)
                        for n, q in (("rule", rule), ("lr17", lr)) for k in CLASSES}}
                    for t, g in df.groupby(take) for m in [take == t]]

    # 4. Fold sesi dan orang, dirinci
    def detail(d_mask, groups, name):
        Xm, ym, sm, gm, rm = X[d_mask], y[d_mask], seg[d_mask], groups[d_mask], rule[d_mask]
        pred = CLS[held_out(name, Xm, ym, sm, gm).argmax(1)]
        return {str(k): {"train_segments": len(set(sm[gm != k])), "test_segments": len(set(sm[gm == k])),
                         "f1": round(ce.evaluate(ym[gm == k], pred[gm == k], sm[gm == k])["f1_macro"], 3),
                         "accuracy": round(float(np.mean(pred[gm == k] == ym[gm == k])), 3),
                         "rule_f1": round(ce.evaluate(ym[gm == k], rm[gm == k], sm[gm == k])["f1_macro"], 3),
                         "rule_accuracy": round(float(np.mean(rm[gm == k] == ym[gm == k])), 3)} for k in pd.unique(gm)}
    every = np.ones(len(df), dtype=bool)
    who = ce.person_of_rows(df, ce.PERSON_MAP).to_numpy(dtype=object)
    single = np.array([p != "" and "/" not in p for p in who])  # orangnya tercatat jelas
    files = df["source_file"].to_numpy(dtype=object)
    res["by_session"] = {n: detail(every, files, n) for n in ("lr17", "split_lr", "split_own_geo")}
    res["by_person"] = {n: detail(single, who, n) for n in ("lr17", "split_lr", "split_own_geo")}

    # 5. Calon tambahan setelah hasil terlihat
    res["posthoc"] = {}
    for n in ("lr17", *POSTHOC):
        r = {}
        for key, g in (("segment", seg), ("take", take), ("session", files)):
            p = held_out(n, X, y, seg, g)
            r[key] = {"frame": round(ce.evaluate(y, CLS[p.argmax(1)], seg)["f1_macro"], 3),
                      "live": round(ce.evaluate(y, ce.live_decisions(df, p, CLASSES), seg)["f1_macro"], 3)}
            if key == "segment":
                b = ce.segment_bootstrap(y, {"rule": live["rule"], n: ce.live_decisions(df, p, CLASSES)}, seg, "rule")
                r["live_diff_vs_rule"] = b[n]["diff_f1"]
        res["posthoc"][n] = r

    # 6. Tepi segmen: label ditekan sebelum APD terpasang / masih aktif waktu APD diganti?
    seg_t = df.groupby("segment").agg(session=("session", "first"), a=("ts", "min"), b=("ts", "max"),
                                      label=("label", "first")).sort_values("a")
    gap = (seg_t["a"] - seg_t["b"].shift()).where(seg_t["session"] == seg_t["session"].shift())
    res["timeline"] = [{"segment": s.replace("gate1-20261209-", ""), "label": r["label"],
                        "gap_s": None if pd.isna(gap[s]) else round(float(gap[s]), 1), "detections": timeline(df[df["segment"] == s])}
                       for s, r in seg_t.iterrows()]
    res["trim"] = {}
    for sec in (0, 3, 5):
        d = ce.trim_edges(df, sec).reset_index(drop=True)
        Xt, yt, st = d[MODEL_FEATURES].to_numpy(dtype=float), d["label"].to_numpy(dtype=object), d["segment"].to_numpy(dtype=object)
        preds = {"rule": ce.live_decisions(d)}
        for n in ("lr17", *POSTHOC):
            preds[n] = ce.live_decisions(d, held_out(n, Xt, yt, st, st), CLASSES)
        b = ce.segment_bootstrap(yt, preds, st, "rule")
        res["trim"][str(sec)] = {"rows": len(d), "segments": int(d["segment"].nunique()), "models": {
            n: {"f1": round(ce.evaluate(yt, p, st)["f1_macro"], 3), "ci": b[n]["f1_macro"], "diff": b[n].get("diff_f1"),
                "recall_apd": round(ce.evaluate(yt, p, st)["recall"]["TANPA_APD"], 3)} for n, p in preds.items()}}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "errors.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    write(args.out_dir / "errors.md", res)
    print(f"[SIMPAN] {args.out_dir / 'errors.md'}")


def write(path: Path, r: dict) -> None:
    num, c = cc.num, r["causes"]
    pct = lambda v: "-" if v is None else f"{v * 100:.0f}%"  # noqa: E731
    L = ["# Analisis kesalahan", "", "Dibuat oleh `training/error_analysis.py`. Prediksi LR Stage 3 = saat segmennya "
         "disisihkan dari data latih.", "", "## Sebab", "",
         f"- Di {c['rows_detection_conflict']} dari {c['rows']} baris, deteksi YOLO bertentangan dengan APD yang dipakai.",
         f"- Kesalahan aturan geometri: {c['rule_errors']} baris, {c['rule_errors_with_conflict']} di antaranya pada baris "
         "yang deteksinya bertentangan.",
         f"- Kesalahan LR Stage 3: {c['lr17_errors']} baris, {c['lr17_errors_with_conflict']} di antaranya pada baris "
         "yang deteksinya bertentangan.",
         f"- LR membetulkan {c['lr17_fixes_rule']} baris yang salah menurut aturan, tapi merusak {c['lr17_breaks_rule']} "
         "baris yang tadinya benar.", "", "| Sebab | Baris | LR salah | Segmen terbanyak (baris) |", "|---|---|---|---|"]
    for k, v in c["by_cause"].items():
        L.append(f"| {k} | {v['rows']} | {v['lr17_wrong']} | " + ", ".join(f"{s} ({n})" for s, n in v["segments"].items()) + " |")
    L += ["", "## Setelah penghalusan 1 s (satu segmen disisihkan)", "",
          "| Model | " + " | ".join(f"Recall {k}" for k in CLASSES) + " | Pelanggar dianggap PATUH | PATUH ditolak |",
          "|---|" + "---|" * 6]
    for n, v in r["live_loso"].items():
        L.append(f"| {'aturan geometri' if n == 'rule' else 'LR Stage 3'} | " + " | ".join(num(v["recall"][k]) for k in CLASSES)
                 + f" | {pct(v['violator_as_patuh'])} | {pct(v['patuh_rejected'])} |")
    L += ["", "## Per putaran (porsi baris benar, per frame: aturan / LR)", "",
          "| Putaran | Cahaya | Tinggi orang | " + " | ".join(CLASSES) + " |", "|---|---|---|" + "---|" * 4]
    for t in r["takes"]:
        L.append(f"| {t['take']} | {pct(t['light'])} | {pct(t['person_height'])} | "
                 + " | ".join(f"{pct(t[f'rule_{k}'])} / {pct(t[f'lr17_{k}'])}" for k in CLASSES) + " |")
    for key, title in (("by_session", "Satu sesi disisihkan"), ("by_person", "Satu orang disisihkan (15 segmen terpetakan)")):
        L += ["", f"## {title}", "", "| Model | Diuji di | Segmen latih | Segmen uji | F1 | Akurasi | F1 aturan | "
              "Akurasi aturan |", "|---|---|---|---|---|---|---|---|"]
        for n, folds in r[key].items():
            for k, v in folds.items():
                L.append(f"| `{n}` | {k} | {v['train_segments']} | {v['test_segments']} | {num(v['f1'])} | "
                         f"{num(v['accuracy'])} | {num(v['rule_f1'])} | {num(v['rule_accuracy'])} |")
    L += ["", "## Calon tambahan, dicoba sesudah hasil pertama terlihat", "",
          "| Calon | Segmen: frame / live | Putaran: frame / live | Sesi: frame / live | Selisih live vs aturan, segmen "
          "(95%) |", "|---|---|---|---|---|"]
    for n, v in r["posthoc"].items():
        L.append(f"| `{n}` | " + " | ".join(f"{num(v[k]['frame'])} / {num(v[k]['live'])}" for k in ("segment", "take", "session"))
                 + f" | {cc.ci(v['live_diff_vs_rule'])} |")
    L += ["", "## Tepi segmen", "", "Deteksi sepanjang segmen (20 bagian): H = helm terlihat, V = rompi, B = dua-duanya, "
          ". = tidak ada, _ = tidak ada baris. Jeda = detik sejak segmen sebelumnya berakhir.", "",
          "| Segmen | Label | Jeda | Deteksi |", "|---|---|---|---|"]
    for t in r["timeline"]:
        L.append(f"| {t['segment']} | {t['label']} | {'-' if t['gap_s'] is None else t['gap_s']} | `{t['detections']}` |")
    L += ["", "Kalau tepi SEMUA segmen dipotong (latih dan uji), F1 setelah penghalusan live, satu segmen disisihkan:", "",
          "| Dipotong per ujung | Baris | Model | F1 | Rentang 95% | Selisih vs aturan (95%) | Recall TANPA_APD |",
          "|---|---|---|---|---|---|---|"]
    for sec, t in r["trim"].items():
        for n, v in t["models"].items():
            L.append(f"| {sec} s | {t['rows']} | {'aturan geometri' if n == 'rule' else f'`{n}`'} | {num(v['f1'])} | "
                     f"{cc.ci(v['ci'])} | {cc.ci(v['diff']) if v['diff'] else '-'} | {num(v['recall_apd'])} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())

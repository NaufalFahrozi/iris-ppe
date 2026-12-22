"""Bandingkan calon classifier Stage 4 dengan model Stage 3 dan aturan geometri, tanpa data baru.

    .venv\\Scripts\\python training/compare_classifiers.py                      # semua calon: 7,6 menit, 4 proses CPU
    .venv\\Scripts\\python training/compare_classifiers.py --only lr17,split_lr --out-dir runs/ppe-clf/cepat
    .venv\\Scripts\\python training/compare_classifiers.py --fit blend_lr17_rule_0.3   # latih satu calon di semua data

Aturan main:
- Daftar calon di candidates() ditetapkan sebelum skornya dilihat; semua hasilnya dicatat, termasuk yang kalah.
- Calon dipilih dari F1 makro validasi silang berkelompok per segmen, hanya di data latih fold itu (nested). Skor uji
  tidak pernah dipakai memilih.
- Data uji Stage 3 (7 segmen) sudah pernah dilihat waktu Stage 3, jadi angkanya di sini bukan uji buta.
- Rentang 95% dari bootstrap per SEGMEN (training/classifier_eval.py).

Hasil: docs/assets/classifier-stage4/ (results.json, tables.md, grafik) dan model pilihan CV di models/ppe-clf-stage4.joblib.
Model bawaan pipeline (models/ppe-clf.joblib) tidak disentuh.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ.setdefault(_v, "4" if _v.startswith("LOKY") else "1")  # jangan menghabiskan semua core

import joblib  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "training"))
import classifier_eval as ce  # noqa: E402
from train_classifier import LABELS_ID, clean, load, split  # noqa: E402

from features import CLASSES, MODEL_FEATURES  # noqa: E402
from ppe_models import (HELMET_COLS, VEST_COLS, Columns, GeometryFeatures, RuleBlend, SoftmaxSVC,  # noqa: E402
                        WornItemsClassifier, _fit)

SEED = 42
STAGE3 = "lr17"


def _lr(C=1.0, pre=(), weight="balanced"):
    return make_pipeline(*pre, StandardScaler(), LogisticRegression(C=C, max_iter=3000, class_weight=weight))


def _geo(fill=False):
    return GeometryFeatures(fill_missing=fill)


def _own(C, geo=False):
    """Pasangan model helm/rompi yang hanya melihat fitur itemnya sendiri."""
    if not geo:
        return WornItemsClassifier(_lr(C, [Columns(HELMET_COLS)]), _lr(C, [Columns(VEST_COLS)]))
    n = len(MODEL_FEATURES)  # kolom tambahan GeometryFeatures: 0-3 helm/kepala, 4-6 rompi
    return WornItemsClassifier(_lr(C, [_geo(True), Columns(HELMET_COLS + [n, n + 1, n + 2, n + 3])]),
                               _lr(C, [_geo(True), Columns(VEST_COLS + [n + 4, n + 5, n + 6])]))


def candidates() -> dict:
    """nama -> (estimator, pakai bobot per segmen?, keterangan). Ditetapkan sebelum ada skor yang dilihat."""
    hgb = dict(max_depth=3, learning_rate=0.05, max_iter=150, min_samples_leaf=40, l2_regularization=1.0,
               class_weight="balanced", early_stopping=False, random_state=SEED)
    return {
        "lr17": (_lr(1.0), False, "Logistic Regression Stage 3 (C=1)"),
        "lr17_C0.01": (_lr(0.01), False, "LR, regularisasi sangat kuat"),
        "lr17_C0.1": (_lr(0.1), False, "LR, regularisasi kuat"),
        "lr17_C10": (_lr(10.0), False, "LR, regularisasi lemah"),
        "lr17_segw": (_lr(1.0, weight=None), True, "LR, tiap segmen berbobot sama"),
        "lr_geo": (_lr(1.0, [_geo()]), False, "LR + skor aturan geometri"),
        "lr_geo_C0.1": (_lr(0.1, [_geo()]), False, "LR + skor aturan, C=0,1"),
        "lr_geo_segw": (_lr(0.1, [_geo()], weight=None), True, "LR + skor aturan, C=0,1, bobot per segmen"),
        "lr_geo_fill": (_lr(0.1, [_geo(True)]), False, "LR + skor aturan, posisi kosong diisi median, C=0,1"),
        "split_lr": (WornItemsClassifier(_lr(1.0), _lr(1.0)), False, "dua LR: helm dan rompi terpisah"),
        "split_own": (_own(1.0), False, "dua LR, tiap model hanya fitur itemnya"),
        "split_own_geo": (_own(0.1, geo=True), False, "dua LR, fitur item + skor aturan, C=0,1"),
        "svm_rbf": (make_pipeline(StandardScaler(), SoftmaxSVC(1.0)), False, "SVM RBF C=1"),
        "svm_rbf_geo": (make_pipeline(_geo(True), StandardScaler(), SoftmaxSVC(0.3)), False,
                        "SVM RBF C=0,3 + skor aturan"),
        "tree": (DecisionTreeClassifier(max_depth=6, min_samples_leaf=5, class_weight="balanced", random_state=SEED),
                 False, "Decision Tree Stage 3"),
        "rf": (RandomForestClassifier(n_estimators=200, max_depth=10, min_samples_leaf=3, class_weight="balanced",
                                      random_state=SEED, n_jobs=1), False, "Random Forest Stage 3"),
        "rf_shallow_geo": (make_pipeline(_geo(), RandomForestClassifier(
            n_estimators=200, max_depth=4, min_samples_leaf=30, max_features=0.3, class_weight="balanced",
            random_state=SEED, n_jobs=1)), False, "Random Forest dangkal + skor aturan"),
        "extra_trees_geo": (make_pipeline(_geo(), ExtraTreesClassifier(
            n_estimators=200, max_depth=6, min_samples_leaf=20, class_weight="balanced", random_state=SEED,
            n_jobs=1)), False, "Extra Trees + skor aturan"),
        "hgb": (HistGradientBoostingClassifier(**hgb), False, "gradient boosting"),
        "split_hgb_geo": (WornItemsClassifier(make_pipeline(_geo(), HistGradientBoostingClassifier(**hgb)),
                                              make_pipeline(_geo(), HistGradientBoostingClassifier(**hgb))), False,
                          "gradient boosting helm dan rompi terpisah + skor aturan"),
        "blend_lr17_rule": (RuleBlend(_lr(1.0), 0.5), False, "rata-rata LR Stage 3 dan aturan geometri"),
        "blend_own_rule": (RuleBlend(_own(1.0), 0.5), False, "rata-rata split_own dan aturan geometri"),
    }


def posthoc_candidates() -> dict:
    """Ditambahkan SESUDAH hasil pertama terlihat, jadi tidak ikut diseleksi; dinilai di error_analysis.py. Alasannya:
    blend_* dengan bobot 0,5 ternyata selalu sama dengan aturan geometri per frame (kelas aturan minimal dapat 0,5)."""
    return {"blend_lr17_rule_0.3": (RuleBlend(_lr(1.0), 0.3), False, "70% LR Stage 3 + 30% aturan geometri"),
            "blend_split_lr_rule_0.3": (RuleBlend(candidates()["split_lr"][0], 0.3), False, "70% split_lr + 30% aturan")}


def segment_weights(y, seg) -> np.ndarray:
    """Tiap kelas berbobot sama, dan di dalam kelas tiap segmen berbobot sama (rata-rata bobot = 1)."""
    s = pd.DataFrame({"y": y, "seg": seg})
    w = 1.0 / (s.groupby("seg")["seg"].transform("size") * s.groupby("y")["seg"].transform("nunique"))
    return (w / w.mean()).to_numpy()


def fit_candidate(name, X, y, seg):
    from sklearn.base import clone
    est, weighted, _ = {**candidates(), **posthoc_candidates()}[name]
    return _fit(clone(est), X, y, segment_weights(y, seg) if weighted else None)


def proba(model, X) -> np.ndarray:
    """Probabilitas dengan urutan kolom CLASSES; kelas yang tidak ada di data latih bernilai 0."""
    p, cls = model.predict_proba(X), list(model.classes_)
    return np.column_stack([p[:, cls.index(c)] if c in cls else np.zeros(len(X)) for c in CLASSES])


def cv_score(name, X, y, seg, repeats: int) -> float | None:
    """F1 makro validasi silang per segmen (prediksi luar-fold digabung), rata-rata beberapa pengacakan fold."""
    n_splits = min(5, pd.DataFrame({"y": y, "s": seg}).groupby("y")["s"].nunique().min())
    if n_splits < 2:
        return None
    out = []
    for r in range(repeats):
        pred = np.empty(len(y), dtype=object)
        for tr, te in StratifiedGroupKFold(n_splits, shuffle=True, random_state=SEED + r).split(X, y, seg):
            pred[te] = fit_candidate(name, X[tr], y[tr], seg[tr]).predict(X[te])
        out.append(f1_score(y, pred, labels=CLASSES, average="macro", zero_division=0))
    return float(np.mean(out))


def _task(name, X, y, seg, tr, te, repeats):
    return cv_score(name, X[tr], y[tr], seg[tr], repeats), proba(fit_candidate(name, X[tr], y[tr], seg[tr]), X[te])


def nested(df, folds, names: list[str], jobs: int, repeats: int = 1) -> dict:
    """Untuk tiap fold luar: skor CV dalam semua calon + prediksi fold luar. Pemenang per fold = CV dalam tertinggi."""
    X = df[MODEL_FEATURES].to_numpy(dtype=float)
    y, seg = df["label"].to_numpy(dtype=object), df["segment"].to_numpy(dtype=object)
    res = joblib.Parallel(n_jobs=jobs)(joblib.delayed(_task)(n, X, y, seg, tr, te, repeats)
                                       for tr, te in folds for n in names)
    probs = {n: np.full((len(df), 4), np.nan) for n in names + ["nested"]}
    chosen, inner = [], []
    for i, (_, te) in enumerate(folds):
        block = dict(zip(names, res[i * len(names):(i + 1) * len(names)]))
        scores = {n: s for n, (s, _) in block.items()}
        # kelas dengan 1 segmen latih tidak bisa di-CV; tetap pakai model Stage 3, bukan memilih dari skor uji
        best = STAGE3 if None in scores.values() else max(scores, key=scores.get)
        chosen.append(best)
        inner.append(scores)
        for n in names:
            probs[n][te] = block[n][1]
        probs["nested"][te] = block[best][1]
    return {"probs": probs, "chosen": chosen, "inner": inner,
            "rows": np.sort(np.concatenate([te for _, te in folds]))}


def group_folds(groups) -> list[tuple[np.ndarray, np.ndarray]]:
    g = np.asarray(groups)
    return [(np.flatnonzero(g != k), np.flatnonzero(g == k)) for k in pd.unique(g)]


def summarize(df, run) -> dict:
    """Skor per frame dan setelah penghalusan live, untuk semua calon, prosedur nested, dan aturan geometri."""
    d = df.iloc[run["rows"]].reset_index(drop=True)
    y, seg = d["label"].to_numpy(dtype=object), d["segment"].to_numpy(dtype=object)
    arr = np.array(CLASSES, dtype=object)
    frame = {"rule": d["rule_cls"].to_numpy(dtype=object)}
    live = {"rule": ce.live_decisions(d)}
    for n, p in run["probs"].items():
        p = p[run["rows"]]
        frame[n] = arr[p.argmax(1)]
        live[n] = ce.live_decisions(d, p, CLASSES)
    out = {}
    for kind, preds in (("frame", frame), ("live", live)):
        vs_rule = ce.segment_bootstrap(y, preds, seg, reference="rule")
        vs_s3 = ce.segment_bootstrap(y, preds, seg, reference=STAGE3)
        out[kind] = {n: {**ce.evaluate(y, p, seg), "ci": vs_rule[n], "vs_stage3": vs_s3[n]} for n, p in preds.items()}
    return {"n_rows": len(d), "n_segments": int(d["segment"].nunique()), "chosen": run["chosen"], "inner": run["inner"],
            "scores": out, "_frame": frame, "_live": live, "_d": d}


# ---------------------------------------------------------------- kalibrasi (tidak mengubah kelas per frame)

def _logloss(p, y):
    idx = [CLASSES.index(c) for c in y]
    return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), idx], 1e-6, 1))))


def _ece(p, y, bins=10):
    conf, ok = p.max(1), np.array(CLASSES, dtype=object)[p.argmax(1)] == y
    b = np.minimum((conf * bins).astype(int), bins - 1)
    return float(sum(abs(conf[b == k].mean() - ok[b == k].mean()) * np.mean(b == k) for k in range(bins) if (b == k).any()))


def _temper(p, t):
    z = np.log(np.clip(p, 1e-9, 1)) / t
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def calibration(df, p_out) -> dict:
    """Temperature scaling untuk LR Stage 3. Suhu dicari dari prediksi luar-fold di data latih tiap fold luar."""
    X = df[MODEL_FEATURES].to_numpy(dtype=float)
    y, seg = df["label"].to_numpy(dtype=object), df["segment"].to_numpy(dtype=object)
    q, temps = np.zeros_like(p_out), []
    for tr, te in group_folds(seg):
        oof = np.zeros((len(tr), 4))
        for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(X[tr], y[tr], seg[tr]):
            oof[b] = proba(fit_candidate(STAGE3, X[tr][a], y[tr][a], seg[tr][a]), X[tr][b])
        t = minimize_scalar(lambda t: _logloss(_temper(oof, t), y[tr]), bounds=(0.2, 20), method="bounded").x
        temps.append(float(t))
        q[te] = _temper(p_out[te], t)
    return {"temperature_median": round(float(np.median(temps)), 2),
            "before": {"log_loss": round(_logloss(p_out, y), 3), "ece": round(_ece(p_out, y), 3)},
            "after": {"log_loss": round(_logloss(q, y), 3), "ece": round(_ece(q, y), 3)}}


# ---------------------------------------------------------------- keluaran

def ci(v) -> str:
    return f"{v[0]:.3f} s.d. {v[1]:.3f}".replace(".", ",").replace("s,d,", "s.d.")


def num(v) -> str:
    return "-" if v is None else f"{v:.3f}".replace(".", ",")


def score_rows(s: dict, names: list[str], label) -> list[str]:
    rows = ["| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs "
            "Stage 3 (95%) |", "|---|---|---|---|---|---|---|"]
    for n in names:
        r = s[n]
        rows.append(f"| {label(n)} | {num(r['f1_macro'])} | {ci(r['ci']['f1_macro'])} | {num(r['accuracy'])} | "
                    f"{num(r['recall']['TANPA_APD'])} | {ci(r['ci']['diff_f1']) if 'diff_f1' in r['ci'] else '-'} | "
                    f"{ci(r['vs_stage3']['diff_f1']) if 'diff_f1' in r['vs_stage3'] else '-'} |")
    return rows


def plot_forest(evals: dict, picked: str, path: Path) -> None:
    keys = [("rule", "aturan geometri", "#8a8f98"), (STAGE3, "LR Stage 3", "#2f6db5"),
            ("nested", "prosedur Stage 4", "#d9730d")]
    fig, ax = plt.subplots(figsize=(7.2, 0.95 * len(evals) + 1.3))
    for i, (_, (title, s)) in enumerate(evals.items()):
        for j, (k, _, color) in enumerate(keys):
            r = s["scores"]["frame"][k]
            y0, (lo, hi) = i + (j - 1) * 0.22, r["ci"]["f1_macro"]
            ax.plot([lo, hi], [y0, y0], color=color, lw=2, solid_capstyle="round")
            ax.plot(r["f1_macro"], y0, "o", color=color, ms=6)
            ax.text(hi + 0.012, y0, num(r["f1_macro"]), va="center", fontsize=8, color="#333")
    ax.set_yticks(range(len(evals)), [t for t, _ in evals.values()])
    ax.invert_yaxis()
    ax.set_xlim(0, 1.08)
    ax.set_xlabel("F1 makro per frame (garis = rentang 95% bootstrap per segmen)")
    ax.grid(axis="x", color="#e6e6e6")
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.legend([plt.Line2D([], [], color=c, marker="o", lw=2) for _, _, c in keys], [t for _, t, _ in keys],
              loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data/ppe-clf/raw/sesi[12].csv", help="glob CSV mentah (bawaan: data Stage 3)")
    ap.add_argument("--person-map", type=Path, default=ce.PERSON_MAP)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="", help="uji sebagian calon saja, pisahkan dengan koma (cepat)")
    ap.add_argument("--fit", default="", help="hanya latih calon ini di semua data lalu simpan ke --out-model")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "assets" / "classifier-stage4")
    ap.add_argument("--out-model", type=Path, default=ROOT / "models" / "ppe-clf-stage4.joblib")
    args = ap.parse_args()
    t0 = time.time()

    df, _ = clean(load(args.data), 0.4)
    df = df.sort_values(["ts"], kind="stable").reset_index(drop=True)
    X, y, seg = df[MODEL_FEATURES].to_numpy(dtype=float), df["label"].to_numpy(dtype=object), df["segment"].to_numpy(dtype=object)

    def save(name: str) -> None:
        args.out_model.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": fit_candidate(name, X, y, seg), "features": MODEL_FEATURES, "classes": CLASSES,
                     "name": f"stage4_{name}", "trained_at": datetime.now().isoformat(timespec="seconds"),
                     "n_train": len(df)}, args.out_model)
        print(f"[SIMPAN] {name} -> {args.out_model}")

    if args.fit:
        return save(args.fit)
    known, only = {**candidates(), **posthoc_candidates()}, [n.strip() for n in args.only.split(",") if n.strip()]
    if set(only) - set(known):
        ap.error(f"calon tidak dikenal: {sorted(set(only) - set(known))}; pilihan: {', '.join(known)}")
    names = [n for n in known if n == STAGE3 or n in only] if only else list(candidates())
    desc = {n: known[n][2] for n in names}
    evals = {}

    # 1. Split Stage 3: pilih di 21 segmen latih, uji di 7 segmen yang sudah pernah dilihat
    train, test, _ = split(clean(load(args.data), 0.4)[0], 0.2, SEED)
    both = pd.concat([train, test], ignore_index=True)
    run = nested(both, [(np.arange(len(train)), np.arange(len(train), len(both)))], names, args.jobs, repeats=5)
    which = "Data uji Stage 3" if args.data == ap.get_default("data") else "Split train_classifier.py"
    evals["stage3_split"] = (f"{which} ({test['segment'].nunique()} segmen)", summarize(both, run))
    print(f"[1/5] split Stage 3 selesai, terpilih {run['chosen'][0]} ({time.time() - t0:.0f} s)", flush=True)

    # 2-4. Nested: sisihkan satu segmen / satu putaran / satu sesi
    for i, (key, title, g) in enumerate((("segment", "Satu segmen disisihkan", df["segment"]),
                                         ("take", "Satu putaran disisihkan", ce.takes(df)),
                                         ("session", "Satu sesi disisihkan", df["session"])), start=2):
        title += f" ({g.nunique()} fold)"
        evals[key] = (title, summarize(df, nested(df, group_folds(g), names, args.jobs)))
        print(f"[{i}/5] {title} selesai ({time.time() - t0:.0f} s)", flush=True)

    # 5. Per orang, hanya segmen yang orangnya jelas tercatat
    try:
        dp = ce.require_persons(df, args.person_map, mapped_only=True)
        evals["person"] = (f"Satu orang disisihkan ({dp['segment'].nunique()} segmen)",
                           summarize(dp, nested(dp, group_folds(dp["person"]), names, args.jobs)))
        print(f"[5/5] per orang selesai ({time.time() - t0:.0f} s)", flush=True)
    except ce.PersonMapError as exc:
        print(f"[5/5] per orang dilewati: {exc}", flush=True)

    # Calon akhir: CV di seluruh 28 segmen (bukan dari skor uji mana pun)
    final_cv = dict(zip(names, joblib.Parallel(n_jobs=args.jobs)(joblib.delayed(cv_score)(n, X, y, seg, 5) for n in names)))
    picked = max(final_cv, key=final_cv.get)
    save(picked)

    seg_eval = evals["segment"][1]
    # Penghalusan lebih panjang + kalibrasi memakai prediksi luar-fold LR Stage 3
    X_df = seg_eval["_d"]
    run_lr = np.zeros((len(df), 4))
    for tr, te in group_folds(seg):
        run_lr[te] = proba(fit_candidate(STAGE3, X[tr], y[tr], seg[tr]), X[te])
    calib = calibration(df, run_lr)
    windows = {}
    for w in (1.0, 2.0, 3.0):
        preds = {"rule": ce.live_decisions(X_df, window_s=w), STAGE3: ce.live_decisions(df, run_lr, CLASSES, w)}
        windows[str(w)] = {n: round(ce.evaluate(y, p, seg)["f1_macro"], 3) for n, p in preds.items()}

    # Per segmen: porsi baris benar dan kelas salah yang paling sering
    per_seg = []
    lr_pred, rule_pred = np.array(CLASSES, dtype=object)[run_lr.argmax(1)], df["rule_cls"].to_numpy(dtype=object)
    nest_pred = seg_eval["_frame"]["nested"]
    tk = ce.takes(df)
    for s, g in df.groupby("segment", sort=False):
        i = g.index.to_numpy()
        wrong = pd.Series(lr_pred[i][lr_pred[i] != y[i]]).value_counts()
        per_seg.append({"segment": s, "take": int(tk[i[0]]), "label": y[i[0]], "rows": len(i),
                        "light": round(float(g["frame_brightness"].median()), 2),
                        "person_height": round(float(g["p_h"].median()), 2),
                        "helmet_seen": round(float((g["hel_conf"] > 0).mean()), 2),
                        "vest_seen": round(float((g["vest_conf"] > 0).mean()), 2),
                        "rule_ok": round(float(np.mean(rule_pred[i] == y[i])), 3),
                        "lr17_ok": round(float(np.mean(lr_pred[i] == y[i])), 3),
                        "nested_ok": round(float(np.mean(nest_pred[i] == y[i])), 3),
                        "lr17_top_error": wrong.index[0] if len(wrong) else ""})

    args.out_dir.mkdir(parents=True, exist_ok=True)
    minutes = round((time.time() - t0) / 60, 1)
    strip = lambda s: {k: v for k, v in s.items() if not k.startswith("_")}  # noqa: E731
    result = {"generated_at": datetime.now().isoformat(timespec="seconds"), "minutes": minutes, "jobs": args.jobs,
              "candidates": desc, "final_cv_f1": final_cv, "picked": picked,
              "evaluations": {k: {"title": t, **strip(s)} for k, (t, s) in evals.items()},
              "calibration_lr17": calib, "smoothing_window_f1": windows, "per_segment": per_seg}
    (args.out_dir / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    plot_forest(evals, picked, args.out_dir / "f1_per_evaluation.png")
    write_tables(args.out_dir / "tables.md", result)
    print(f"[SIMPAN] {args.out_dir} | terpilih {picked} | {minutes} menit")


def write_tables(path: Path, r: dict) -> None:
    main_names = {"rule": "aturan geometri", STAGE3: "LR Stage 3", "nested": "prosedur Stage 4 (nested)"}
    if len(r["candidates"]) <= 6:  # --only: tampilkan rentang tiap calon juga
        main_names |= {n: f"`{n}`" for n in r["candidates"] if n != STAGE3}
    L = ["# Tabel lengkap perbandingan classifier", "",
         f"Dibuat {r['generated_at']} oleh `training/compare_classifiers.py` ({r['minutes']} menit, {r['jobs']} proses "
         "CPU). Penjelasan dan kesimpulannya ada di [README.md](README.md).", ""]
    for key, e in r["evaluations"].items():
        L += [f"## {e['title']}", "", f"{e['n_segments']} segmen, {e['n_rows']} baris.", ""]
        for kind, t in (("frame", "Per frame"), ("live", "Setelah penghalusan 1 s seperti pipeline live")):
            L += [f"**{t}**", "", *score_rows(e["scores"][kind], list(main_names), main_names.get), ""]
        picks = pd.Series(e["chosen"]).value_counts()
        L += ["Calon yang dipilih CV dalam: " + ", ".join(f"`{n}` {c}x" for n, c in picks.items()) + ".", ""]
    L += ["## Semua calon yang dicoba", "", "F1 makro per frame. Kolom CV dalam = skor untuk memilih; kolom lain = "
          "diagnostik, tidak dipakai memilih.", ""]
    cols = [k for k in r["evaluations"]]
    L += ["| Calon | Keterangan | CV 21 segmen latih | " + " | ".join(r["evaluations"][k]["title"] for k in cols)
          + " | CV 28 segmen |", "|---|---|---|" + "---|" * (len(cols) + 1)]
    inner = r["evaluations"]["stage3_split"]["inner"][0]
    for n in sorted(r["candidates"], key=lambda n: -inner[n]):
        L.append(f"| `{n}` | {r['candidates'][n]} | {num(inner[n])} | " + " | ".join(
            num(r["evaluations"][k]["scores"]["frame"][n]["f1_macro"]) for k in cols) + f" | {num(r['final_cv_f1'][n])} |")
    L.append("| aturan geometri | pembanding, tidak dilatih | - | " + " | ".join(
        num(r["evaluations"][k]["scores"]["frame"]["rule"]["f1_macro"]) for k in cols) + " | - |")
    L += ["", "## Per segmen (prediksi saat segmen itu disisihkan)", "",
          "Terlihat = porsi baris yang item-nya terdeteksi YOLO. Benar = porsi baris dengan kelas yang tepat.", "",
          "| Segmen | Putaran | Label | Baris | Cahaya | Tinggi orang | Helm terlihat | Rompi terlihat | Benar: aturan | "
          "Benar: LR Stage 3 | Benar: nested | Salah terbanyak LR |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    pct = lambda v: f"{v * 100:.0f}%"  # noqa: E731
    for s in r["per_segment"]:
        L.append(f"| {s['segment'].replace('gate1-20261209-', '')} | {s['take']} | {s['label']} | {s['rows']} | "
                 f"{pct(s['light'])} | {pct(s['person_height'])} | {pct(s['helmet_seen'])} | {pct(s['vest_seen'])} | "
                 f"{pct(s['rule_ok'])} | {pct(s['lr17_ok'])} | {pct(s['nested_ok'])} | {s['lr17_top_error'] or '-'} |")
    c = r["calibration_lr17"]
    L += ["", "## Kalibrasi LR Stage 3 (satu segmen disisihkan)", "", "| | Log loss | ECE |", "|---|---|---|",
          f"| Asli | {num(c['before']['log_loss'])} | {num(c['before']['ece'])} |",
          f"| Temperature scaling (T median {num(c['temperature_median'])}) | {num(c['after']['log_loss'])} | "
          f"{num(c['after']['ece'])} |", "", "## Lebar jendela penghalusan (satu segmen disisihkan)", "",
          "| Jendela | Aturan geometri | LR Stage 3 |", "|---|---|---|"]
    for w, v in r["smoothing_window_f1"].items():
        L.append(f"| {w.replace('.', ',')} s | {num(v['rule'])} | {num(v[STAGE3])} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

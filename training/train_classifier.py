"""Latih & evaluasi classifier APD (scikit-learn) dari CSV rekaman tim.

Alur: kumpulkan CSV mentah -> bersihkan -> split train/test per segmen rekaman -> latih beberapa model ->
pilih model terbaik dengan cross-validation di data train -> evaluasi di data test -> simpan model + grafik.

Jalankan dari root repo:
    .venv\\Scripts\\python training/train_classifier.py
    .venv\\Scripts\\python training/train_classifier.py --data "data/ppe-clf/raw/*.csv" --test-size 0.25

Hasil:
    data/ppe-clf/dataset_clean.csv        dataset berlabel yang sudah dibersihkan (lampiran laporan)
    models/ppe-clf.joblib                 model terbaik, dipakai vision/run_vision.py
    docs/assets/classifier/               metrics.md, metrics.json, confusion matrix, feature importance, sebaran data,
                                          akurasi per tingkat cahaya kamera (accuracy_vs_brightness.png)
"""

import argparse
import glob
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,  # noqa: E402
                             confusion_matrix, f1_score, precision_score, recall_score)
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vision"))
from features import CLASSES, FEATURES, MODEL_FEATURES  # noqa: E402

MIN_SEGMENT_ROWS = 20  # segmen < 20 baris (~5 detik) = salah pencet yang langsung dikoreksi, bukan rekaman sungguhan

LABELS_ID = {"PATUH": "Patuh", "TANPA_HELM": "Tanpa Helm", "TANPA_ROMPI": "Tanpa Rompi", "TANPA_APD": "Tanpa APD"}


def load(pattern: str) -> pd.DataFrame:
    files = sorted(glob.glob(str(ROOT / pattern) if not Path(pattern).is_absolute() else pattern))
    if not files:
        sys.exit(f"Tidak ada CSV yang cocok dengan {pattern}")
    frames = []
    for f in files:
        df = pd.read_csv(f)
        df["source_file"] = Path(f).name
        frames.append(df)
    print(f"[DATA] {len(files)} file, {sum(len(d) for d in frames)} baris mentah")
    return pd.concat(frames, ignore_index=True)


def clean(df: pd.DataFrame, min_person_conf: float, drop_segments: list[str] | None = None,
          min_segment_rows: int = MIN_SEGMENT_ROWS) -> tuple[pd.DataFrame, dict]:
    """Buang baris tak berlabel/rusak/duplikat dan deteksi orang yang terlalu ragu. Kembalikan juga catatan."""
    notes = {"raw": len(df)}
    df = df[df["label"].isin(CLASSES)]
    notes["after_label_filter"] = len(df)
    # segmen yang salah label (dicatat saat sesi rekam, lihat dataset_stats.py --segments) dibuang utuh
    if drop_segments:
        unknown = sorted(set(drop_segments) - set(df["segment"]))
        if unknown:
            print(f"[DATA] PERINGATAN: segmen tidak ditemukan: {unknown}")
        df = df[~df["segment"].isin(drop_segments)]
    notes["after_drop_segments"] = len(df)
    sizes = df.groupby("segment")["segment"].transform("size")
    df = df[sizes >= min_segment_rows]
    notes["after_min_segment_rows"] = len(df)
    df = df.dropna(subset=FEATURES)
    notes["after_dropna"] = len(df)
    df = df.drop_duplicates(subset=["segment", "track_id"] + FEATURES)
    notes["after_dedup"] = len(df)
    df = df[df["p_conf"] >= min_person_conf]
    notes["after_person_conf"] = len(df)
    # orang yang terpotong tepi frame (kotak sangat kecil) tidak informatif
    df = df[(df["p_h"] >= 0.15)]
    notes["after_min_size"] = len(df)
    return df.reset_index(drop=True), notes


def split(df: pd.DataFrame, test_size: float, seed: int):
    """Split per segmen (klip rekaman), bukan per baris: baris dari klip yang sama tidak boleh ada di train & test."""
    n_splits = max(2, round(1 / test_size))
    seg_per_class = df.groupby("label")["segment"].nunique()
    if seg_per_class.min() >= n_splits:
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        tr, te = next(sgkf.split(df, df["label"].to_numpy(dtype=object), groups=df["segment"].to_numpy(dtype=object)))
        return df.iloc[tr], df.iloc[te], f"StratifiedGroupKFold per segmen ({n_splits} lipatan, 1 lipatan = test)"
    # Fallback: segmen terlalu sedikit -> tiap segmen dipotong menurut waktu (awal = train, akhir = test)
    print(f"[SPLIT] PERINGATAN: segmen per kelas minimal {seg_per_class.min()} < {n_splits}; pakai split waktu "
          "per segmen. Rekam lebih banyak segmen terpisah agar split lebih jujur.")
    tr_idx, te_idx = [], []
    for _, g in df.sort_values("ts").groupby("segment"):
        cut = int(round(len(g) * (1 - test_size)))
        tr_idx += list(g.index[:cut])
        te_idx += list(g.index[cut:])
    return df.loc[tr_idx], df.loc[te_idx], "split waktu per segmen (awal train, akhir test)"


def candidates(seed: int) -> dict:
    return {
        "decision_tree": DecisionTreeClassifier(max_depth=6, min_samples_leaf=5, class_weight="balanced",
                                                random_state=seed),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=10, min_samples_leaf=3,
                                                class_weight="balanced", random_state=seed, n_jobs=-1),
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000,
                                                                                   class_weight="balanced")),
    }


def evaluate(y_true, y_pred) -> dict:
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=CLASSES).tolist(),
        "report": classification_report(y_true, y_pred, labels=CLASSES, output_dict=True, zero_division=0),
    }


def plot_cm(cm, title: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.5, 4.8))
    ConfusionMatrixDisplay(np.array(cm), display_labels=[LABELS_ID[c] for c in CLASSES]).plot(
        ax=ax, cmap="Blues", colorbar=False, values_format="d")
    ax.set_title(title)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Label sebenarnya")
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_importance(model, path: Path) -> list:
    imp = sorted(zip(MODEL_FEATURES, model.feature_importances_), key=lambda x: x[1], reverse=True)
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.barh([f for f, _ in imp][::-1], [v for _, v in imp][::-1], color="#2f6db5")
    ax.set_title("Pentingnya fitur (Random Forest)")
    ax.set_xlabel("Gini importance")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return [(f, round(float(v), 4)) for f, v in imp]


def plot_distribution(train: pd.DataFrame, test: pd.DataFrame, path: Path) -> None:
    x = np.arange(len(CLASSES))
    a = [int((train["label"] == c).sum()) for c in CLASSES]
    b = [int((test["label"] == c).sum()) for c in CLASSES]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.bar(x - 0.2, a, 0.4, label="train", color="#2f6db5")
    ax.bar(x + 0.2, b, 0.4, label="test", color="#f0a330")
    ax.set_xticks(x, [LABELS_ID[c] for c in CLASSES])
    ax.set_ylabel("Jumlah baris")
    ax.set_title("Sebaran label dataset")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


LIGHT_NAMES = {2: ["redup", "terang"], 3: ["redup", "sedang", "terang"]}


def by_brightness(test: pd.DataFrame, pred, rule_pred=None) -> list | None:
    """Akurasi per tingkat cahaya kamera. `frame_brightness` (rata-rata kecerahan frame, 0..1) BUKAN fitur model;
    di sini hanya dipakai untuk melihat apakah model melemah saat ruangan gelap/terang. Data test dibagi tiga
    kelompok sama besar (kuantil), jadi batasnya mengikuti kondisi rekaman yang sebenarnya."""
    if "frame_brightness" not in test:
        return None
    b = pd.to_numeric(test["frame_brightness"], errors="coerce").to_numpy(dtype=float)
    ok = ~np.isnan(b)
    if ok.sum() < 30 or len(np.unique(b[ok])) < 3:
        return None
    bins = pd.qcut(b[ok], 3, duplicates="drop")
    if len(bins.categories) < 2:
        return None
    names = LIGHT_NAMES[len(bins.categories)]
    y = test["label"].to_numpy(dtype=object)[ok]
    p = np.asarray(pred, dtype=object)[ok]
    r = np.asarray(rule_pred, dtype=object)[ok] if rule_pred is not None else None
    rows = []
    for i, name in enumerate(names):
        m = np.asarray(bins.codes) == i
        if not m.any():
            continue
        row = {"group": name, "min": round(float(b[ok][m].min()), 3), "max": round(float(b[ok][m].max()), 3),
               "n": int(m.sum()), "accuracy": accuracy_score(y[m], p[m]),
               "f1_macro": f1_score(y[m], p[m], labels=CLASSES, average="macro", zero_division=0)}
        if r is not None:
            row["rule_accuracy"] = accuracy_score(y[m], r[m])
        rows.append(row)
    return rows


def plot_brightness(rows: list, model_name: str, path: Path) -> None:
    x = np.arange(len(rows))
    has_rule = "rule_accuracy" in rows[0]
    w = 0.38 if has_rule else 0.55
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.bar(x - (w / 2 if has_rule else 0), [r["accuracy"] for r in rows], w, label=model_name, color="#2f6db5")
    if has_rule:
        ax.bar(x + w / 2, [r["rule_accuracy"] for r in rows], w, label="aturan geometri", color="#f0a330")
    ax.set_xticks(x, [f"{r['group']}\n{r['min'] * 100:.0f}-{r['max'] * 100:.0f}% (n={r['n']})" for r in rows])
    ax.set_ylim(0, 1.2)
    ax.set_yticks(np.arange(0, 1.01, 0.2))
    ax.set_ylabel("Accuracy")
    ax.set_title("Akurasi per tingkat cahaya kamera (data test)")
    ax.legend(loc="upper center", ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fmt(x: float) -> str:
    return f"{x:.3f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/ppe-clf/raw/*.csv", help="glob CSV mentah (relatif root repo)")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--min-person-conf", type=float, default=0.4)
    ap.add_argument("--drop-segments", default="", help="segmen salah label yang dibuang, pisahkan dengan koma "
                    "(nama dari dataset_stats.py --segments)")
    ap.add_argument("--min-segment-rows", type=int, default=MIN_SEGMENT_ROWS,
                    help="segmen lebih pendek dari ini dianggap salah pencet dan dibuang")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-model", type=Path, default=ROOT / "models" / "ppe-clf.joblib")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "assets" / "classifier")
    ap.add_argument("--clean-csv", type=Path, default=ROOT / "data" / "ppe-clf" / "dataset_clean.csv")
    args = ap.parse_args()

    drop = [x.strip() for x in args.drop_segments.split(",") if x.strip()]
    df, notes = clean(load(args.data), args.min_person_conf, drop, args.min_segment_rows)
    counts = df["label"].value_counts().reindex(CLASSES, fill_value=0)
    print(f"[DATA] bersih: {len(df)} baris | " + ", ".join(f"{c}={n}" for c, n in counts.items()))
    if (counts == 0).any():
        sys.exit(f"[DATA] kelas tanpa data: {list(counts[counts == 0].index)}. Rekam dulu semua kelas.")
    if len(df) < 150:
        print("[DATA] PERINGATAN: kurang dari 150 baris (syarat minimum Stage 3).")
    args.clean_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.clean_csv, index=False)

    train, test, split_desc = split(df, args.test_size, args.seed)
    print(f"[SPLIT] {split_desc}: train {len(train)} baris ({train['segment'].nunique()} segmen), "
          f"test {len(test)} baris ({test['segment'].nunique()} segmen)")
    # .to_numpy(dtype=object): pandas 3 menyimpan teks sebagai array Arrow yang tidak bisa diindeks scikit-learn
    Xtr, Xte = train[MODEL_FEATURES].to_numpy(dtype=float), test[MODEL_FEATURES].to_numpy(dtype=float)
    ytr, yte = train["label"].to_numpy(dtype=object), test["label"].to_numpy(dtype=object)

    # Pemilihan model: cross-validation per segmen di data TRAIN saja (data test tidak dipakai untuk memilih)
    cv_groups = train["segment"].to_numpy(dtype=object)
    n_cv = int(min(5, train.groupby("label")["segment"].nunique().min()))
    results = {}
    for name, est in candidates(args.seed).items():
        cv = None
        if n_cv >= 2:
            cv = cross_val_score(est, Xtr, ytr, groups=cv_groups, scoring="f1_macro",
                                 cv=StratifiedGroupKFold(n_splits=n_cv, shuffle=True, random_state=args.seed))
        est.fit(Xtr, ytr)
        m = evaluate(yte, est.predict(Xte))
        m["cv_f1_macro_mean"] = float(cv.mean()) if cv is not None else None
        m["cv_f1_macro_std"] = float(cv.std()) if cv is not None else None
        results[name] = (est, m)
        print(f"[MODEL] {name:20s} CV-F1 {fmt(m['cv_f1_macro_mean']) if cv is not None else '  -  '} | test acc "
              f"{fmt(m['accuracy'])} prec {fmt(m['precision_macro'])} rec {fmt(m['recall_macro'])} "
              f"F1 {fmt(m['f1_macro'])}")

    best_name = max(results, key=lambda n: (results[n][1]["cv_f1_macro_mean"] or 0, results[n][1]["f1_macro"]))
    best, best_m = results[best_name]
    rule_pred = test["rule_cls"].to_numpy(dtype=object) if "rule_cls" in test else None
    rule = evaluate(yte, rule_pred) if rule_pred is not None else None
    print(f"[MODEL] terpilih: {best_name}")
    if rule:
        print(f"[RULE]  aturan geometri stage 2 pada data test yang sama: acc {fmt(rule['accuracy'])} "
              f"F1 {fmt(rule['f1_macro'])}")
    light = by_brightness(test, best.predict(Xte), rule_pred)
    if light:
        print("[CAHAYA] " + " | ".join(f"{r['group']} {r['min']:.2f}-{r['max']:.2f} n={r['n']} acc "
                                       f"{fmt(r['accuracy'])}" for r in light))
    else:
        print("[CAHAYA] kolom frame_brightness kosong/terlalu seragam, analisis cahaya dilewati")

    # Simpan
    args.out_model.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": best, "features": MODEL_FEATURES, "classes": CLASSES, "name": best_name,
                 "trained_at": datetime.now().isoformat(timespec="seconds"), "n_train": len(train)}, args.out_model)
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    for name, (_, m) in results.items():
        plot_cm(m["confusion_matrix"], f"Confusion matrix: {name}", out / f"confusion_matrix_{name}.png")
    shutil.copy(out / f"confusion_matrix_{best_name}.png", out / "confusion_matrix.png")  # model terpilih
    if rule:
        plot_cm(rule["confusion_matrix"], "Confusion matrix: aturan geometri (stage 2)", out / "confusion_matrix_rule.png")
    importance = plot_importance(results["random_forest"][0], out / "feature_importance.png")
    plot_distribution(train, test, out / "label_distribution.png")
    if light:
        plot_brightness(light, best_name, out / "accuracy_vs_brightness.png")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data_pattern": args.data, "cleaning": notes, "split": split_desc,
        "rows": {"clean": len(df), "train": len(train), "test": len(test)},
        "segments": {"train": int(train["segment"].nunique()), "test": int(test["segment"].nunique())},
        "label_counts": {"train": train["label"].value_counts().to_dict(), "test": test["label"].value_counts().to_dict()},
        "selected_model": best_name,
        "models": {n: {k: v for k, v in m.items()} for n, (_, m) in results.items()},
        "rule_baseline": rule, "feature_importance_rf": importance, "accuracy_by_brightness": light,
    }
    (out / "metrics.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown(out / "metrics.md", summary, results, best_name, rule, light)
    print(f"[SIMPAN] model -> {args.out_model}\n[SIMPAN] metrik & grafik -> {out}\n[SIMPAN] dataset bersih -> "
          f"{args.clean_csv}")


def write_markdown(path: Path, s: dict, results: dict, best: str, rule: dict | None,
                   light: list | None = None) -> None:
    lines = [
        "# Hasil training classifier APD (scikit-learn)", "",
        f"Dibuat {s['generated_at']} oleh `training/train_classifier.py`.", "",
        "## Dataset", "",
        f"- Baris mentah {s['cleaning']['raw']}, setelah dibersihkan **{s['rows']['clean']}** "
        f"(tanpa label/rusak/duplikat dibuang, segmen salah label & segmen < {MIN_SEGMENT_ROWS} baris dibuang, "
        "deteksi orang conf < batas dan orang terpotong dibuang).",
        f"- Split: {s['split']}. Train {s['rows']['train']} baris ({s['segments']['train']} segmen), "
        f"test {s['rows']['test']} baris ({s['segments']['test']} segmen).", "",
        "| Kelas | Train | Test |", "|---|---|---|",
    ]
    for c in CLASSES:
        lines.append(f"| {LABELS_ID[c]} | {s['label_counts']['train'].get(c, 0)} | {s['label_counts']['test'].get(c, 0)} |")
    lines += ["", "## Perbandingan model (data test)", "",
              "| Model | CV F1 (train) | Accuracy | Precision | Recall | F1 |", "|---|---|---|---|---|---|"]
    rows = [(n, m) for n, (_, m) in results.items()]
    if rule:
        rows.append(("aturan geometri stage 2 (pembanding)", {**rule, "cv_f1_macro_mean": None}))
    for n, m in rows:
        cv = fmt(m["cv_f1_macro_mean"]) if m.get("cv_f1_macro_mean") is not None else "-"
        name = f"**{n}** (dipakai)" if n == best else n
        lines.append(f"| {name} | {cv} | {fmt(m['accuracy'])} | {fmt(m['precision_macro'])} | "
                     f"{fmt(m['recall_macro'])} | {fmt(m['f1_macro'])} |")
    lines += ["", "Precision/recall/F1 = rata-rata makro 4 kelas. Model dipilih dari CV F1 di data train, "
              "bukan dari skor test.", "", f"## Per kelas ({best})", "",
              "| Kelas | Precision | Recall | F1 | Support |", "|---|---|---|---|---|"]
    rep = results[best][1]["report"]
    for c in CLASSES:
        r = rep[c]
        lines.append(f"| {LABELS_ID[c]} | {fmt(r['precision'])} | {fmt(r['recall'])} | {fmt(r['f1-score'])} | "
                     f"{int(r['support'])} |")
    if light:
        lines += ["", "## Akurasi vs cahaya kamera", "",
                  "Cahaya diukur dari gambar kamera itu sendiri (rata-rata kecerahan frame, 0-100%), bukan dari "
                  "sensor tambahan. Data test dibagi tiga kelompok sama besar menurut kecerahannya.", "",
                  "| Cahaya | Rentang | Baris | Accuracy | F1 | Accuracy aturan |", "|---|---|---|---|---|---|"]
        for r in light:
            ra = fmt(r["rule_accuracy"]) if "rule_accuracy" in r else "-"
            lines.append(f"| {r['group']} | {r['min'] * 100:.0f}-{r['max'] * 100:.0f}% | {r['n']} | "
                         f"{fmt(r['accuracy'])} | {fmt(r['f1_macro'])} | {ra} |")
        lines += ["", "![Akurasi vs cahaya](accuracy_vs_brightness.png)"]
    lines += ["", "![Confusion matrix](confusion_matrix.png)", "",
              "![Pentingnya fitur](feature_importance.png)", "", "![Sebaran label](label_distribution.png)", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

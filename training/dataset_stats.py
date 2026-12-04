"""Cek cepat dataset classifier saat sesi rekam: jumlah baris & segmen per kelas, plus kelas yang masih kurang.

Jalankan dari root repo (boleh di terminal kedua, sambil merekam):
    .venv\\Scripts\\python training/dataset_stats.py
"""

import argparse
import glob
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vision"))
from features import CLASSES  # noqa: E402

MIN_SEGMENTS = 5  # agar split train/test per segmen bisa dipakai (lihat train_classifier.py)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/ppe-clf/raw/*.csv")
    ap.add_argument("--target-rows", type=int, default=300, help="target baris per kelas")
    args = ap.parse_args()

    files = sorted(glob.glob(str(ROOT / args.data)))
    if not files:
        sys.exit(f"Belum ada CSV di {args.data}")
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    df = df[df["label"].isin(CLASSES)]
    print(f"{len(files)} file, {len(df)} baris berlabel\n")
    print(f"{'Kelas':12s} {'Baris':>6s} {'Segmen':>7s}  Status")
    todo = []
    for c in CLASSES:
        part = df[df["label"] == c]
        rows, segs = len(part), part["segment"].nunique()
        need = []
        if segs < MIN_SEGMENTS:
            need.append(f"kurang {MIN_SEGMENTS - segs} segmen")
        if rows < args.target_rows:
            need.append(f"kurang {args.target_rows - rows} baris")
        print(f"{c:12s} {rows:6d} {segs:7d}  {'OK' if not need else ', '.join(need)}")
        if need:
            todo.append(c)
    print()
    if "frame_brightness" in df:
        b = pd.to_numeric(df["frame_brightness"], errors="coerce").dropna()
        if len(b):
            print(f"Cahaya kamera: {b.min() * 100:.0f}-{b.max() * 100:.0f}% (median {b.median() * 100:.0f}%). "
                  "Rekam juga di sudut yang lebih redup/terang kalau rentangnya sempit.\n")
    if len(df) < 150:
        print("Total masih di bawah 150 baris (minimum Stage 3).")
    print("Semua kelas aman, lanjut training." if not todo else f"Rekam lagi: {', '.join(todo)}")


if __name__ == "__main__":
    main()

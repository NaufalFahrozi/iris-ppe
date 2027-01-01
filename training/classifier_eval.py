"""Alat evaluasi classifier APD: pemetaan orang, fold per kelompok, bootstrap per segmen, dan simulasi pipeline live.

Dipakai train_classifier.py (opsi --holdout-person dan --leave-one-out) serta compare_classifiers.py.

Baris dalam satu segmen rekaman berurutan waktu dan hampir sama, jadi satuan sampelnya adalah segmen, bukan baris.
Karena itu fold selalu dibagi per kelompok dan confidence interval dihitung dengan resampling SEGMEN.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vision"))
from compliance import TrackState  # noqa: E402
from features import CLASSES, cls_from_ppe, ppe_from_cls  # noqa: E402
from ppe_classifier import ProbSmoother  # noqa: E402

PERSON_MAP = ROOT / "data" / "ppe-clf" / "segment_person.csv"


class PersonMapError(ValueError):
    """Pemetaan segmen -> orang tidak lengkap atau tidak sah."""


# ---------------------------------------------------------------- orang

def load_person_map(path: Path) -> dict[str, str]:
    """CSV berkolom segment,person[,evidence]. person kosong = belum diketahui sama sekali; "A/B" = salah satu dari A
    atau B, tapi tidak jelas yang mana (boleh jadi training set kalau yang diuji bukan A maupun B)."""
    if not Path(path).exists():
        raise PersonMapError(f"file pemetaan orang tidak ada: {path}")
    m = pd.read_csv(path, dtype=str, keep_default_na=False)
    if not {"segment", "person"} <= set(m.columns):
        raise PersonMapError(f"{path} harus punya kolom segment dan person")
    m["segment"], m["person"] = m["segment"].str.strip(), m["person"].str.strip()
    dup = sorted(m.loc[m["segment"].duplicated(), "segment"].unique())
    if dup:
        raise PersonMapError(f"segmen tercatat dua kali di {path}: {dup}")
    return {s: p for s, p in zip(m["segment"], m["person"]) if p}


def person_of_rows(df: pd.DataFrame, map_path: Path) -> pd.Series:
    """Kode orang per baris: kolom `person` dari perekam kalau ada, sisanya dari file pemetaan. "" = belum diketahui."""
    who = pd.Series("", index=df.index, dtype=object)
    if "person" in df:
        who = df["person"].map(lambda v: "" if pd.isna(v) else str(v).strip())
    if (who == "").any():
        mapping = load_person_map(map_path)
        from_map = df["segment"].map(lambda s: mapping.get(s, ""))
        clash = df.loc[(who != "") & (from_map != "") & (who != from_map), "segment"].unique()
        if len(clash):
            raise PersonMapError(f"kolom person di CSV berbeda dengan file pemetaan: {sorted(clash)}")
        who = who.where(who != "", from_map)
    mixed = who.groupby(df["segment"]).nunique()
    if (mixed > 1).any():
        raise PersonMapError(f"satu segmen berisi lebih dari satu orang: {sorted(mixed[mixed > 1].index)}")
    return who


def require_persons(df: pd.DataFrame, map_path: Path, mapped_only: bool, tested: list[str] | None = None) -> pd.DataFrame:
    """Tambahkan kolom `person` yang lengkap. `tested` = orang yang akan jadi test set (None = semua bergiliran).
    Menolak kalau ada segmen yang mungkin milik orang yang diuji tapi tidak jelas, kecuali mapped_only: segmen itu
    dibuang seluruhnya, dari training set juga, supaya orang yang diuji tidak bocor ke training set."""
    df = df.assign(person=person_of_rows(df, map_path))
    unclear = df["person"].map(lambda p: p == "" or ("/" in p and (tested is None or bool(set(p.split("/")) & set(tested)))))
    unknown = sorted(df.loc[unclear, "segment"].unique())
    if unknown and not mapped_only:
        raise PersonMapError(
            f"{len(unknown)} dari {df['segment'].nunique()} segmen belum jelas orangnya: {', '.join(unknown)}.\n"
            f"Isi kolom person di {map_path} (tanyakan ke yang direkam, jangan menebak dari angka), atau pakai "
            "--mapped-only untuk menguji segmen yang sudah jelas saja.")
    df = df[~unclear].reset_index(drop=True)
    if df["person"].nunique() < 2:
        raise PersonMapError(f"butuh minimal 2 orang yang sudah dipetakan, baru ada {df['person'].nunique()}")
    return df


def takes(df: pd.DataFrame) -> pd.Series:
    """Nomor putaran rekaman. Tiap putaran direkam satu orang di satu posisi, urut label 1-2-3-4, jadi putaran baru
    dimulai setiap kali label kembali ke PATUH (atau ganti sesi)."""
    seg = df.groupby("segment").agg(session=("session", "first"), t=("ts", "min"), label=("label", "first"))
    seg = seg.sort_values("t")
    new = (seg["label"] == "PATUH") | (seg["session"] != seg["session"].shift())
    return df["segment"].map(new.cumsum())


def trim_edges(df: pd.DataFrame, seconds: float) -> pd.DataFrame:
    """Buang `seconds` detik pertama dan terakhir tiap segmen (saat APD mungkin masih dipasang/dilepas)."""
    t = df.groupby("segment")["ts"]
    keep = (df["ts"] - t.transform("min") >= seconds) & (t.transform("max") - df["ts"] >= seconds)
    return df[keep] if seconds > 0 else df


# ---------------------------------------------------------------- metrik + bootstrap

def segment_confusions(y, pred, seg) -> tuple[np.ndarray, np.ndarray]:
    """(kelas tiap segmen, jumlah prediksi per kelas tiap segmen). Satu segmen selalu punya satu label."""
    y, pred, seg = (np.asarray(a, dtype=object) for a in (y, pred, seg))
    names = sorted(set(seg))
    lab = np.array([CLASSES.index(y[seg == s][0]) for s in names])
    cnt = np.array([[np.sum(pred[seg == s] == c) for c in CLASSES] for s in names], dtype=float)
    return lab, cnt


def scores_from_cm(cm: np.ndarray) -> dict[str, np.ndarray]:
    """cm (..., 4, 4), baris = label sebenarnya. Definisi sama dengan scikit-learn (macro, zero_division=0)."""
    tp = np.diagonal(cm, axis1=-2, axis2=-1)
    true, pred = cm.sum(-1), cm.sum(-2)
    with np.errstate(invalid="ignore", divide="ignore"):
        f1 = np.where(true + pred > 0, 2 * tp / (true + pred), 0.0)
        rec = np.where(true > 0, tp / true, 0.0)
        acc = tp.sum(-1) / cm.sum((-1, -2))
    return {"accuracy": acc, "f1_macro": f1.mean(-1), "recall": rec, "f1": f1}


def evaluate(y, pred, seg) -> dict:
    lab, cnt = segment_confusions(y, pred, seg)
    cm = np.zeros((4, 4))
    np.add.at(cm, lab, cnt)
    s = scores_from_cm(cm)
    return {"accuracy": float(s["accuracy"]), "f1_macro": float(s["f1_macro"]),
            "segment_accuracy": float(np.mean([c[k] / c.sum() for k, c in zip(lab, cnt)])),
            "recall": dict(zip(CLASSES, s["recall"].round(4).tolist())), "confusion_matrix": cm.astype(int).tolist()}


def segment_bootstrap(y, preds: dict[str, np.ndarray], seg, reference: str | None = None, n: int = 4000,
                      seed: int = 0) -> dict[str, dict]:
    """Confidence interval 95% F1 macro & akurasi dengan resampling segmen (di dalam kelasnya masing-masing, supaya keempat
    kelas selalu ada). `reference`: selisih berpasangan terhadap prediksi ini, memakai resample segmen yang sama."""
    rng = np.random.default_rng(seed)
    first = next(iter(preds.values()))
    lab, _ = segment_confusions(y, first, seg)
    draws = {k: rng.integers(0, np.sum(lab == k), size=(n, np.sum(lab == k))) for k in sorted(set(lab))}
    boot = {}
    for name, p in preds.items():
        _, cnt = segment_confusions(y, p, seg)
        cm = np.zeros((n, 4, 4))
        for k, idx in draws.items():
            cm[:, k] = cnt[lab == k][idx].sum(1)
        boot[name] = scores_from_cm(cm)
    out = {}
    for name in preds:
        out[name] = {m: np.percentile(boot[name][m], [2.5, 97.5]).round(3).tolist() for m in ("f1_macro", "accuracy")}
        if reference and name != reference:
            d = boot[name]["f1_macro"] - boot[reference]["f1_macro"]
            out[name]["diff_f1"] = np.percentile(d, [2.5, 97.5]).round(3).tolist()
            out[name]["p_better"] = round(float(np.mean(d > 0)), 3)
    return out


# ---------------------------------------------------------------- simulasi keputusan live

def live_decisions(df: pd.DataFrame, probs: np.ndarray | None = None, classes: list[str] | None = None,
                   window_s: float = 1.0) -> np.ndarray:
    """Kelas akhir setelah smoothing yang sama dengan run_vision.py: rata-rata probabilitas per track dalam
    `window_s`, lalu voting helm/rompi dalam `window_s`. probs None = aturan geometri (kolom rule_cls, hanya voting).

    Batas simulasi: CSV hanya 4 baris/detik (live sekitar 20 FPS), pewarisan state antar-track ID tidak ditiru, dan
    label tidak pernah berganti di tengah segmen sehingga keterlambatan akibat smoothing tidak ikut terukur."""
    out = np.empty(len(df), dtype=object)
    pos = pd.Series(np.arange(len(df)), index=df.index)
    for _, g in df.groupby("segment"):
        smoother, states = ProbSmoother(window_s=window_s), {}
        for idx in g.sort_values("ts", kind="stable").index:
            i, tid, now = pos[idx], int(df.at[idx, "track_id"]), float(df.at[idx, "ts"])
            if probs is None:
                cls = df.at[idx, "rule_cls"]
            else:
                pr = smoother.update(tid, dict(zip(classes, probs[i])), now)
                cls = max(pr, key=pr.get)
            st = states.setdefault(tid, TrackState()).update(*ppe_from_cls(cls), now, window_s=window_s)
            out[i] = cls_from_ppe(st["helmet"], st["vest"])
    return out

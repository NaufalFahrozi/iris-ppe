"""Uji opsi per orang di train_classifier.py dan alat classifier_eval.py dengan data sintetis (bukan rekaman tim).

Jalankan: .venv\\Scripts\\python training/test_person_split.py
"""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import classifier_eval as ce
import train_classifier as tc
from features import CLASSES, FEATURES, ppe_from_cls
from ppe_classifier import DatasetLogger


def synthetic(persons: list[str], takes_each: int = 2, rows: int = 25, seed: int = 0) -> pd.DataFrame:
    """Rekaman buatan: tiap orang `takes_each` putaran x 4 kelas. Kolom sama dengan DatasetLogger."""
    rng, out, n = np.random.default_rng(seed), [], 0
    for t in range(takes_each):
        for p in persons:
            for label in CLASSES:
                n += 1
                h, v = ppe_from_cls(label)
                for i in range(rows):
                    r = dict.fromkeys(FEATURES, 0.5) | {
                        "p_conf": 0.9, "p_h": 0.8, "brightness": rng.uniform(), "hel_conf": 0.6 * h, "vest_conf": 0.7 * v,
                        "hel_top": 0.0 if h else -1.0, "vest_cy": 0.4 if v else -1.0}
                    r = {k: x + rng.normal(0, 0.02) if k not in ("p_conf", "p_h") else x for k, x in r.items()}
                    out.append({"ts": n * 100 + i * 0.25, "session": "s", "segment": f"s-{n:02d}", "node": "gate1",
                                "track_id": 1, "label": label, "rule_cls": label, "person_count": 1, **r,
                                "frame_brightness": rng.uniform(0.1, 0.6), "person": p})
    return pd.DataFrame(out)[DatasetLogger.COLUMNS]


def run(d: Path, *args) -> str:
    """Jalankan train_classifier.main() dengan keluaran di folder sementara. Kembalikan pesan kalau skrip menolak jalan."""
    argv = ["train_classifier.py", "--data", str(d / "*.csv"), "--out-dir", str(d / "out"), "--out-model",
            str(d / "m.joblib"), "--clean-csv", str(d / "clean" / "c.csv"), *args]
    with patch.object(sys, "argv", argv):
        try:
            tc.main()
        except SystemExit as exc:
            return str(exc)
    return ""


def test_refuses_without_person_information():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        synthetic(["A", "B"]).drop(columns="person").to_csv(d / "lama.csv", index=False)
        msg = run(d, "--holdout-person", "B", "--person-map", str(d / "tidak_ada.csv"))
        assert "berkas pemetaan orang tidak ada" in msg, msg
        (d / "peta").mkdir()
        half = d / "peta" / "peta.csv"
        half.write_text("segment,person,evidence\ns-01,A,x\ns-02,,belum jelas\n", encoding="utf-8")
        msg = run(d, "--leave-one-out", "person", "--person-map", str(half))
        assert "belum jelas orangnya" in msg and "s-02" in msg and "s-01" not in msg, msg
        assert not (d / "m.joblib").exists() and not (d / "out").exists()


def test_holdout_person_from_csv_column():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        synthetic(["A", "B", "C"]).to_csv(d / "baru.csv", index=False)
        assert run(d, "--holdout-person", "C", "--person-map", str(d / "tidak_ada.csv")) == ""  # peta tidak dibutuhkan
        m = json.loads((d / "out" / "metrics.json").read_text(encoding="utf-8"))
        assert m["segments"] == {"train": 16, "test": 8} and m["split"] == "per orang: uji C, latih A+B"
        assert "Rentang ketidakpastian" in (d / "out" / "metrics.md").read_text(encoding="utf-8")
        assert "tidak ada rekaman" in run(d, "--holdout-person", "Z")


def test_map_and_column_can_be_mixed():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        df = synthetic(["A", "B"])
        old, new = df[df["person"] == "A"].drop(columns="person"), df[df["person"] == "B"]
        old.to_csv(d / "lama.csv", index=False)
        new.to_csv(d / "baru.csv", index=False)
        (d / "peta").mkdir()
        m = d / "peta" / "peta.csv"
        segs = sorted(old["segment"].unique())
        m.write_text("segment,person\n" + "".join(f"{s},A\n" for s in segs[:-1]), encoding="utf-8")
        assert segs[-1] in run(d, "--leave-one-out", "person", "--person-map", str(m))
        assert run(d, "--leave-one-out", "person", "--person-map", str(m), "--mapped-only") == ""
        r = json.loads((d / "out" / "leave_one_person_out.json").read_text(encoding="utf-8"))
        assert r["folds"] == 2 and r["segments"] == 15  # 1 segmen tanpa keterangan dibuang
        clash = m.read_text(encoding="utf-8") + f"{new['segment'].iloc[0]},A\n{segs[-1]},A\n"
        m.write_text(clash, encoding="utf-8")
        assert "berbeda dengan berkas pemetaan" in run(d, "--leave-one-out", "person", "--person-map", str(m))


def test_either_or_segments_train_only_when_neither_is_tested():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        df = synthetic(["A", "B", "C"])
        old = df["person"] != "C"
        df[old].drop(columns="person").to_csv(d / "lama.csv", index=False)
        df[~old].to_csv(d / "baru.csv", index=False)
        (d / "peta").mkdir()
        m = d / "peta" / "peta.csv"
        m.write_text("segment,person\n" + "".join(  # putaran kedua: salah satu dari A atau B
            f"{s},{'A/B' if g['ts'].min() > 1200 else g['person'].iloc[0]}\n" for s, g in df[old].groupby("segment")),
            encoding="utf-8")
        assert run(d, "--holdout-person", "C", "--person-map", str(m)) == ""
        assert json.loads((d / "out" / "metrics.json").read_text(encoding="utf-8"))["segments"] == {"train": 16, "test": 8}
        assert "belum jelas orangnya" in run(d, "--holdout-person", "B", "--person-map", str(m))
        assert run(d, "--holdout-person", "B", "--person-map", str(m), "--mapped-only") == ""
        assert json.loads((d / "out" / "metrics.json").read_text(encoding="utf-8"))["segments"] == {"train": 12, "test": 4}


def test_no_person_in_both_train_and_test():
    df = synthetic(["A", "B", "C"])
    train, test, _ = tc.split_by_person(df, ["B"])
    assert set(test["person"]) == {"B"} and set(train["person"]) == {"A", "C"} and len(train) + len(test) == len(df)


def test_default_outputs_of_special_runs_do_not_touch_pipeline_files():
    df = synthetic(["A", "B"])
    seen = {}
    with tempfile.TemporaryDirectory() as t:
        df.to_csv(Path(t) / "x.csv", index=False)
        with patch.object(tc, "ROOT", Path(t)), patch.object(
                tc, "leave_one_out", lambda d, g, s, out: seen.update(out=out)), patch.object(
                sys, "argv", ["x", "--data", str(Path(t) / "x.csv"), "--leave-one-out", "segment"]):
            tc.main()
        assert seen["out"] == Path(t) / "runs" / "ppe-clf" / "leave-one-segment-out"
        assert not (Path(t) / "models").exists() and not (Path(t) / "data").exists()


def test_metrics_match_sklearn_and_bootstrap_is_per_segment():
    from sklearn.metrics import accuracy_score, f1_score
    df = synthetic(["A", "B"])
    y, seg = df["label"].to_numpy(dtype=object), df["segment"].to_numpy(dtype=object)
    p = y.copy()
    p[seg == "s-04"] = "PATUH"  # satu dari 4 segmen TANPA_APD salah total
    m = ce.evaluate(y, p, seg)
    assert abs(m["f1_macro"] - f1_score(y, p, average="macro")) < 1e-12
    assert abs(m["accuracy"] - accuracy_score(y, p)) < 1e-12
    b = ce.segment_bootstrap(y, {"ref": y, "p": p}, seg, reference="ref")
    lo, hi = b["p"]["accuracy"]
    assert lo <= 0.875 and hi == 1.0  # tarikan bisa berisi 0 atau >= 2 kali segmen yang salah
    assert b["ref"]["accuracy"] == [1.0, 1.0] and b["p"]["diff_f1"][1] <= 0


def test_takes_start_at_patuh():
    df = synthetic(["A", "B"])
    t = ce.takes(df)
    assert t.nunique() == 4 and (df.groupby(t)["label"].nunique() == 4).all() and (df.groupby(t)["person"].nunique() == 1).all()


def test_live_decisions_vote_out_single_flicker():
    df = synthetic(["A"], takes_each=1)
    df["rule_cls"] = df["label"].astype(object)
    df.loc[df.index[10], "rule_cls"] = "TANPA_APD"  # satu baris berkedip di segmen PATUH
    assert (ce.live_decisions(df) == df["label"].to_numpy(dtype=object)).all()


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

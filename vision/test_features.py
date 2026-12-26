"""Uji fitur classifier, logger dataset, dan prediksi node dengan kotak buatan.

Jalankan: .venv\\Scripts\\python vision/test_features.py   (atau pytest vision/)
"""

import csv
import tempfile
from pathlib import Path

import numpy as np

from compliance import Box
from features import (FEATURES, MISSING_VALUE, DarkGuard, cls_from_ppe, frame_brightness, helmet_is_bright, person_features, ppe_from_cls)
from ppe_classifier import DatasetLogger, ProbSmoother, node_prediction

W, H = 640, 480
PERSON_A = Box(100, 100, 200, 400, 0.9)
PERSON_B = Box(300, 100, 400, 400, 0.8)
HELMET_ON_A = Box(130, 90, 170, 130, 0.7)
VEST_ON_A = Box(110, 180, 190, 300, 0.6)


def test_class_mapping_roundtrip():
    for h in (True, False):
        for v in (True, False):
            assert ppe_from_cls(cls_from_ppe(h, v)) == (h, v)


def test_features_complete_and_relative():
    [f] = person_features([PERSON_A], [HELMET_ON_A], [VEST_ON_A], [], W, H)
    assert set(f) == set(FEATURES)
    assert f["hel_conf"] == 0.7 and f["vest_conf"] == 0.6
    assert -0.1 < f["hel_top"] < 0.0  # helm sedikit di atas kotak orang
    assert 0.3 < f["vest_cy"] < 0.5
    assert f["brightness"] == MISSING_VALUE  # tanpa citra


def test_missing_items_get_sentinel():
    [f] = person_features([PERSON_A], [], [], [], W, H)
    assert f["hel_conf"] == 0.0 and f["hel_top"] == MISSING_VALUE and f["hel_n"] == 0
    assert f["vest_conf"] == 0.0 and f["vest_cy"] == MISSING_VALUE


def test_item_goes_to_one_person_only():
    fa, fb = person_features([PERSON_A, PERSON_B], [HELMET_ON_A], [], [], W, H)
    assert fa["hel_n"] == 1 and fb["hel_n"] == 0


def test_brightness_from_gray_image():
    import numpy as np
    gray = np.full((H, W), 128, dtype=np.uint8)
    [f] = person_features([PERSON_A], [], [], [], W, H, gray=gray)
    assert abs(f["brightness"] - 128 / 255) < 1e-3


def test_frame_brightness_is_whole_frame_not_a_feature():
    import numpy as np
    gray = np.zeros((H, W), dtype=np.uint8)
    gray[:, : W // 2] = 255  # separuh frame putih
    assert abs(frame_brightness(gray) - 0.5) < 1e-3
    assert frame_brightness(None) is None
    assert "frame_brightness" not in FEATURES  # kondisi cahaya dicatat, bukan input model


def test_dark_guard_holds_and_can_be_switched_off():
    g = DarkGuard(0.08)
    assert g.update(0.05, 0.0), "gambar pertama gelap: langsung ditahan"
    assert g.update(0.09, 1.0) and g.update(0.09, 9.0), "sedikit di atas batas belum cukup terang"
    assert g.update(0.12, 10.0) and not g.update(0.12, 11.0), "terang harus bertahan 1 detik"
    assert not g.update(0.02, 12.0) and not g.update(0.12, 12.5) and not g.update(0.02, 13.4), "gelap sekejap tidak dihitung"
    assert g.update(0.02, 14.4)
    assert not any(DarkGuard(0).update(0.0, t) for t in range(5)), "0 = mati"


def test_logger_writes_only_with_label_and_one_person():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.csv"
        [f] = person_features([PERSON_A], [HELMET_ON_A], [VEST_ON_A], [], W, H)
        lg = DatasetLogger(path, "s1", "gate1", None, rate_hz=100)
        assert lg.log(1.0, [(1, f, True, True)], 0.4) == 0  # jeda
        lg.set_label("PATUH")
        assert lg.log(1.1, [(1, f, True, True)], 0.4) == 1
        assert lg.log(1.2, [(1, f, True, True), (2, f, True, True)], 0.4) == 0  # 2 orang dilewati
        lg.set_label("TANPA_HELM")
        assert lg.log(1.3, [(1, f, True, True)]) == 1  # tanpa citra: kolom cahaya kosong
        lg.close()
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert [r["label"] for r in rows] == ["PATUH", "TANPA_HELM"]
    assert rows[0]["segment"] != rows[1]["segment"]
    assert rows[0]["rule_cls"] == "PATUH" and rows[0]["frame_brightness"] == "0.4"
    assert rows[1]["frame_brightness"] == ""


def test_logger_records_person_and_pauses_on_switch():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.csv"
        [f] = person_features([PERSON_A], [], [], [], W, H)
        lg = DatasetLogger(path, "s1", "gate1", "PATUH", rate_hz=100)
        lg.set_persons(["C", " D"])
        assert lg.log(1.0, [(1, f, True, True)]) == 1
        lg.next_person()
        assert lg.person == "D" and lg.log(1.1, [(1, f, True, True)]) == 0  # jeda sampai label ditekan lagi
        lg.set_label("PATUH")
        assert lg.log(1.2, [(1, f, True, True)]) == 1
        lg.close()
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert [r["person"] for r in rows] == ["C", "D"]
    assert rows[0]["segment"] != rows[1]["segment"]


def test_logger_keeps_columns_of_old_csv():
    old = [c for c in DatasetLogger.COLUMNS if c != "person"]
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "lama.csv"
        path.write_text(",".join(old) + "\n", encoding="utf-8")
        [f] = person_features([PERSON_A], [], [], [], W, H)
        lg = DatasetLogger(path, "s1", "gate1", "PATUH", rate_hz=100)
        lg.log(1.0, [(1, f, True, True)], 0.4)
        lg.close()
        rows = list(csv.reader(open(path, encoding="utf-8")))
        assert len(rows) == 2 and len(rows[1]) == len(old) and rows[1][-1] == "0.4"
        try:
            lg = DatasetLogger(path, "s2", "gate1", None)
            try:
                lg.set_persons(["C"])
            finally:
                lg.close()
            raise AssertionError("harus menolak berkas lama tanpa kolom person")
        except SystemExit as exc:
            assert "berkas baru" in str(exc)


def test_frames_saved_only_while_labelled():
    image = np.zeros((48, 64, 3), np.uint8)
    with tempfile.TemporaryDirectory() as d:
        lg = DatasetLogger(Path(d) / "x.csv", "s1", "gate1", None, frames_dir=Path(d) / "foto")
        lg.save_frame(1.0, image)  # jeda: tidak ada yang disimpan
        assert not (Path(d) / "foto").exists()
        lg.set_persons(["C"])
        lg.set_label("PATUH")
        for t in (2.0, 2.5, 3.1):  # maks. 1 per detik
            lg.save_frame(t, image)
        lg.close()
        names = sorted(p.name for p in (Path(d) / "foto").iterdir())
        assert names == ["C_PATUH_s1-01_2000.jpg", "C_PATUH_s1-01_3100.jpg"], names


def test_dark_hair_is_not_a_helmet():
    gray = np.full((100, 100), 120, np.uint8)
    gray[10:30, 10:40] = 40    # rambut gelap
    gray[10:30, 60:90] = 200   # helm putih
    hair, helmet = Box(10, 10, 40, 30), Box(60, 10, 90, 30)
    assert not helmet_is_bright(gray, hair, 0.7) and helmet_is_bright(gray, helmet, 0.7)
    assert helmet_is_bright(gray, hair, 0), "0 mematikan pengaman, untuk helm gelap"
    assert helmet_is_bright(gray, Box(200, 200, 210, 210), 0.7), "kotak di luar gambar tidak dinilai"


def test_prob_smoother_averages_window():
    s = ProbSmoother(window_s=1.0)
    s.update(1, {"PATUH": 1.0, "TANPA_HELM": 0.0}, 0.0)
    r = s.update(1, {"PATUH": 0.0, "TANPA_HELM": 1.0}, 0.5)
    assert r == {"PATUH": 0.5, "TANPA_HELM": 0.5}
    r = s.update(1, {"PATUH": 0.0, "TANPA_HELM": 1.0}, 1.6)  # sampel t=0 dan t=0.5 sudah keluar jendela
    assert r["TANPA_HELM"] == 1.0


def test_node_prediction_picks_worst():
    assert node_prediction([], "rf")["cls"] == "KOSONG"
    people = [{"cls": "PATUH", "conf": 0.9, "violation_s": 0},
              {"cls": "TANPA_ROMPI", "conf": 0.8, "violation_s": 2},
              {"cls": "TANPA_HELM", "conf": 0.7, "violation_s": 1}]
    p = node_prediction(people, "rf")
    assert p["cls"] == "TANPA_HELM" and p["conf"] == 0.7 and p["model"] == "rf"


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

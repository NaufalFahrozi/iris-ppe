"""Tes rekaman yang dipandu: .venv\\Scripts\\python vision\\test_record_plan.py"""

import csv
import tempfile
from pathlib import Path

import numpy as np

from features import CLASSES, person_features
from ppe_classifier import DatasetLogger
from compliance import Box
from record_plan import BRIGHT, COUNTDOWN_S, DIM, RECORD_S, RecordPlan

IMAGE = np.zeros((480, 640, 3), np.uint8)
PERSON = [(1, person_features([Box(200, 60, 360, 470)], [], [], [], 640, 480)[0], False, False)]


def make(d, persons=("C", "D"), start=1):
    logger = DatasetLogger(Path(d) / "x.csv", "s1", "gate1", None, frames_dir=Path(d) / "foto")
    logger.set_persons(",".join(persons).split(","))
    return RecordPlan(logger.persons, logger, start, sound=lambda high: None), logger


def run(plan, logger, now, seconds):
    end = now + seconds
    while now < end:
        plan.step(now)
        logger.log(now, PERSON, 0.4)
        logger.save_frame(now, IMAGE)
        now += 0.1
    return now


def test_whole_session_writes_the_right_labels():
    with tempfile.TemporaryDirectory() as d:
        plan, logger = make(d)
        now, steps = 1000.0, list(plan.items)
        while not plan.done:
            plan.key(ord(" "), now)
            now = run(plan, logger, now, COUNTDOWN_S + RECORD_S + 2)
        logger.close()
        rows = list(csv.DictReader(open(Path(d) / "x.csv", encoding="utf-8")))
        got = {(r["segment"], r["person"], r["label"]) for r in rows}
        want = {(f"s1-{i:02d}", person, s.label) for i, (_, person, s) in enumerate(steps, 1) if not s.photo_only}
        assert got == want
        each = [sum(r["segment"] == seg for r in rows) for seg, _, _ in want]
        assert min(each) >= 40 and max(each) <= 62, (min(each), max(each))  # 15 detik, maks. 4 baris per detik
        photos = [f.name for f in (Path(d) / "foto").iterdir()]
        assert sum("_HELM_MOTOR_" in n for n in photos) >= 4 * 14 and any("_TOPI_" in n for n in photos)


def test_waiting_and_countdown_record_nothing():
    with tempfile.TemporaryDirectory() as d:
        plan, logger = make(d)
        now = run(plan, logger, 0.0, 10)
        plan.key(ord(" "), now)
        run(plan, logger, now, COUNTDOWN_S - 0.2)
        assert logger.rows == 0 and logger.frames == 0
        logger.close()


def test_cancel_repeats_the_same_step():
    with tempfile.TemporaryDirectory() as d:
        plan, logger = make(d)
        plan.key(ord(" "), 0.0)
        now = run(plan, logger, 0.0, COUNTDOWN_S + 2)
        assert logger.label == "PATUH"
        plan.key(ord(" "), now)
        assert logger.label is None and plan.at == 0
        rows = logger.rows
        run(plan, logger, now, 5)
        assert logger.rows == rows
        logger.close()


def test_skip_back_and_resume():
    with tempfile.TemporaryDirectory() as d:
        plan, logger = make(d, start=9)
        assert plan.at == 8 and plan.items[8][1] == "D"
        plan.key(ord("b"), 0.0)
        plan.key(ord("n"), 0.0)
        plan.key(ord("n"), 0.0)
        assert plan.at == 9
        plan.at = 0
        plan.key(ord("b"), 0.0)
        assert plan.at == 0
        logger.close()


def test_every_round_has_every_class_and_text_fits():
    for steps in (BRIGHT, DIM):
        assert {s.label for s in steps if not s.photo_only} == set(CLASSES)
        assert not any(s.label in CLASSES for s in steps if s.photo_only)
    import cv2
    with tempfile.TemporaryDirectory() as d:
        plan, logger = make(d, ("C", "D", "E", "F"))
        for plan.at in range(len(plan.items)):
            for plan.began in (None, 0.0):
                for now in (1.0, 10.0):
                    for text in plan.lines(now):
                        assert text.isascii() and cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1, 2)[0][0] < 1080, text
        logger.close()


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

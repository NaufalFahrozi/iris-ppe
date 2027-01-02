"""Tes aturan pembeda helm proyek dan helm motor, tanpa PyTorch: nilainya diberikan langsung.

Jalankan: .venv\\Scripts\\python vision\\test_helmet_type.py
"""

import numpy as np

from compliance import Box
from helmet_type import EVERY_S, WINDOW_S, HelmetType, _prepare, crop_head

FRAME = np.zeros((480, 640, 3), np.uint8)
LEFT, RIGHT = Box(50, 80, 200, 470), Box(400, 80, 550, 470)
HAT_L, HAT_R = Box(95, 70, 155, 120, 0.8), Box(445, 70, 505, 120, 0.8)


class Fake(HelmetType):
    """`value` menggantikan CLIP; `asked` menghitung berapa kali ia dipanggil."""

    def __init__(self, value):
        super().__init__(file=None)
        self.value, self.asked = value, 0

    def scores(self, crops):
        self.asked += len(crops)
        return [self.value(c) if callable(self.value) else self.value for c in crops]


def test_hard_hat_is_kept_and_motorcycle_helmet_is_dropped():
    assert Fake(0.95).keep(FRAME, [(1, LEFT)], [HAT_L], 0.0) == ([HAT_L], [])
    assert Fake(0.05).keep(FRAME, [(1, LEFT)], [HAT_L], 0.0) == ([], [HAT_L])


def test_each_person_is_judged_alone():
    frame = FRAME.copy()
    frame[:, 320:] = 255  # orang kanan memakai helm proyek
    kind = Fake(lambda crop: 0.9 if crop.mean() > 100 else 0.1)
    assert kind.keep(frame, [(1, LEFT), (2, RIGHT)], [HAT_L, HAT_R], 0.0) == ([HAT_R], [HAT_L])


def test_one_bad_frame_does_not_flip_the_decision():
    kind = Fake(0.95)
    for i in range(5):
        kind.keep(FRAME, [(1, LEFT)], [HAT_L], i * 0.2)
    kind.value = 0.0
    assert kind.keep(FRAME, [(1, LEFT)], [HAT_L], 1.0)[0] == [HAT_L]


def test_decision_follows_within_the_window():
    kind, t = Fake(0.95), 0.0
    while t < 2:
        kind.keep(FRAME, [(1, LEFT)], [HAT_L], t)
        t += 0.05
    kind.value, start = 0.05, t
    while kind.keep(FRAME, [(1, LEFT)], [HAT_L], t)[0]:
        t += 0.05
    assert t - start <= WINDOW_S


def test_new_helmet_after_a_gap_starts_fresh():
    kind = Fake(0.95)
    for i in range(6):
        kind.keep(FRAME, [(1, LEFT)], [HAT_L], i * 0.2)
    kind.keep(FRAME, [(1, LEFT)], [], 2.5)  # helm dilepas
    kind.value = 0.05
    assert kind.keep(FRAME, [(1, LEFT)], [HAT_L], 2.6)[0] == []


def test_same_person_is_not_scored_every_frame():
    kind = Fake(0.95)
    for i in range(30):  # 1 detik di 30 FPS
        kind.keep(FRAME, [(1, LEFT)], [HAT_L], i / 30)
    assert kind.asked <= 1 / EVERY_S + 1, kind.asked


def test_helmet_without_a_person_is_left_alone():
    assert Fake(0.0).keep(FRAME, [], [HAT_L], 0.0) == ([HAT_L], [])
    assert Fake(0.0).keep(FRAME, [(1, RIGHT)], [HAT_L], 0.0) == ([HAT_L], [])


def test_crop_at_the_edge_and_odd_sizes():
    assert crop_head(FRAME, Box(0, 0, 40, 30)).size
    assert crop_head(FRAME, Box(620, 460, 640, 480)).size
    for h, w in ((9, 200), (300, 40), (224, 224), (500, 499)):
        assert _prepare(np.zeros((h, w, 3), np.uint8)).shape == (3, 224, 224)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

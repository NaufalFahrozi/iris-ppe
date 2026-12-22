"""Uji estimator calon Stage 4 (vision/ppe_models.py) dengan kotak dan angka buatan.

Jalankan: .venv\\Scripts\\python vision/test_ppe_models.py   (atau pytest vision/)
"""

import numpy as np
from sklearn.linear_model import LogisticRegression

from compliance import Box, assign_ppe
from features import CLASSES, MODEL_FEATURES, person_features
from ppe_models import GeometryFeatures, RuleBlend, WornItemsClassifier, rule_flags


def _boxes(rng):
    p = Box(200, 100, 300, 400, 0.9)
    item = lambda w, h: Box(x := rng.uniform(150, 330), y := rng.uniform(60, 400), x + w, y + h, rng.uniform(0.3, 0.9))  # noqa: E731
    return p, [item(40, 40)] if rng.random() < 0.7 else [], [item(80, 110)] if rng.random() < 0.7 else []


def _samples(n=400):
    rng = np.random.default_rng(0)
    X, flags = [], []
    for _ in range(n):
        p, hel, vest = _boxes(rng)
        [f] = person_features([p], hel, vest, [], 640, 480)
        X.append([f[k] for k in MODEL_FEATURES])
        flags.append((assign_ppe([p], hel, vest)[0], f))
    return np.array(X), flags


def test_rule_flags_match_compliance():
    X, flags = _samples()
    h, v = rule_flags(X)
    for i, (r, f) in enumerate(flags):
        # item yang porsinya < 30% di dalam kotak orang tidak dihitung sebagai milik orang itu oleh features.py
        assert h[i] == (r["helmet"] and f["hel_n"] > 0) and v[i] == (r["vest"] and f["vest_n"] > 0)


def test_worn_items_probabilities():
    X, _ = _samples()
    y = np.array(CLASSES, dtype=object)[np.arange(len(X)) % 4]
    m = WornItemsClassifier(LogisticRegression(max_iter=500), LogisticRegression(max_iter=500)).fit(X, y)
    p = m.predict_proba(X)
    assert p.shape == (len(X), 4) and np.allclose(p.sum(1), 1)
    helmet = p[:, [list(m.classes_).index(c) for c in ("PATUH", "TANPA_ROMPI")]].sum(1)
    assert np.allclose(helmet, m.helmet_.predict_proba(X)[:, 1])


def test_half_weight_blend_always_follows_rule():
    X, _ = _samples()
    y = np.array(CLASSES, dtype=object)[np.arange(len(X)) % 4]
    h, v = rule_flags(X)
    rule = np.where(h & v, "PATUH", np.where(v, "TANPA_HELM", np.where(h, "TANPA_ROMPI", "TANPA_APD")))
    base = LogisticRegression(max_iter=500)
    assert (RuleBlend(base, 0.5).fit(X, y).predict(X) == rule).all()
    assert (RuleBlend(base, 0.0).fit(X, y).predict(X) == base.fit(X, y).predict(X)).all()


def test_missing_positions_filled_with_training_median():
    X, _ = _samples()
    Z = GeometryFeatures(fill_missing=True).fit(X).transform(X)
    c = MODEL_FEATURES.index("hel_top")
    missing = X[:, c] == -1
    assert missing.any() and np.allclose(Z[missing, c], np.median(X[~missing, c])) and Z.shape[1] == len(MODEL_FEATURES) + 7


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

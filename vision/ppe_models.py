"""Estimator tambahan untuk calon classifier Stage 4 (dilatih training/compare_classifiers.py).

Ditaruh di vision/ supaya bundle joblib yang memakainya bisa dibuka run_vision.py. Semua estimator menerima 17 kolom
MODEL_FEATURES dengan urutan aslinya, jadi antarmukanya sama dengan model Stage 3 (predict_proba + classes_).
"""

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin, clone
from sklearn.svm import SVC

from compliance import HELMET_TOP_ZONE, TORSO_ZONE
from features import MISSING_VALUE, MODEL_FEATURES, cls_from_ppe, ppe_from_cls

COL = {f: i for i, f in enumerate(MODEL_FEATURES)}
HELMET_COLS = [i for f, i in COL.items() if f.startswith(("hel_", "head_"))]
VEST_COLS = [i for f, i in COL.items() if f.startswith("vest_")]
POSITION_COLS = [i for f, i in COL.items() if not f.endswith(("_conf", "_n", "_iou"))]  # -1 kalau tidak terdeteksi
MAX_DX = 0.6  # sama dengan compliance._inside_zone: setengah lebar orang + margin 0,1


def _zone(X, item: str, pos: str, zone: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
    """(di dalam zona aturan geometri?, jarak ke batas zona; negatif = di luar atau tidak terdeteksi)"""
    seen = X[:, COL[f"{item}_conf"]] > 0
    y, dx = X[:, COL[pos]], X[:, COL[f"{item}_dx"]]
    margin = np.minimum(np.minimum(y - zone[0], zone[1] - y), MAX_DX - dx)
    margin = np.where(seen, np.clip(margin, -0.5, 0.5), -0.5)
    return margin >= 0, margin


def rule_flags(X) -> tuple[np.ndarray, np.ndarray]:
    """(helm, rompi) menurut aturan geometri Stage 2, dihitung dari fitur item terbaik tiap orang."""
    X = np.asarray(X, dtype=float)
    return _zone(X, "hel", "hel_top", HELMET_TOP_ZONE)[0], _zone(X, "vest", "vest_cy", TORSO_ZONE)[0]


class GeometryFeatures(TransformerMixin, BaseEstimator):
    """17 fitur + skor aturan geometri: helm/rompi terlihat, di dalam zona, jarak ke batas zona, kepala tanpa helm.

    fill_missing: posisi item yang tidak terdeteksi (-1) diganti median training set, karena untuk model linear angka -1
    terbaca sebagai "sangat tinggi", bukan "tidak ada"."""

    def __init__(self, fill_missing: bool = False):
        self.fill_missing = fill_missing

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.median_ = np.zeros(X.shape[1])
        for c in POSITION_COLS:
            seen = X[X[:, c] != MISSING_VALUE, c]
            self.median_[c] = np.median(seen) if len(seen) else 0.0
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        hz, hm = _zone(X, "hel", "hel_top", HELMET_TOP_ZONE)
        vz, vm = _zone(X, "vest", "vest_cy", TORSO_ZONE)
        bare = X[:, COL["head_conf"]] * (1 - X[:, COL["head_hel_iou"]])
        extra = np.column_stack([X[:, COL["hel_conf"]] > 0, hz, hm, bare, X[:, COL["vest_conf"]] > 0, vz, vm])
        if self.fill_missing:
            X = X.copy()
            for c in POSITION_COLS:
                X[X[:, c] == MISSING_VALUE, c] = self.median_[c]
        return np.hstack([X, extra.astype(float)])


class Columns(TransformerMixin, BaseEstimator):
    """Ambil sebagian kolom (berdasarkan nomor)."""

    def __init__(self, cols):
        self.cols = cols

    def fit(self, X, y=None):
        self.n_features_in_ = np.asarray(X).shape[1]
        return self

    def transform(self, X):
        return np.asarray(X, dtype=float)[:, self.cols]


class WornItemsClassifier(ClassifierMixin, BaseEstimator):
    """Dua model biner (helm dipakai? rompi dipakai?) yang digabung jadi 4 kelas: P(kelas) = P(helm) x P(rompi).

    Tiap model biner belajar dari semua segmen, jadi TANPA_APD ikut terbantu data TANPA_HELM dan TANPA_ROMPI."""

    def __init__(self, helmet, vest):
        self.helmet, self.vest = helmet, vest

    def fit(self, X, y, sample_weight=None):
        worn = np.array([ppe_from_cls(c) for c in y])
        self.classes_ = np.array(sorted({cls_from_ppe(h, v) for h in (True, False) for v in (True, False)}), dtype=object)
        self.helmet_ = _fit(clone(self.helmet), X, worn[:, 0], sample_weight)
        self.vest_ = _fit(clone(self.vest), X, worn[:, 1], sample_weight)
        self.n_features_in_ = np.asarray(X).shape[1]
        return self

    def predict_proba(self, X):
        h, v = self.helmet_.predict_proba(X)[:, 1], self.vest_.predict_proba(X)[:, 1]
        cols = []
        for c in self.classes_:
            hw, vw = ppe_from_cls(c)
            cols.append((h if hw else 1 - h) * (v if vw else 1 - v))
        return np.column_stack(cols)

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(1)]


class RuleBlend(ClassifierMixin, BaseEstimator):
    """Rata-rata berbobot antara probabilitas model dan keputusan aturan geometri (0/1)."""

    def __init__(self, base, rule_weight: float = 0.5):
        self.base, self.rule_weight = base, rule_weight

    def fit(self, X, y, sample_weight=None):
        self.base_ = _fit(clone(self.base), X, y, sample_weight)
        self.classes_ = self.base_.classes_
        self.n_features_in_ = np.asarray(X).shape[1]
        return self

    def predict_proba(self, X):
        h, v = rule_flags(X)
        rule = np.array([cls_from_ppe(a, b) for a, b in zip(h, v)], dtype=object)
        onehot = (rule[:, None] == np.asarray(self.classes_, dtype=object)[None, :]).astype(float)
        return (1 - self.rule_weight) * self.base_.predict_proba(X) + self.rule_weight * onehot

    def predict(self, X):
        return np.asarray(self.classes_)[self.predict_proba(X).argmax(1)]


class SoftmaxSVC(ClassifierMixin, BaseEstimator):
    """SVM RBF; skor satu-lawan-semua dijadikan bobot 0..1 dengan softmax (bukan probabilitas terkalibrasi)."""

    def __init__(self, C: float = 1.0):
        self.C = C

    def fit(self, X, y, sample_weight=None):
        self.svc_ = SVC(C=self.C, class_weight="balanced", decision_function_shape="ovr").fit(X, y, sample_weight)
        self.classes_ = self.svc_.classes_
        return self

    def predict_proba(self, X):
        z = self.svc_.decision_function(X)
        z = np.column_stack([-z, z]) if z.ndim == 1 else z
        e = np.exp(z - z.max(1, keepdims=True))
        return e / e.sum(1, keepdims=True)

    def predict(self, X):
        return np.asarray(self.classes_)[self.predict_proba(X).argmax(1)]


def _fit(est, X, y, sample_weight=None):
    """fit dengan sample_weight, juga untuk Pipeline (bobot diteruskan ke langkah terakhir)."""
    if sample_weight is None:
        return est.fit(X, y)
    if hasattr(est, "steps"):
        return est.fit(X, y, **{f"{est.steps[-1][0]}__sample_weight": sample_weight})
    return est.fit(X, y, sample_weight=sample_weight)

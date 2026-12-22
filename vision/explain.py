"""Penjelasan keputusan classifier APD: fitur mana yang mendorong kelas terpilih, dalam satuan logit.

Berlaku untuk pipeline linear yang dipakai sekarang (StandardScaler + LogisticRegression). Untuk kelas k:

    logit_k = intersep_k + jumlah( koefisien_kj * z_j )        z_j = (nilai_j - rata-rata latih_j) / simpangan latih_j

Logit satu kelas baru berarti kalau dibandingkan dengan kelas lain, jadi pembandingnya adalah rata-rata keempat kelas:

    kontribusi_j = (koefisien_kj - rata-rata koefisien_j antar kelas) * z_j

Positif = mendukung kelas k dibanding rata-rata kelas; nol = nilainya sama dengan rata-rata data latih atau fitur itu
tidak membedakan kelas. Jumlah semua kontribusi + intersep (juga dikurangi rata-ratanya) = logit_k - rata-rata logit,
dan softmax dari angka itu sama dengan predict_proba. Ini menjelaskan cara model menghitung, bukan sebab-akibat.

Dikirim run_vision.py ke topic <prefix>/<node>/explain (docs/design.md bagian 5), maks. 2 Hz.
"""

import numpy as np

import iris_mqtt
from features import CLASSES, MISSING_VALUE, SEVERITY

TOP_N = 5
MAX_HZ = 2.0

LABELS = {
    "hel_conf": "keyakinan helm", "hel_top": "posisi atas helm", "hel_cy": "posisi tengah helm",
    "hel_dx": "geser helm ke samping", "hel_w": "lebar helm", "hel_ioa": "helm di area badan", "hel_n": "jumlah helm",
    "vest_conf": "keyakinan rompi", "vest_cy": "posisi rompi", "vest_dx": "geser rompi ke samping",
    "vest_w": "lebar rompi", "vest_h": "tinggi rompi", "vest_ioa": "rompi di area badan", "vest_n": "jumlah rompi",
    "head_conf": "keyakinan kepala", "head_top": "posisi kepala", "head_hel_iou": "helm menutupi kepala",
}


class LinearExplainer:
    """Kontribusi fitur untuk Pipeline(StandardScaler, LogisticRegression). ValueError kalau modelnya bukan itu."""

    def __init__(self, model, features: list[str]):
        from sklearn.linear_model import LogisticRegression  # impor di sini agar mode rule tidak butuh scikit-learn
        from sklearn.preprocessing import StandardScaler
        steps = [s for _, s in getattr(model, "steps", [])]
        if len(steps) != 2 or not isinstance(steps[0], StandardScaler) or not isinstance(steps[1], LogisticRegression):
            raise ValueError("model bukan StandardScaler + LogisticRegression")
        scaler, lr = steps
        if len(lr.classes_) < 3 or lr.coef_.shape != (len(lr.classes_), len(features)):
            raise ValueError(f"bentuk koefisien {lr.coef_.shape} tidak cocok dengan {len(features)} fitur")
        self.features, self.classes = list(features), list(lr.classes_)
        self.mean = scaler.mean_ if scaler.with_mean else np.zeros(len(features))
        self.scale = scaler.scale_ if scaler.with_std else np.ones(len(features))
        self.coef = lr.coef_ - lr.coef_.mean(axis=0)
        self.intercept = lr.intercept_ - lr.intercept_.mean()

    def values(self, row: dict) -> np.ndarray:
        """Urutan dan nilai pengganti sama dengan PpeClassifier.predict_proba."""
        return np.array([MISSING_VALUE if row.get(f) is None else float(row[f]) for f in self.features])

    def contributions(self, row: dict, cls: str) -> tuple[np.ndarray, float]:
        """(kontribusi per fitur, intersep) untuk kelas `cls`; jumlahnya = logit kelas itu - rata-rata logit."""
        k = self.classes.index(cls)
        return self.coef[k] * (self.values(row) - self.mean) / self.scale, float(self.intercept[k])

    def top(self, row: dict, cls: str, n: int = TOP_N) -> list[dict]:
        contrib, _ = self.contributions(row, cls)
        order = np.argsort(-np.abs(contrib), kind="stable")[:n]
        x = self.values(row)
        return [{"feature": self.features[j], "label": LABELS.get(self.features[j], self.features[j]),
                 "value": round(float(x[j]), 4), "contrib": round(float(contrib[j]), 3)} for j in order]


class ExplainPublisher:
    """Mengirim penjelasan untuk orang paling menentukan di node. Tidak pernah melempar error ke loop vision."""

    def __init__(self, clf, node: str, max_hz: float = MAX_HZ):
        self.node, self.topic, self.period = node, iris_mqtt.topic(node, "explain"), 1 / max_hz
        self.last, self.failed, self.explainer = float("-inf"), False, None
        if clf is None:
            return
        try:
            self.explainer = LinearExplainer(clf.model, clf.features)
        except Exception as exc:  # model lain tetap boleh dipakai pipeline, hanya tanpa penjelasan
            print(f"[EXPLAIN] nonaktif: {exc}", flush=True)

    def payload(self, now: float, persons, feats, states, inside) -> dict | None:
        """persons/feats/states/inside = daftar sejajar milik run_vision.py. None kalau tidak ada yang dijelaskan."""
        rows = [(tid, f, st) for (tid, _), f, st, ok in zip(persons, feats, states, inside)
                if ok and st["confirmed"] and st.get("probs")]
        if not rows:
            return None
        # urutan prioritas sama dengan ppe_classifier.node_prediction, jadi cls di sini = prediction.cls
        tid, f, st = max(rows, key=lambda r: (SEVERITY.get(r[2]["cls"], 3), r[2]["violation_s"]))
        return {"ts": round(now, 3), "node": self.node, "track": tid, "cls": st["cls"],
                "p": {c: st["probs"][c] for c in CLASSES if c in st["probs"]}, "top": self.explainer.top(f, st["cls"])}

    def step(self, client, now: float, persons, feats, states, inside) -> bool:
        """Panggil tiap frame; mengirim paling sering `max_hz`. True kalau ada yang dikirim."""
        if client is None or self.explainer is None or now - self.last < self.period:
            return False
        try:
            data = self.payload(now, persons, feats, states, inside)
            if data is None:
                return False
            self.last = now
            iris_mqtt.publish_json(client, self.topic, data)
            return True
        except Exception as exc:
            self.last = now
            if not self.failed:
                print(f"[EXPLAIN] gagal, vision tetap jalan: {exc!r}", flush=True)
            self.failed = True
            return False

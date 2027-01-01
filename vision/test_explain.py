"""Uji penjelasan keputusan classifier (vision/explain.py) dengan model kecil buatan, tanpa broker dan kamera.

Jalankan: .venv\\Scripts\\python vision/test_explain.py   (atau pytest vision/)
"""

import json
from types import SimpleNamespace

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import iris_mqtt
from explain import ITEMS, ExplainPublisher, LinearExplainer
from features import CLASSES, MODEL_FEATURES
from ppe_classifier import DEFAULT_MODEL, PpeClassifier, node_prediction


def _data(n=240, seed=0):
    rng = np.random.default_rng(seed)
    y = np.array(CLASSES, dtype=object)[np.arange(n) % 4]
    X = rng.normal(size=(n, len(MODEL_FEATURES))) * rng.uniform(0.1, 5, len(MODEL_FEATURES)) + rng.normal(size=17)
    X[:, 0] += 3 * np.isin(y, ["PATUH", "TANPA_ROMPI"])  # hel_conf
    X[:, 7] += 3 * np.isin(y, ["PATUH", "TANPA_HELM"])  # vest_conf
    return X, y


X, Y = _data()
MODEL = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")).fit(X, Y)
CLF = SimpleNamespace(model=MODEL, features=MODEL_FEATURES)


def _row(x):
    return dict(zip(MODEL_FEATURES, map(float, x)))


def _check_sums(model, features, rows):
    ex = LinearExplainer(model, features)
    for x in rows:
        logit = model.decision_function([x])[0]
        row = dict(zip(features, map(float, x)))
        total = []
        for k, c in enumerate(ex.classes):
            contrib, intercept = ex.contributions(row, c)
            total.append(contrib.sum() + intercept)
            assert abs(total[-1] - (logit[k] - logit.mean())) < 1e-8
        p = np.exp(total) / np.exp(total).sum()
        assert np.allclose(p, model.predict_proba([x])[0], atol=1e-9)


def test_contributions_plus_intercept_equal_model_logit():
    _check_sums(MODEL, MODEL_FEATURES, X[:40])


def test_same_check_on_stage3_model_if_present():
    if not DEFAULT_MODEL.exists():
        print("  (models/ppe-clf.joblib tidak ada, bagian ini dilewati)")
        return
    clf = PpeClassifier(DEFAULT_MODEL)
    _check_sums(clf.model, clf.features, np.random.default_rng(1).uniform(-1, 1, (40, len(clf.features))))


def test_reasons_are_summed_per_item():
    ex = LinearExplainer(MODEL, MODEL_FEATURES)
    assert all(f.split("_")[0] in ITEMS for f in MODEL_FEATURES), "tiap fitur harus masuk ke salah satu benda"
    for x in X[:40]:
        row, logit = _row(x), dict(zip(MODEL.classes_, MODEL.decision_function([x])[0]))
        for cls in CLASSES:
            top = ex.top(row, cls)
            size = [abs(t["contrib"]) for t in top]
            assert {t["feature"] for t in top} == set(ITEMS) and size == sorted(size, reverse=True)
            base = ex.contributions(row, "PATUH")[1] if cls != "PATUH" else 0.0
            want = logit[cls] - (logit["PATUH"] if cls != "PATUH" else np.mean(list(logit.values())))
            assert abs(sum(t["contrib"] for t in top) + ex.contributions(row, cls)[1] - base - want) < 0.005


def test_missing_item_is_the_main_reason():
    """Model buatan ini belajar dari confidence helm dan rompi, jadi yang hilang harus disebut lebih dulu."""
    ex = LinearExplainer(MODEL, MODEL_FEATURES)
    for item, cls in (("hel", "TANPA_HELM"), ("vest", "TANPA_ROMPI")):
        row = dict(zip(MODEL_FEATURES, map(float, ex.mean)))
        row[f"{item}_conf"] -= 2 * float(ex.scale[MODEL_FEATURES.index(f"{item}_conf")])
        first = ex.top(row, cls)[0]
        assert first["feature"] == item and first["contrib"] > 0, first


def test_missing_value_matches_classifier_input():
    ex = LinearExplainer(MODEL, MODEL_FEATURES)
    row = _row(X[0])
    row.pop("hel_top")
    row["vest_cy"] = None
    x = ex.values(row)
    assert x[MODEL_FEATURES.index("hel_top")] == -1.0 and x[MODEL_FEATURES.index("vest_cy")] == -1.0


class FakeClient:
    def __init__(self, broken=False):
        self.sent, self.broken = [], broken

    def publish(self, topic, body, qos=0, retain=False):
        if self.broken:
            raise OSError("broker putus")
        self.sent.append((topic, json.loads(body)))


def _state(cls, violation_s=0.0, confirmed=True):
    return {"cls": cls, "violation_s": violation_s, "confirmed": confirmed, "conf": 0.7,
            "probs": {c: 0.7 if c == cls else 0.1 for c in CLASSES}}


PERSONS = [(1, None), (2, None), (3, None), (4, None)]
STATES = [_state("PATUH"), _state("TANPA_HELM", 1.0), _state("TANPA_HELM", 4.0), _state("TANPA_APD", 9.0)]
FEATS = [_row(x) for x in X[:4]]


def test_payload_contract_and_most_decisive_person():
    pub, client = ExplainPublisher(CLF, "gate1"), FakeClient()
    inside = [True, True, True, False]  # orang 4 di luar ROI
    assert pub.step(client, 100.0, PERSONS, FEATS, STATES, inside)
    topic, msg = client.sent[0]
    assert topic == iris_mqtt.topic("gate1", "explain")
    assert list(msg) == ["ts", "node", "track", "cls", "p", "top"]
    assert (msg["ts"], msg["node"], msg["track"], msg["cls"]) == (100.0, "gate1", 3, "TANPA_HELM")
    assert list(msg["p"]) == CLASSES and len(msg["top"]) == 3
    people = [{**s, "id": t} for (t, _), s, ok in zip(PERSONS, STATES, inside) if ok]
    assert node_prediction(people, "lr")["cls"] == msg["cls"]  # sejalan dengan detection.prediction


def test_rate_limit_two_per_second():
    pub, client = ExplainPublisher(CLF, "gate1"), FakeClient()
    for i in range(100):  # 5 detik pada 20 FPS
        pub.step(client, 50 + i * 0.05, PERSONS, FEATS, STATES, [True] * 4)
    assert 9 <= len(client.sent) <= 10


def test_nothing_sent_without_person_or_probabilities():
    pub, client = ExplainPublisher(CLF, "gate1"), FakeClient()
    assert not pub.step(client, 1.0, [], [], [], [])
    assert not pub.step(client, 2.0, PERSONS[:1], FEATS[:1], [_state("PATUH", confirmed=False)], [True])
    assert not pub.step(client, 3.0, PERSONS[:1], FEATS[:1], [{**_state("PATUH"), "probs": None}], [True])
    assert client.sent == []


def test_silent_for_rule_mode_and_nonlinear_model():
    forest = SimpleNamespace(model=RandomForestClassifier(n_estimators=3, random_state=0).fit(X, Y), features=MODEL_FEATURES)
    wrong_size = SimpleNamespace(model=MODEL, features=MODEL_FEATURES[:-1])
    for clf in (None, forest, wrong_size):
        client = FakeClient()
        assert not ExplainPublisher(clf, "gate1").step(client, 1.0, PERSONS, FEATS, STATES, [True] * 4)
        assert client.sent == []


def test_failure_never_reaches_vision_loop():
    pub = ExplainPublisher(CLF, "gate1")
    assert not pub.step(FakeClient(broken=True), 1.0, PERSONS, FEATS, STATES, [True] * 4)
    assert not pub.step(FakeClient(), 2.0, PERSONS, FEATS, [{}] * 4, [True] * 4)
    assert not pub.step(None, 3.0, PERSONS, FEATS, STATES, [True] * 4)  # --no-mqtt


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"{len(tests)}/{len(tests)} lulus")

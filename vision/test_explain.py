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
from explain import LABELS, ExplainPublisher, LinearExplainer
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


def test_top_is_sorted_labelled_and_limited():
    top = LinearExplainer(MODEL, MODEL_FEATURES).top(_row(X[0]), "PATUH")
    size = [abs(t["contrib"]) for t in top]
    assert len(top) == 5 and size == sorted(size, reverse=True)
    assert all(set(t) == {"feature", "label", "value", "contrib"} for t in top)
    assert set(LABELS) == set(MODEL_FEATURES)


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
    assert list(msg["p"]) == CLASSES and len(msg["top"]) == 5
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

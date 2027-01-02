"""Uji logika tampilan dan rekap dashboard, tanpa browser dan tanpa broker:
    .venv\\Scripts\\python dashboard/test_view.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import store as store_module  # noqa: E402
from store import MqttSource, Store  # noqa: E402

import history  # noqa: E402
import rules  # noqa: E402
import view  # noqa: E402
from sim import SCENES, Simulator  # noqa: E402
from sim_explain import example_explain, example_probs  # noqa: E402

T = 1_800_000_000.0


def store():
    return Store(log_csv=False, started=T)


def status(s, state, now=T, node="gate1", **kw):
    s.ingest(node, "status", {"state": state, "gate": "open" if state == "GRANTED" else "closed", "missing": [],
                              "person_count": 0, "cls": "kosong", "driver": "ml", "source": "live", **kw}, now=now)


def detect(s, people, now=T, node="gate1", model="logistic_regression", probs=None):
    persons = [{"id": i + 1, "helmet": h, "vest": v, "violation_s": t} for i, (h, v, t) in enumerate(people)]
    cls = "KOSONG" if not people else "PATUH" if all(h and v for h, v, _ in people) else "TANPA_HELM"
    pred = {"cls": cls, "conf": 0.9, "model": model, "violation_s": max((t for *_, t in people), default=0.0)}
    if probs:
        pred["probs"] = probs
    s.ingest(node, "detection", {"persons": persons, "prediction": pred, "frame_brightness": 0.5}, now=now)


def heartbeat(s, now=T):
    s.ingest("server", "heartbeat", {"fps": 21.0, "source": "vision"}, now=now)


def build(s, node="gate1", now=T, **kw):
    out = view.build(s.latest(), node, now, **kw)
    json.dumps(out, allow_nan=False)  # harus bisa dikirim ke browser
    return out


def test_no_data_shows_no_numbers():
    for node in ("gate1", "zoneA"):
        v = build(store(), node)
        assert v["board"]["tone"] == "none" and v["board"]["title"] == "Belum ada data"
        assert v["model"]["cls"] is None and v["model"]["conf"] is None
        assert all(p["p"] is None for p in v["model"]["probs"])
        assert not v["device"]["known"] and v["camera"]["light"] is None and not v["zone"]["known"]
        assert v["gate"]["position"] is None


def test_board_follows_esp32_not_model():
    s = store()
    heartbeat(s)
    detect(s, [(False, True, 1.0)])          # model sudah melihat pelanggar
    status(s, "GRANTED", cls="patuh", person_count=1)  # ESP32 masih membuka palang
    v = build(s)
    assert v["board"]["title"] == "Gerbang terbuka" and v["gate"]["position"] == "open"
    assert v["model"]["cls"] == "Tanpa helm"


def test_denied_explains_who():
    s = store()
    detect(s, [(True, True, 0.0), (False, True, 2.0)])
    status(s, "DENIED", missing=["helmet"], person_count=2, cls="tanpa_helm", conf=0.9)
    v = build(s)
    assert v["board"]["reason"] == "Helm tidak dipakai" and v["board"]["detail"].startswith("1 dari 2 orang")
    assert v["board"]["ppe"] == {"helmet": "missing", "vest": "ok"} and v["board"]["can_reset"]
    assert [bool(p["lack"]) for p in v["people"]].count(True) == 1 and v["camera"]["count"] == 2
    assert v["device"]["led"] == "red" and v["device"]["oled"][1:3] == ["DITOLAK", "Kurang: HELM"]
    both = store()
    status(both, "DENIED", missing=["helmet", "vest"], person_count=1, cls="tanpa_apd")
    assert build(both)["board"]["reason"] == "Helm dan rompi tidak dipakai"


def test_stale_camera_is_not_live():
    s = store()
    detect(s, [(True, True, 0.0)])
    s.ingest("gate1", "explain", example_explain("gate1", 1, "PATUH", example_probs("PATUH", T), T), now=T)
    assert build(s)["explain"]["rows"] and build(s)["camera"]["count"] == 1
    v = build(s, now=T + 4)
    assert not v["camera"]["live"] and v["people"] == [] and v["model"]["cls"] is None
    assert v["explain"]["rows"] == [] and v["explain"]["note"]


def test_fault_and_offline():
    s = store()
    status(s, "FAULT")
    v = build(s)
    assert v["board"]["tone"] == "fault" and v["board"]["title"] == "Kamera mati"
    assert v["board"]["reason"] == "Tahan antrean, palang tertutup" and "hilang sejak" in v["board"]["detail"] and v["device"]["blink"]
    heartbeat(s)  # heartbeat dipakai bersama: bisa dari kamera titik lain, jadi kamera ini tetap mati
    assert build(s)["board"]["title"] == "Kamera mati"
    detect(s, [])
    assert build(s)["board"]["title"] == "Data terputus"
    v = build(s, now=T + 20)
    assert v["board"]["title"] == "Palang tidak terpantau" and v["gate"]["position"] is None
    assert v["board"]["detail"].startswith("Alat gerbang terputus sejak ") and v["board"]["reason"].startswith("Tahan antrean")
    zone = store()
    status(zone, "FAULT", node="zoneA")
    b = build(zone, "zoneA")["board"]
    assert "alarmnya tidak bekerja" in b["reason"] and "alang" not in b["reason"] + b["detail"], b
    lwt = store()
    lwt.ingest("gate1", "status", {"node": "gate1", "state": "OFFLINE"}, now=T)
    assert build(lwt)["board"]["tone"] == "off"
    old = store()
    old.ingest("gate1", "status", {"state": "GRANTED", "gate": "open"}, retained=True, now=T)
    assert build(old)["gate"]["position"] is None, "status retained lama bukan keadaan sekarang"


def test_fault_says_what_to_do_with_the_chosen_camera():
    s = store()
    status(s, "FAULT")
    say = lambda state, text="": build(s, camera_input={"state": state, "text": text})["board"]  # noqa: E731
    assert "Nyalakan kameranya" in say("mati", "Mati")["detail"]
    assert say("menyiapkan", "Siap dalam sekitar 10 detik")["title"] == "Kamera disiapkan"
    assert view.health(s.latest(), "gate1", T, True, {"state": "menyiapkan"}) == {"tone": "wait", "text": "Kamera sedang disiapkan"}
    fresh = store()
    heartbeat(fresh), detect(fresh, [(True, True, 0.0)]), status(fresh, "DENIED")
    assert view.health(fresh.latest(), "gate1", T, True, {"state": "menyiapkan"})["tone"] == "wait", "data kamera lama yang masih segar"
    assert "Gambarnya diam." in say("diam", "Gambarnya diam. Nyalakan kameranya di HP.")["detail"]
    assert all(say(k, "x.")["reason"] == "Tahan antrean, palang tertutup" for k in ("mati", "menyiapkan", "diam", "gagal"))


def test_fps_belongs_to_its_own_camera():
    s = store()
    heartbeat(s)
    assert view.fps(s.latest(), "gate1", T) == 21.0  # vision lama tidak menyebut titiknya
    s.ingest("server", "heartbeat", {"fps": 12.0, "node": "gate1"}, now=T)
    s.ingest("server", "heartbeat", {"fps": 29.0, "node": "zoneA"}, now=T + 6)
    assert view.fps(s.latest(), "zoneA", T + 6) == 29.0 and view.fps(s.latest(), "gate1", T + 6) is None


def test_zone_escalation():
    for seconds, state, title in ((1.5, "NORMAL", "Zona aman"), (4.0, "WARNING", "Peringatan"), (9.0, "ALARM", "Alarm")):
        s = store()
        detect(s, [(False, True, seconds)], node="zoneA")
        status(s, state, node="zoneA", missing=["helmet"], person_count=1, cls="tanpa_helm")
        v = build(s, "zoneA")
        assert v["board"]["title"] == title and v["zone"]["seconds"] == seconds and v["device"]["servo"] is None
    s = store()
    status(s, "ALARM", node="zoneA", missing=["helmet", "vest"], person_count=1, cls="tanpa_apd", violation_s=0.4)
    assert build(s, "zoneA")["zone"]["early"] == 1, "tanpa helm dan rompi tidak menunggu 8 detik"


def test_alarm_mark_sits_where_the_alarm_started():
    """Peringatan sejak detik 3, lalu rompinya juga dilepas dan alarm menyala di detik 6."""
    s = store()
    status(s, "WARNING", now=T - 3, node="zoneA", missing=["helmet"], person_count=1, cls="tanpa_helm", violation_s=4)
    for back, seconds in ((1, 6.0), (0, 7.0)):
        detect(s, [(False, False, seconds)], node="zoneA", now=T - back)
        status(s, "ALARM", now=T - back, node="zoneA", missing=["helmet", "vest"], person_count=1, cls="tanpa_apd")
    assert build(s, "zoneA")["zone"]["early"] == 6
    late = store()
    for back, seconds in ((2, 8.0), (0, 10.0)):
        detect(late, [(False, True, seconds)], node="zoneA", now=T - back)
        status(late, "ALARM", now=T - back, node="zoneA", missing=["helmet"], person_count=1, cls="tanpa_helm")
    assert build(late, "zoneA")["zone"]["early"] is None


def test_held_alarm_without_people():
    """Firmware menahan alarm 2 s setelah orangnya hilang; saat itu tidak ada APD yang bisa disebut kurang."""
    for state in ("WARNING", "ALARM"):
        s = store()
        status(s, state, node="zoneA", cls="kosong")
        v = build(s, "zoneA")
        assert v["board"]["reason"] == "Orangnya baru saja hilang dari kamera", v["board"]
        assert v["device"]["oled"][2] == "Orang tidak terlihat"


def test_explain_contract():
    s = store()
    detect(s, [(False, True, 1.0)])
    payload = example_explain("gate1", 1, "TANPA_HELM", example_probs("TANPA_HELM", T), T)
    assert set(payload) == {"ts", "node", "track", "cls", "p", "top"} and len(payload["top"]) <= 5
    assert abs(sum(payload["p"].values()) - 1) < 0.002
    s.ingest("gate1", "explain", payload, now=T)
    e = build(s)["explain"]
    assert e["for"] == "Orang di area: tanpa helm" and 2 <= len(e["rows"]) <= 5
    assert all(r["say"] and isinstance(r["pro"], bool) for r in e["rows"])
    assert [p["p"] for p in build(s)["model"]["probs"]], "tanpa probs di detection, dipakai p dari explain"
    # arah dorongannya mengikuti tanda, dan benda yang sumbangannya nyaris nol tidak disebut sebagai alasan
    payload["top"] = [{"feature": "hel", "label": "helm", "value": 0, "contrib": 2.0},
                      {"feature": "vest", "label": "rompi", "value": 0.74, "contrib": -1.0},
                      {"feature": "head", "label": "kepala", "value": 0.5, "contrib": 0.1}]
    s.ingest("gate1", "explain", payload, now=T)
    assert build(s)["explain"]["rows"] == [{"say": "Helm tidak terlihat", "pro": True}, {"say": "Rompi terlihat, yakin 74%", "pro": False}]


def test_oled_and_model_show_the_same_confidence():
    """Status ESP32 bisa berumur 5 detik, tapi OLED-nya sendiri digambar ulang dari prediksi terbaru."""
    s = store()
    status(s, "DENIED", now=T - 4, missing=["helmet"], person_count=1, cls="tanpa_helm", conf=0.6)
    detect(s, [(False, True, 1.0)])
    v = build(s)
    assert v["device"]["oled"][3] == "ML tanpa_helm 90%" and v["model"]["conf"] == 90, v["device"]
    status(s, "GRANTED", person_count=1, cls="patuh", conf=0.8)
    assert build(s)["device"]["oled"][3] == "ML patuh 80%", "kelas lain berarti alatnya belum menerima yang baru"


def test_vote_lag_is_shown():
    s = store()
    probs = {"PATUH": 0.55, "TANPA_HELM": 0.41, "TANPA_ROMPI": 0.03, "TANPA_APD": 0.01}
    detect(s, [(False, True, 8.3)], probs=probs)  # putusan mayoritas 1 detik, peluang terbaru sudah berbalik
    assert build(s)["model"]["shift"] == "Mulai berubah ke lengkap 55%"
    detect(s, [(False, True, 8.3)], probs={**probs, "PATUH": 0.1, "TANPA_HELM": 0.86})
    assert build(s)["model"]["shift"] == ""


def test_bad_payloads_are_ignored():
    s = store()
    detect(s, [(False, True, 1.0)])
    for bad in ({}, {"cls": "PATUH"}, {"cls": "PATUH", "top": "x"}, {"cls": "PATUH", "top": [1, None]},
                {"cls": "PATUH", "top": [{"feature": "hel_conf", "contrib": "besar"}]},
                {"cls": "PATUH", "top": [{"feature": "hel_conf", "contrib": float("nan")}]}):
        s.ingest("gate1", "explain", bad, now=T)
        assert build(s)["explain"]["rows"] == []
    s.ingest("gate1", "detection", {"persons": None, "prediction": {"cls": "PATUH", "conf": "x", "probs": [1]}}, now=T)
    s.ingest("gate1", "detection", {"persons": [1, {"id": 1}], "frame_brightness": "terang"}, now=T)
    status(s, "HAL_BARU", missing=None)
    build(s)
    for bad in ({"violation_s": "abc"}, {"missing": 5}, {"missing": [1, "helmet"]}, {"person_count": "dua"}, {"conf": [1]},
                {"cls": 7}, {"cls": None}):
        for node, state in (("gate1", "DENIED"), ("zoneA", "ALARM")):
            status(s, state, node=node, **bad)
            build(s, node)
    status(s, ["x"])
    build(s)

    class Msg:
        topic, payload, retain = "p/gate1/event", b'{"missing": 5, "type": ["x"]}', False
    source = MqttSource.__new__(MqttSource)
    source.store = store()
    source._on_message(None, None, Msg)  # tidak boleh melempar error ke thread paho
    Msg.payload = b'{"node": ["x"], "type": "denied"}'
    source._on_message(None, None, Msg)
    Msg.payload = b"[" * 200_000  # RecursionError dari json, bukan ValueError
    source._on_message(None, None, Msg)
    assert {e["node"] for e in source.store.events} == {"gate1"}, "node diambil dari topic, bukan dari isi pesan"


def test_locked_event_log_does_not_stop_data():
    """events.csv yang dibuka Excel tidak bisa ditulis. Error-nya dulu mematikan thread paho: semua data berhenti, tapi
    dashboard tetap menulis "Broker terhubung"."""
    class Msg:
        topic, payload, retain = "p/gate1/event", b'{"type": "denied", "missing": ["helmet"]}', False
    keep = store_module.EVENT_CSV
    with tempfile.TemporaryDirectory() as tmp:
        store_module.EVENT_CSV = Path(tmp) / "events.csv"
        store_module.EVENT_CSV.mkdir()  # tidak bisa dibuka untuk ditulis, sama seperti file yang dikunci
        try:
            source = MqttSource.__new__(MqttSource)
            source.store = Store(started=T)
            source._on_message(None, None, Msg)
            source._on_message(None, None, Msg)
            assert len(source.store.events) == 2 and source.store.log_error
            store_module.EVENT_CSV.rmdir()  # file ditutup lagi: yang tertunda ikut tertulis
            source._on_message(None, None, Msg)
            assert len(history.load_csv(store_module.EVENT_CSV)) and not source.store.log_error
            assert len(store_module.EVENT_CSV.read_text(encoding="utf-8").splitlines()) == 4
        finally:
            store_module.EVENT_CSV = keep


def test_waiting_events_are_written_without_new_messages():
    keep = store_module.EVENT_CSV
    lines = lambda: len(store_module.EVENT_CSV.read_text(encoding="utf-8").splitlines())
    event = lambda s: s.ingest("gate1", "event", {"type": "denied", "missing": ["helmet"]}, now=T)
    with tempfile.TemporaryDirectory() as tmp:
        store_module.EVENT_CSV = Path(tmp) / "events.csv"
        try:
            for later in (lambda s: detect(s, []),                              # hanya detection yang masuk
                          lambda s: s.latest(),                                 # tidak ada pesan, halaman masih terbuka
                          lambda s: (setattr(source, "store", s), source.close())):  # dashboard ditutup
                source = MqttSource.__new__(MqttSource)
                source.client = type("Client", (), {"loop_stop": lambda _: None, "disconnect": lambda _: None})()
                store_module.EVENT_CSV.mkdir()
                s = Store(started=T)
                event(s)
                store_module.EVENT_CSV.rmdir()
                later(s)
                assert store_module.EVENT_CSV.exists() and lines() == 2 and not s.log_error
                store_module.EVENT_CSV.unlink()
            store_module.EVENT_CSV.touch()  # file 0 byte tetap harus diberi header kolom
            event(Store(started=T))
            assert len(history.load_csv(store_module.EVENT_CSV)) == 1 and lines() == 2
        finally:
            store_module.EVENT_CSV = keep


def test_waiting_events_are_written_at_exit():
    code = """if 1:
        import sys; sys.path.insert(0, sys.argv[1])
        import store
        store.EVENT_CSV.mkdir(parents=True)
        s = store.Store(); s.ingest("gate1", "event", {"type": "denied"}); store.EVENT_CSV.rmdir()"""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-c", code, str(Path(__file__).parent)], check=True, stdout=subprocess.DEVNULL,
                       env={**os.environ, "IRIS_DATA_DIR": tmp})
        assert (Path(tmp) / "events.csv").is_file()


def test_vision_chip_is_per_node():
    """gate1 dan zoneA berbagi satu topic heartbeat: proses gate1 yang mati tertutup heartbeat proses zoneA."""
    s = store()
    heartbeat(s)
    detect(s, [], node="gate1")
    assert view.vision_chip(s.latest(), "gate1", T)[:2] == ("Vision 21 FPS", "ok")
    heartbeat(s, now=T + 60)
    detect(s, [], node="zoneA", now=T + 60)
    snap = s.latest()
    assert view.vision_chip(snap, "zoneA", T + 60)[1] == "ok" and view.vision_chip(snap, None, T + 60)[1] == "ok"
    assert view.vision_chip(snap, "gate1", T + 60)[1] == "bad"
    assert view.vision_chip(snap, "gate1", T + 90)[:2] == ("Server vision mati", "bad")


def test_metrics_only_for_matching_model():
    m = {"selected_model": "logistic_regression", "models": {"logistic_regression": {"f1_macro": 0.7904}}}
    s = store()
    detect(s, [(True, True, 0.0)])
    assert build(s, metrics=m)["model"]["score"] == "F1 0,79 di test set"
    detect(s, [(True, True, 0.0)], model="rule")
    assert build(s, metrics=m)["model"]["score"] == ""
    assert view.load_metrics(Path("tidak-ada.json")) == {}


def test_sim_data_is_marked():
    s = store()
    detect(s, [], model="sim")
    assert build(s)["sim"]
    s = store()
    detect(s, [])
    heartbeat(s)
    assert not build(s)["sim"]


def test_firmware_constants():
    c = rules.read_constants()
    assert c == rules.read_constants(Path("tidak-ada.h")), "cadangan di rules.py berbeda dengan config.h"


def frame(*rows):
    return history._clean(pd.DataFrame([(t, n, k, 0, m, 1, d) for t, n, k, m, d in rows], columns=history.COLUMNS))


def test_per_hour_and_kinds():
    df = frame(("2026-12-10 08:01:00", "gate1", "denied", "helmet", 0), ("2026-12-11 08:59:59", "gate1", "denied", "vest", 0),
               ("2026-12-11 13:00:00", "zoneA", "alarm", "helmet+vest", 0), ("2026-12-11 13:00:01", "zoneA", "warning", "helmet", 3),
               ("2026-12-11 14:00:00", "gate1", "granted", "", 0))
    t = history.per_hour(df)
    assert t.loc[8].tolist() == [1, 1, 0] and t.loc[13].tolist() == [0, 0, 1] and t.to_numpy().sum() == 3
    now = pd.Timestamp("2026-12-11 20:00")
    assert len(history.select(df, 1, None, now)) == 4 and len(history.select(df, None, "zoneA", now)) == 2


def test_same_event_logged_twice_counts_once():
    row = ("2026-12-10 08:01:00", "gate1", "denied", "helmet", 0)
    assert len(frame(row, row)) == 1 and len(frame(row, ("2026-12-10 08:01:00", "zoneA", "alarm", "helmet", 0))) == 2


def test_zone_episodes():
    df = frame(("2026-12-10 08:00:03", "zoneA", "warning", "helmet", 3.0), ("2026-12-10 08:00:08", "zoneA", "alarm", "helmet", 8.0),
               ("2026-12-10 08:00:20", "zoneA", "cleared", "", 0), ("2026-12-10 08:01:03", "zoneA", "warning", "vest", 3.0),
               ("2026-12-10 08:01:05", "zoneA", "fault", "", 0), ("2026-12-10 08:01:09", "zoneA", "recovered", "", 0),
               ("2026-12-10 08:02:00", "zoneA", "cleared", "", 0))
    done, cut = history.zone_episodes(df)
    assert done["seconds"].tolist() == [20.0] and done["alarmed"].tolist() == [True] and cut == 1
    assert dict(history.duration_counts(done))["15–29"] == 1


def test_lost_cleared_is_not_a_long_violation():
    # Dashboard ditutup sebelum `cleared` tiba. ESP32 hanya mengirim `warning` dari keadaan aman, jadi yang lama terputus
    df = frame(("2026-12-10 17:00:03", "zoneA", "warning", "helmet", 3.0), ("2026-12-11 08:00:03", "zoneA", "warning", "vest", 3.0),
               ("2026-12-11 08:00:10", "zoneA", "cleared", "", 0))
    done, cut = history.zone_episodes(df)
    assert done["seconds"].tolist() == [10.0] and cut == 1, done["seconds"].tolist()
    # TANPA_APD langsung `alarm`, tanpa `warning`
    df = frame(("2026-12-10 17:00:03", "zoneA", "warning", "helmet", 3.0), ("2026-12-11 08:00:03", "zoneA", "alarm", "helmet+vest", 1.0),
               ("2026-12-11 08:00:10", "zoneA", "cleared", "", 0))
    done, cut = history.zone_episodes(df)
    assert done["seconds"].tolist() == [8.0] and cut == 1, done["seconds"].tolist()
    # masih satu kejadian: orang lain tanpa APD datang saat peringatan, juga kalau melewati tengah malam
    df = frame(("2026-12-10 23:59:50", "zoneA", "warning", "helmet", 3.0), ("2026-12-11 00:00:05", "zoneA", "alarm", "helmet+vest", 1.0),
               ("2026-12-11 00:00:10", "zoneA", "cleared", "", 0))
    done, cut = history.zone_episodes(df)
    assert done["seconds"].tolist() == [23.0] and cut == 0


def test_empty_history():
    df = history.load_csv(Path("tidak-ada.csv"))
    done, cut = history.zone_episodes(df)
    assert df.empty and done.empty and cut == 0 and history.per_hour(df).to_numpy().sum() == 0
    assert history.from_events([]).empty
    assert sum(n for _, n in history.duration_counts(done)) == 0


def test_simulator_matches_firmware_flow():
    s = Store(log_csv=False, started=T)
    sim = Simulator(s, backfill_s=0)
    sim.stop()
    sim.thread.join()
    seen = {}
    now = T
    for scene, wait in (("kosong", 2), ("patuh", 20), ("tanpa_helm", 12), ("tanpa_apd", 2), ("server", 12), ("patuh", 3)):
        assert scene in SCENES
        sim.scene = scene
        states = {n: [] for n in ("gate1", "zoneA")}
        for _ in range(wait * 2):
            now += 0.5
            sim._tick(now)
            for n in states:
                state = s.latest()["nodes"][n]["state"]
                if not states[n] or states[n][-1] != state:
                    states[n].append(state)
        seen.setdefault(scene, states)
    assert seen["patuh"]["gate1"][:3] == ["GRANTED"], seen["patuh"]  # tidak menutup selama orangnya ada
    assert seen["tanpa_helm"] == {"gate1": ["DENIED"], "zoneA": ["NORMAL", "WARNING", "ALARM"]}
    assert seen["tanpa_apd"]["zoneA"] == ["ALARM"]
    assert seen["server"] == {"gate1": ["DENIED", "FAULT"], "zoneA": ["ALARM", "FAULT"]}
    assert [e["type"] for e in s.events if e["node"] == "gate1"][-3:] == ["fault", "recovered", "granted"]


def test_held_grant_is_explained():
    for held, reason in (("people", "orang"), ("data", "tersendat")):
        s = store()
        status(s, "IDLE", cls="patuh", person_count=1, held=held)
        v = build(s)
        assert v["board"]["title"] == "Tunggu sebentar" and reason in v["board"]["reason"], v["board"]
        assert v["device"]["oled"][1] == "TUNGGU", v["device"]["oled"]


def test_open_gate_waits_for_the_person():
    """Palang tetap terbuka selama orangnya patuh dan masih ada, jadi papan tidak menghitung mundur."""
    s = store()
    status(s, "GRANTED", cls="patuh", person_count=1)
    seen = []
    for t in (0, 1.2, 4.9, 7, 12):
        detect(s, [(True, True, 0)], T + t)  # gambarnya jalan terus
        seen.append(build(s, now=T + t))
    assert all(v["timer"] is None and "setelah orangnya pergi" in v["board"]["detail"] for v in seen), seen
    status(s, "IDLE")
    assert build(s)["timer"] is None


def test_moved_box_is_not_a_broken_box():
    s = store()
    status(s, "NORMAL", node="zoneA", board="board1")
    status(s, "OFFLINE", node="zoneA", now=T + 1, moved_to="gate1")
    status(s, "IDLE", now=T + 5, board="board1")
    at = T + 6
    zone, gate = build(s, "zoneA", at), build(s, "gate1", at)
    assert zone["board"]["title"] == "Zona tidak aktif" and "gerbang" in zone["board"]["reason"], zone["board"]
    assert zone["moved"] and zone["can_move"] and not zone["zone"]["known"] and not zone["device"]["known"]
    assert not gate["moved"] and not gate["can_move"]
    snap = s.latest()
    assert view.summary(snap, "zoneA", at) == {"tone": "idle", "label": "Tidak dipakai", "reason": ""}
    assert view.health(snap, "zoneA", at, True)["tone"] == "ok"
    assert "2 alat" not in view.health(snap, "gate1", at, True)["text"]
    assert not [e for e in snap["recent"] if e["type"] in ("offline", "online")], "pindah bukan alat rusak"
    assert view.node_state(snap, "zoneA", T + 9000) == "MOVED", "tidak menjadi basi"
    assert view.node_state({**snap, "broker": False}, "zoneA", at) == "OFFLINE"
    status(s, "FAULT", node="zoneA", now=T + 10, board="board1")
    assert view.node_state(s.latest(), "zoneA", T + 11) == "FAULT"


def test_only_a_named_live_box_can_be_moved():
    for kw, want in (({"board": "board1"}, ("board1", "gate1")), ({}, None), ({"board": "a/b"}, None), ({"board": "+"}, None),
                     ({"board": "#"}, None), ({"board": 5}, None), ({"board": "x" * 40}, None)):
        s = store()
        status(s, "IDLE", **kw)
        assert view.movable(s.latest(), "zoneA", T + 1) == want, kw
        assert view.movable(s.latest(), "gate1", T + 1) is None, "sudah di sini"
        assert view.movable(s.latest(), "zoneA", T + 60) is None, "alatnya sudah tidak ada kabar"
        assert view.movable({**s.latest(), "broker": False}, "zoneA", T + 1) is None


def test_alarm_held_beside_a_compliant_person():
    s = store()
    status(s, "ALARM", node="zoneA", cls="patuh", person_count=1, violation_s=9.0)
    detect(s, [(True, True, 0.0)], node="zoneA")
    b = build(s, "zoneA")["board"]
    assert b["title"] == "Alarm" and "hilang dari kamera" in b["reason"] and "tidak dikenal" not in b["reason"], b


def test_lost_box_is_logged_once():
    """ESP32 yang mati tidak bisa melapor, jadi dashboard mencatatnya dari Last Will. Putus kedua tidak dobel."""
    s = store()
    s.ingest("gate1", "status", {"state": "OFFLINE"}, retained=True, now=T)
    assert not s.latest()["recent"], "status retained lama bukan kejadian"
    for t, state in enumerate(("IDLE", "OFFLINE", "OFFLINE", "IDLE", "GRANTED")):
        status(s, state, now=T + t)
    assert [e["type"] for e in s.latest()["recent"]] == ["online", "offline"]
    assert [r["label"] for r in build(s, now=T + 5)["recent"]] == ["Alat kembali", "Alat terputus"]


def test_long_denial_offers_next_step():
    s = store()
    for t in range(0, view.DOUBT_S + 2):
        detect(s, [(False, True, float(t))], now=T + t)
        status(s, "DENIED", T + t, missing=["helmet"], person_count=1, cls="tanpa_helm")
    assert build(s, now=T + view.DOUBT_S - 1)["board"]["detail"].startswith("Minta ia memakai helm")
    late = build(s, now=T + view.DOUBT_S + 1)["board"]
    assert late["reason"] == "Helm tidak dipakai" and late["detail"].startswith("Minta ia memakai helm. Sudah dipakai?")
    assert "pengawas" in late["detail"], "selalu ada langkah berikutnya"


def test_dark_is_a_warning_not_a_pass():
    for node, state, title in (("gate1", "GRANTED", "Cek langsung"), ("gate1", "IDLE", "Gerbang siap"),
                               ("zoneA", "NORMAL", "Zona gelap")):
        s = store()
        s.ingest(node, "detection", {"persons": [], "prediction": {"cls": "KOSONG", "conf": None}, "frame_brightness": 0.05}, now=T)
        status(s, state, node=node)
        v = build(s, node)
        assert v["board"]["title"] == title and v["board"]["tone"] == "warn" and v["dark"], v["board"]
        assert view.summary(s.latest(), node, T)["label"] == "Gelap"
    status(s, "ALARM", node="zoneA", missing=["helmet"], person_count=1, cls="tanpa_helm")
    assert build(s, "zoneA")["board"]["tone"] == "stop", "gelap tidak boleh menutupi alarm"
    assert view.summary(s.latest(), "zoneA", T)["label"] == "Alarm"


def test_gate_held_in_the_dark_says_what_to_do():
    s = store()
    s.ingest("gate1", "detection", {"persons": [], "prediction": {"cls": "PATUH", "conf": 0.9}, "frame_brightness": 0.05, "dark": True}, now=T)
    status(s, "IDLE", person_count=1, cls="patuh", held="dark", dark=True)
    v = build(s)
    assert v["board"]["title"] == "Palang ditahan" and "Nyalakan lampu" in v["board"]["detail"] and v["board"]["tone"] == "warn", v["board"]
    assert v["device"]["oled"][1:] == ["TUNGGU", "Gambar gelap", "Nyalakan lampu"], v["device"]["oled"]
    status(s, "DENIED", person_count=1, cls="tanpa_helm", missing=["helmet"], dark=True)
    detect(s, [(False, True, 0.0)])
    s.ingest("gate1", "detection", {"persons": [{"id": 1, "helmet": False, "vest": True}], "prediction": {"cls": "TANPA_HELM", "conf": 0.9}, "frame_brightness": 0.05}, now=T)
    assert build(s)["board"]["tone"] == "stop" and "nyalakan lampu" in build(s)["board"]["detail"], build(s)["board"]
    # zona: lampu hijau dan tulisan AMAN tidak boleh muncul selagi kameranya tidak bisa melihat
    s.ingest("zoneA", "detection", {"persons": [], "prediction": {"cls": "KOSONG", "conf": None}, "frame_brightness": 0.05}, now=T)
    status(s, "NORMAL", node="zoneA", cls="kosong", dark=True)
    z = build(s, "zoneA")
    assert z["device"]["led"] is None and z["device"]["oled"][1] == "GELAP" and z["board"]["title"] == "Zona gelap", z["device"]


def test_board_admits_when_the_picture_just_stopped():
    """Antara gambar berhenti dan FAULT ada beberapa detik; papan tidak boleh tetap berkata "Helm dan rompi lengkap"."""
    for node, state in (("gate1", "IDLE"), ("gate1", "GRANTED"), ("gate1", "DENIED"), ("zoneA", "NORMAL")):
        s = store()
        s.ingest(node, "detection", {"persons": [], "prediction": {"cls": "PATUH", "conf": None}}, now=T - view.DETECTION_STALE_S - 1)
        status(s, state, node=node, cls="PATUH", person_count=1)
        board = build(s, node)["board"]
        assert "gambar kamera terhenti" in board["reason"].lower() and board["tone"] in ("warn", "stop"), board


def test_percents_always_add_up_to_100():
    for values in ([0.036, 0.925, 0.0195, 0.0195], [0.255, 0.245, 0.25, 0.25], [1.0, 0, 0, 0], [1 / 3] * 3):
        for keep in range(len(values)):
            got = view.percents(values, keep)
            assert sum(got) == 100 and all(abs(g - 100 * v / sum(values)) < 1.01 for g, v in zip(got, values)), got
            assert got[keep] == round(100 * values[keep] / sum(values))
    assert view.percents([0, 0]) == [0, 0]


def test_zone_clock_is_the_only_time():
    s = store()
    for seconds, state, clock in ((1.5, "NORMAL", None), (4.2, "WARNING", ("4", "detik lagi alarm")),
                                  (9.4, "ALARM", ("9", "detik tanpa APD lengkap")), (300.0, "ALARM", ("5", "menit tanpa APD lengkap"))):
        detect(s, [(False, True, seconds)], node="zoneA")
        status(s, state, node="zoneA", missing=["helmet"], person_count=1, cls="tanpa_helm")
        got = build(s, "zoneA")["timer"]
        assert (got and (got["value"], got["label"])) == clock, (seconds, got)


def test_event_text_does_not_blame_everyone():
    assert view.event_text({"missing": ["helmet"], "person_count": 1}) == "Tanpa helm"
    assert view.event_text({"missing": ["helmet", "vest"], "person_count": 4}) == "Tanpa helm dan rompi, 4 orang di area"
    assert view.event_text({"missing": ["vest"]}) == "Tanpa rompi" and view.event_text({"missing": []}) == ""
    assert view.event_text({"type": "recovered", "missing": ["helmet"], "person_count": 2}) == "", "gangguan alat bukan salah orangnya"


def test_open_event_does_not_contradict_the_board():
    """ESP32 mencatat awal penolakan saja; kalau rombongannya berubah sesudahnya, baris lama tidak boleh ikut membantah."""
    s = store()
    s.ingest("gate1", "event", {"type": "denied", "missing": ["helmet"], "person_count": 2}, now=T)
    status(s, "DENIED", missing=["helmet", "vest"], person_count=4, cls="tanpa_helm")
    assert build(s)["recent"][0]["what"] == "Masih berlangsung"
    status(s, "IDLE")
    assert build(s)["recent"][0]["what"] == "Tanpa helm, 2 orang di area"


def test_grant_in_the_dark_is_marked():
    s = store()
    for light, what in ((0.08, "Gambar gelap"), (0.5, "")):
        s.ingest("gate1", "detection", {"persons": [], "frame_brightness": light}, now=T)
        s.ingest("gate1", "event", {"type": "granted", "missing": [], "person_count": 1}, now=T)
        assert view.recent(s.latest()["recent"], "gate1")[0]["what"] == what
    import history
    import recap
    df = history.from_events(s.snapshot()["events"])
    assert "1 izin masuk diberikan saat gambar gelap." not in recap.summary(df, "hari")["lines"], "tanpa pelanggaran kalimatnya pendek"
    rows = recap.log_rows(df, {})
    assert [r["label"] for r in rows] == ["Izin masuk", "Izin masuk, gambar gelap"], rows
    assert [r["tone"] for r in rows] == ["ok", "warn"], "izin saat gelap tidak boleh terlihat seyakin izin biasa"


def test_lost_broker_is_not_shown_as_safe():
    s = store()
    for node, state in (("gate1", "GRANTED"), ("zoneA", "NORMAL")):
        status(s, state, T, node=node, person_count=1, cls="patuh")
        detect(s, [(True, True, 0)], T, node=node)
    heartbeat(s)
    up, down = {**s.latest(), "broker": True}, {**s.latest(), "broker": False}
    assert view.build(up, "gate1", T + 1)["board"]["title"] == "Gerbang terbuka"
    v = view.build(down, "gate1", T + 1)
    assert v["board"]["title"] == "Palang tidak terpantau" and "WiFi laptop" in v["board"]["detail"], v["board"]
    assert v["gate"]["position"] is None and v["timer"] is None
    assert [view.summary(down, n, T + 1)["label"] for n in ("gate1", "zoneA")] == ["Terputus"] * 2


def test_other_tab_admits_a_frozen_picture():
    s = store()
    status(s, "NORMAL", T + 10, node="zoneA", person_count=1, cls="patuh")
    detect(s, [(True, True, 0)], T + 10, node="zoneA")
    assert view.summary(s.latest(), "zoneA", T + 11)["label"] == "Aman"
    assert view.summary(s.latest(), "zoneA", T + 14)["label"] == "Gambar terhenti"


def test_green_needs_a_camera():
    s = store()
    status(s, "GRANTED", T + 20, person_count=1, cls="patuh")  # deteksi tidak pernah masuk
    assert build(s, now=T + 20)["board"]["tone"] == "warn"
    status(s, "GRANTED", T + 20, person_count=1, cls="patuh", source="test")  # mode uji memang tanpa kamera
    assert build(s, now=T + 20)["board"]["tone"] == "ok"


def test_held_alarm_keeps_its_seconds():
    s = store()
    status(s, "ALARM", T + 8, node="zoneA", missing=["helmet"], cls="tanpa_helm", violation_s=8.0, person_count=1)
    status(s, "ALARM", T + 10, node="zoneA", cls="kosong", violation_s=10.0)
    detect(s, [], T + 11, node="zoneA")  # server vision sudah kembali ke 0, ESP32 masih menahan alarm
    zone = build(s, "zoneA", T + 11)["zone"]
    assert zone["seconds"] == 10 and zone["early"] is None, zone


def test_odd_types_never_break_the_stream():
    odd = [None, "dua", [], ["ml"], {}, {"a": 1}, True, -5, 1e300, "1e999"]
    fields = {"status": ("state", "gate", "driver", "source", "held", "cls", "missing", "person_count", "violation_s", "conf"),
              "event": ("type", "level", "missing", "person_count", "duration_s"),
              "detection": ("persons", "prediction", "frame_brightness"),
              "explain": ("cls", "track", "top", "p")}
    base = {"status": {"state": "DENIED", "missing": ["helmet"], "person_count": 1}, "event": {"type": "denied", "missing": ["helmet"]},
            "detection": {"persons": [{"id": 1}], "prediction": {"cls": "TANPA_HELM", "conf": 0.9}},
            "explain": {"cls": "TANPA_HELM", "track": 1, "top": [{"label": "a", "value": 1, "contrib": 1}]}}
    for leaf, names in fields.items():
        for name in names:
            for value in odd:
                s = store()
                for k, v in base.items():
                    s.ingest("gate1", k, v, now=T)
                s.ingest("gate1", leaf, {**base[leaf], name: value}, now=T)
                build(s, metrics={"selected_model": "x", "models": {}})
                history.from_events(s.snapshot()["events"])
    for field in ("id", "x", "helmet", "violation_s"):
        for value in odd:
            s = store()
            status(s, "DENIED", missing=["helmet"], person_count=2)
            s.ingest("gate1", "detection", {"persons": [{"id": 1, "x": 0.2, field: value}, {"id": 2, "x": 0.7}],
                                            "prediction": {"cls": "TANPA_HELM", "model": value, "probs": value}}, now=T)
            build(s)


def test_numbers_that_are_not_json_are_refused():
    for text in ('{"id": NaN}', '{"id": Infinity}', '{"id": 1e999}', '{"id": -1e999}'):
        try:
            store_module.strict_json(text)
        except ValueError:
            continue
        raise AssertionError(text)
    assert store_module.strict_json('{"a": 1.5, "b": 2}') == {"a": 1.5, "b": 2}


def test_old_states_are_dropped():
    s = store()
    for i in range(720):  # 2 jam: gerbang diam di satu state, zona berganti-ganti
        status(s, "IDLE", T + 10 * i)
        status(s, ("NORMAL", "WARNING")[i % 2], T + 10 * i, node="zoneA")
    assert len(s.states) < 200, len(s.states)


def test_dark_person_is_not_called_complete():
    s = store()
    detect(s, [(True, True, 0.0)], )
    s.ingest("gate1", "detection", {"persons": [{"id": 1, "helmet": True, "vest": True}], "prediction": {"cls": "PATUH", "conf": 0.9}, "frame_brightness": 0.05}, now=T)
    status(s, "IDLE", person_count=1, cls="patuh")
    v = build(s)
    assert v["doubt"] and v["board"]["tone"] == "warn" and "lihat sendiri" in v["board"]["reason"], v["board"]


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"  lulus {name}")
    print(f"{len(tests)}/{len(tests)} tes lulus")

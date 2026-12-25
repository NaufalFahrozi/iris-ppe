"""Unit tests for dashboard view, recap, sim, and store logic without browser or MQTT broker:
    PYTHONIOENCODING=utf-8 .venv\\Scripts\\python dashboard/test_recap.py
"""

import csv
import io
import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import store as store_module  # noqa: E402  (adds vision/ to sys.path)
from store import RECENT_EVENTS, Store  # noqa: E402

import history  # noqa: E402
import recap  # noqa: E402
import rules  # noqa: E402
import sim as sim_module  # noqa: E402
import view  # noqa: E402
from hub import NODE_TITLE  # noqa: E402
from sim import SCENES, Simulator, past_events, past_people  # noqa: E402

T = 1_800_000_000.0


def make_store(started=T):
    return Store(log_csv=False, started=started)


def send_status(s, state, now=T, node="gate1", **kw):
    s.ingest(
        node,
        "status",
        {
            "state": state,
            "gate": "open" if state == "GRANTED" else "closed",
            "missing": [],
            "person_count": 0,
            "cls": "kosong",
            "driver": "ml",
            "source": "live",
            **kw,
        },
        now=now,
    )


def send_detection(s, persons, now=T, node="gate1", brightness=0.5, cls="PATUH", model="logistic_regression"):
    pred = {
        "cls": cls,
        "conf": 0.9,
        "model": model,
        "violation_s": max((p.get("violation_s", 0.0) for p in persons), default=0.0),
    }
    s.ingest(
        node,
        "detection",
        {"persons": persons, "prediction": pred, "frame_brightness": brightness},
        now=now,
    )


def send_heartbeat(s, now=T, fps=24.0, source="vision"):
    s.ingest("server", "heartbeat", {"fps": fps, "source": source}, now=now)


def assert_json_safe(obj):
    text = json.dumps(obj, allow_nan=False)
    assert isinstance(text, str) and text
    return text


def write_temp_csv(path: Path, rows: list[tuple]):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(history.COLUMNS)
        w.writerows(rows)


def with_temp_event_csv(rows: list[tuple] | None, fn):
    keep = recap.EVENT_CSV
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "events.csv"
        if rows is not None:
            write_temp_csv(target, rows)
        recap.EVENT_CSV = target
        try:
            return fn(target)
        finally:
            recap.EVENT_CSV = keep


def test_side_names_for_zero_to_four_people():
    assert view.side_names(0) == []
    assert view.side_names(1) == [""]
    assert view.side_names(2) == ["kiri", "kanan"]
    assert view.side_names(3) == ["kiri", "tengah", "kanan"]
    assert view.side_names(4) == ["paling kiri", "nomor 2 dari kiri", "nomor 3 dari kiri", "paling kanan"]


def test_point_out_guidance_for_one_to_four_people():
    # 1 person without helmet
    s1 = make_store()
    send_detection(s1, [{"id": 1, "x": 0.5, "helmet": False, "vest": True, "violation_s": 1.0}], cls="TANPA_HELM")
    send_status(s1, "DENIED", missing=["helmet"], person_count=1, cls="tanpa_helm")
    v1 = view.build(s1.latest(), "gate1", T)
    assert_json_safe(v1)
    assert [p["side"] for p in v1["people"]] == [""]
    assert v1["board"]["reason"] == "Helm tidak dipakai"
    assert v1["board"]["detail"].startswith("Minta ia memakai helm.")

    # 2 people supplied out of order by x -> sorted left to right, x clamped to [0, 1]
    s2 = make_store()
    send_detection(
        s2,
        [
            {"id": 2, "x": 1.4, "helmet": False, "vest": True, "violation_s": 2.0},
            {"id": 1, "x": -0.2, "helmet": True, "vest": True, "violation_s": 0.0},
        ],
        cls="TANPA_HELM",
    )
    send_status(s2, "DENIED", missing=["helmet"], person_count=2, cls="tanpa_helm")
    v2 = view.build(s2.latest(), "gate1", T)
    assert_json_safe(v2)
    assert [(p["id"], p["side"], p["x"]) for p in v2["people"]] == [(1, "kiri", 0.0), (2, "kanan", 1.0)]
    assert v2["board"]["reason"] == "Yang di kanan tanpa helm"
    assert v2["board"]["detail"].startswith("Minta ia memakai helm.")

    # 2 people both missing same item -> "Keduanya tanpa ..."
    spots_2_both = view._spots(
        [
            {"id": 1, "x": 0.2, "helmet": True, "vest": False},
            {"id": 2, "x": 0.8, "helmet": True, "vest": False},
        ]
    )
    assert view._point_out(spots_2_both, ["vest"]) == ("Keduanya tanpa rompi", "Minta mereka memakai rompi.")

    # 2 people missing different items -> mentions both sides + "melengkapi APD."
    spots_2_diff = view._spots(
        [
            {"id": 1, "x": 0.2, "helmet": False, "vest": True},
            {"id": 2, "x": 0.8, "helmet": True, "vest": False},
        ]
    )
    assert view._point_out(spots_2_diff, ["helmet", "vest"]) == (
        "Yang di kiri tanpa helm, yang di kanan tanpa rompi",
        "Minta mereka melengkapi APD.",
    )

    # 3 people: middle violator and all three violators
    s3 = make_store()
    send_detection(
        s3,
        [
            {"id": 1, "x": 0.15, "helmet": True, "vest": True},
            {"id": 2, "x": 0.5, "helmet": True, "vest": False, "violation_s": 4.0},
            {"id": 3, "x": 0.85, "helmet": True, "vest": True},
        ],
        node="zoneA",
        cls="TANPA_ROMPI",
    )
    send_status(s3, "WARNING", node="zoneA", missing=["vest"], person_count=3, cls="tanpa_rompi")
    v3 = view.build(s3.latest(), "zoneA", T)
    assert_json_safe(v3)
    assert [p["side"] for p in v3["people"]] == ["kiri", "tengah", "kanan"]
    assert v3["board"]["reason"] == "Yang di tengah tanpa rompi"

    spots_3_all = view._spots(
        [
            {"id": 1, "x": 0.1, "helmet": False, "vest": True},
            {"id": 2, "x": 0.5, "helmet": False, "vest": True},
            {"id": 3, "x": 0.9, "helmet": False, "vest": True},
        ]
    )
    assert view._point_out(spots_3_all, ["helmet"]) == ("Semuanya tanpa helm", "Minta mereka memakai helm.")

    # 4 people: 2 violators (no "di " prefix for 4+ people)
    s4 = make_store()
    send_detection(
        s4,
        [
            {"id": 1, "x": 0.1, "helmet": True, "vest": True},
            {"id": 2, "x": 0.35, "helmet": False, "vest": True},
            {"id": 3, "x": 0.65, "helmet": True, "vest": True},
            {"id": 4, "x": 0.9, "helmet": True, "vest": False},
        ],
        cls="TANPA_HELM",
    )
    send_status(s4, "DENIED", missing=["helmet", "vest"], person_count=4, cls="tanpa_helm")
    v4 = view.build(s4.latest(), "gate1", T)
    assert_json_safe(v4)
    assert [p["side"] for p in v4["people"]] == [
        "paling kiri",
        "nomor 2 dari kiri",
        "nomor 3 dari kiri",
        "paling kanan",
    ]
    assert v4["board"]["reason"] == "Yang nomor 2 dari kiri tanpa helm, yang paling kanan tanpa rompi"
    assert v4["board"]["detail"].startswith("Minta mereka melengkapi APD.")

    # 4 people: 3 violators -> count summary instead of listing 3 positions
    spots_4_three = view._spots(
        [
            {"id": 1, "x": 0.1, "helmet": False, "vest": True},
            {"id": 2, "x": 0.35, "helmet": False, "vest": True},
            {"id": 3, "x": 0.65, "helmet": False, "vest": True},
            {"id": 4, "x": 0.9, "helmet": True, "vest": True},
        ]
    )
    assert view._point_out(spots_4_three, ["helmet"]) == ("3 dari 4 orang belum lengkap", "Minta mereka memakai helm.")

    # Mismatch with ESP32 missing or missing x coordinates -> empty tuple
    assert view._point_out(spots_4_three, ["vest"]) == ("", "")
    spots_no_x = view._spots([{"id": 1, "helmet": True, "vest": True}, {"id": 2, "helmet": False, "vest": True}])
    assert [p["side"] for p in spots_no_x] == ["", ""]
    assert view._point_out(spots_no_x, ["helmet"]) == ("", "")


def test_health_sentences_all_states():
    # Newly opened, broker down -> waiting to connect to broker
    s = make_store(started=T)
    assert view.health(s.latest(), "gate1", T + 2, broker=False) == {
        "tone": "wait",
        "text": "Menyambung ke broker",
    }
    # After CONNECT_S, broker down -> broker disconnected
    assert view.health(s.latest(), "gate1", T + view.CONNECT_S, broker=False) == {
        "tone": "bad",
        "text": "Broker terputus, cek internet",
    }

    # Newly opened, broker ok (or sim=None), no data yet -> waiting for camera and ESP32
    assert view.health(s.latest(), "gate1", T + 2, broker=True) == {
        "tone": "wait",
        "text": "Menunggu kamera dan ESP32",
    }
    assert view.health(s.latest(), "gate1", T + 2, broker=None) == {
        "tone": "wait",
        "text": "Menunggu kamera dan ESP32",
    }

    # After wait, neither camera nor ESP32 connected
    assert view.health(s.latest(), "gate1", T + view.CONNECT_S + 1, broker=True) == {
        "tone": "bad",
        "text": "Kamera dan ESP32 tidak terhubung",
    }

    # Camera live, ESP32 missing (after wait) or OFFLINE -> ESP32 disconnected
    s_cam = make_store(started=T - 30)
    send_heartbeat(s_cam, now=T)
    send_detection(s_cam, [], now=T)
    assert view.health(s_cam.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "ESP32 tidak terhubung",
    }
    send_status(s_cam, "OFFLINE", now=T)
    assert view.health(s_cam.latest(), "gate1", T, broker=None) == {
        "tone": "bad",
        "text": "ESP32 tidak terhubung",
    }

    # ESP32 connected, camera missing -> camera not sending data
    s_board = make_store(started=T - 30)
    send_status(s_board, "IDLE", now=T)
    assert view.health(s_board.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "Kamera tidak mengirim data",
    }

    # Camera live and ESP32 connected, but ESP32 in FAULT -> ESP32 hasn't received camera data
    s_fault = make_store(started=T - 30)
    send_heartbeat(s_fault, now=T)
    send_detection(s_fault, [], now=T)
    send_status(s_fault, "FAULT", now=T)
    assert view.health(s_fault.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "ESP32 belum menerima data kamera",
    }

    # Normal: both camera and ESP32 live
    s_ok = make_store(started=T - 30)
    send_heartbeat(s_ok, now=T)
    send_detection(s_ok, [], now=T)
    send_status(s_ok, "IDLE", now=T)
    h = view.health(s_ok.latest(), "gate1", T, broker=True)
    assert_json_safe(h)
    assert h == {"tone": "ok", "text": "Kamera dan ESP32 tersambung"}


def test_dark_threshold_at_0_15():
    assert view.DARK == 0.15
    for brightness, expected in ((0.0, True), (0.149, True), (0.15, False), (0.151, False), (0.5, False)):
        s = make_store()
        send_detection(s, [], now=T, brightness=brightness)
        v = view.build(s.latest(), "gate1", T)
        assert_json_safe(v)
        assert v["dark"] is expected, f"brightness={brightness} gave dark={v['dark']}, expected {expected}"

    # Stale detection cannot be marked dark
    s_stale = make_store()
    send_detection(s_stale, [], now=T, brightness=0.05)
    assert view.build(s_stale.latest(), "gate1", T + view.DETECTION_STALE_S + 0.5)["dark"] is False


def test_store_version_recent_order_limit_since_and_summary():
    s = make_store(started=T)
    assert s.version == 0
    for i in range(RECENT_EVENTS + 15):
        node = "gate1" if i % 2 == 0 else "zoneA"
        s.ingest(node, "event", {"type": "denied" if node == "gate1" else "warning", "missing": ["helmet"]}, now=T + i)
    assert s.version == RECENT_EVENTS + 15

    snap = s.latest()
    assert len(snap["recent"]) == RECENT_EVENTS
    # Newest event is first
    rxs = [e["_rx"] for e in snap["recent"]]
    assert rxs == sorted(rxs, reverse=True)
    assert rxs[0] == T + RECENT_EVENTS + 14

    # view.recent filters by node, keeps newest first, enforces default and custom limit
    rec_gate = view.recent(snap["recent"], "gate1")
    assert len(rec_gate) == view.MAX_RECENT
    expected_times = [
        time.strftime("%H.%M.%S", time.localtime(e["_rx"]))
        for e in snap["recent"]
        if e["node"] == "gate1"
    ][: view.MAX_RECENT]
    assert [r["time"] for r in rec_gate] == expected_times
    assert len(view.recent(snap["recent"], "zoneA", limit=3)) == 3
    assert_json_safe(rec_gate)

    # `since` matches formatted started timestamp
    v = view.build(snap, "gate1", T + 100)
    assert v["since"] == time.strftime("%H.%M", time.localtime(T))
    assert_json_safe(v)

    # view.summary across states
    s_sum = make_store()
    assert view.summary(s_sum.latest(), "gate1", T) == {"tone": "off", "label": "Belum ada data", "reason": ""}
    send_status(s_sum, "DENIED", now=T, node="gate1", missing=["helmet"])
    assert view.summary(s_sum.latest(), "gate1", T) == {
        "tone": "stop",
        "label": "Ditolak",
        "reason": "Helm tidak dipakai",
    }
    send_status(s_sum, "WARNING", now=T, node="zoneA", missing=["vest"])
    assert view.summary(s_sum.latest(), "zoneA", T) == {
        "tone": "warn",
        "label": "Peringatan",
        "reason": "Rompi tidak dipakai",
    }
    send_status(s_sum, "NORMAL", now=T, node="zoneA", missing=["helmet"])
    assert view.summary(s_sum.latest(), "zoneA", T) == {"tone": "ok", "label": "Aman", "reason": ""}
    assert view.summary(s_sum.latest(), "gate1", T + 30) == {"tone": "off", "label": "ESP32 putus", "reason": ""}


def test_recap_empty_and_single_event():
    empty_snap = make_store().snapshot()

    def check_empty(_path):
        for span in ("sesi", "hari", "7", "30", "semua"):
            out = recap.recap(empty_snap, sim=False, span=span, nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=T)
            assert_json_safe(out)
            assert out["total"] == 0 and out["count"] == 0 and out["log"] == [] and out["durations"] == []
            assert out["title"].startswith("Belum ada kejadian")
            if span == "sesi":
                assert "session" in out and all(v is None for v in out["session"]["comply"])
            else:
                assert len(out["chart"]["labels"]) == 24
                assert sum(sum(v) for v in out["chart"]["kinds"].values()) == 0

    with_temp_event_csv(None, check_empty)

    # Single granted event (0 violations, 1 logged event)
    ts = pd.Timestamp.fromtimestamp(T)
    granted_row = (ts.strftime("%Y-%m-%d %H:%M:%S"), "gate1", "granted", 0, "", 1, 0.0)

    def check_granted(_path):
        out = recap.recap(empty_snap, sim=False, span="30", nodes=["gate1"], titles=NODE_TITLE, now=T)
        assert_json_safe(out)
        assert out["total"] == 0 and out["count"] == 1 and len(out["log"]) == 1
        assert out["title"].startswith("Tidak ada pelanggaran")
        assert out["lines"] == ["1 kejadian tercatat."]

    with_temp_event_csv([granted_row], check_granted)

    # Single violation event
    denied_row = (ts.strftime("%Y-%m-%d %H:%M:%S"), "gate1", "denied", 2, "helmet", 1, 0.0)

    def check_denied(_path):
        out = recap.recap(empty_snap, sim=False, span="30", nodes=["gate1"], titles=NODE_TITLE, now=T)
        assert_json_safe(out)
        assert out["total"] == 1 and out["count"] == 1 and len(out["log"]) == 1
        assert out["title"].startswith("1 pelanggaran") and "helm" in out["title"].lower()
        assert not any(line.startswith("Paling ramai") for line in out["lines"])
        assert any("1 kali ditolak" in line for line in out["lines"])
        assert sum(sum(v) for v in out["chart"]["kinds"].values()) == 1

    with_temp_event_csv([denied_row], check_denied)


def test_recap_thousands_of_events_span_node_filters_and_hourly_sum():
    # Build 2,400 unique events spread over 40 days across both nodes (60 per day)
    now_ts = time.mktime(time.strptime("2026-12-25 16:00:00", "%Y-%m-%d %H:%M:%S"))
    base = pd.Timestamp.fromtimestamp(now_ts)
    rows = []
    missings = ("helmet", "vest", "helmet+vest")
    for i in range(2400):
        day_offset = i % 40  # 0 (today) .. 39 days ago
        slot = i // 40       # 0 .. 59 unique per day
        # Spread across hours 00..15 for today (<= 16:00) and 00..23 for earlier days
        hour = (slot * 7) % (16 if day_offset == 0 else 24)
        minute = slot % 60
        sec = (slot * 13) % 60
        t = (base.normalize() - pd.Timedelta(days=day_offset)) + pd.Timedelta(hours=hour, minutes=minute, seconds=sec)
        node = "gate1" if i % 2 == 0 else "zoneA"
        etype = "denied" if node == "gate1" else ("alarm" if i % 3 != 0 else "warning")
        miss = missings[i % 3]
        rows.append((t.strftime("%Y-%m-%d %H:%M:%S"), node, etype, 2, miss, 1, 8.0 if etype == "alarm" else 0.0))

    empty_snap = make_store().snapshot()

    def check_many(_path):
        counts = {}
        for span in ("hari", "7", "30", "semua"):
            out = recap.recap(empty_snap, sim=False, span=span, nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=now_ts)
            assert_json_safe(out)
            counts[span] = out["count"]
            # Hourly sum must equal total violations
            hourly_sum = sum(sum(v) for v in out["chart"]["kinds"].values())
            assert hourly_sum == out["total"], f"span={span}: hourly_sum={hourly_sum} != total={out['total']}"
            # Verify against events_table directly
            df = recap.events_table(empty_snap, sim=False, span=span, nodes=["gate1", "zoneA"], now=base)
            expected_violations = int(df["type"].isin(history.VIOLATIONS).sum())
            assert hourly_sum == expected_violations
            assert len(out["log"]) == min(recap.LOG_ROWS, out["count"])

        assert 0 < counts["hari"] < counts["7"] < counts["30"] < counts["semua"] == 2400

        # Node filter splits cleanly
        g = recap.recap(empty_snap, sim=False, span="semua", nodes=["gate1"], titles=NODE_TITLE, now=now_ts)
        z = recap.recap(empty_snap, sim=False, span="semua", nodes=["zoneA"], titles=NODE_TITLE, now=now_ts)
        assert g["count"] + z["count"] == counts["semua"]
        assert all(row["node"] == NODE_TITLE["gate1"] for row in g["log"])
        assert all(row["node"] == NODE_TITLE["zoneA"] for row in z["log"])

        # CSV export matches hourly sum and row count
        df_30 = recap.events_table(empty_snap, sim=False, span="30", nodes=["gate1", "zoneA"], now=base)
        hcsv = recap.hours_csv(df_30)
        parsed = list(csv.DictReader(io.StringIO(hcsv)))
        assert len(parsed) == 24
        assert list(parsed[0].keys()) == ["jam", "Helm", "Rompi", "Helm dan rompi", "Total"]
        grand = 0
        for r in parsed:
            row_sum = int(r["Helm"]) + int(r["Rompi"]) + int(r["Helm dan rompi"])
            assert row_sum == int(r["Total"])
            grand += row_sum
        assert grand == int(df_30["type"].isin(history.VIOLATIONS).sum())

        event_csv = df_30.to_csv(index=False)
        event_rows = list(csv.DictReader(io.StringIO(event_csv)))
        assert len(event_rows) == len(df_30)

    with_temp_event_csv(rows, check_many)

    # Session ("sesi") span filters to last HISTORY_S from snap["events"] only
    s = make_store(started=T - 3600)
    s.ingest("gate1", "event", {"type": "denied", "missing": ["helmet"]}, now=T - 120)
    s.ingest("zoneA", "event", {"type": "alarm", "missing": ["vest"]}, now=T - 60)
    s.ingest("gate1", "detection", {"persons": [{"id": 1, "helmet": True, "vest": True}]}, now=T - 60)
    snap = s.snapshot()
    # Inject an older event beyond HISTORY_S directly into snapshot to verify cutoff
    snap["events"].insert(0, {"node": "gate1", "type": "denied", "missing": ["helmet"], "_rx": T - 2400})
    out_sesi = recap.recap(snap, sim=False, span="sesi", nodes=["gate1"], titles=NODE_TITLE, now=T)
    assert_json_safe(out_sesi)
    assert out_sesi["count"] == 1 and out_sesi["total"] == 1
    assert sum(sum(v) for v in out_sesi["session"]["kinds"].values()) == 1


def test_disconnected_cleared_events_not_counted_as_duration():
    now_ts = time.mktime(time.strptime("2026-12-25 10:10:00", "%Y-%m-%d %H:%M:%S"))
    rows = [
        # 1) Orphan cleared with no prior warning/alarm -> must NOT produce a duration
        ("2026-12-25 10:00:05", "zoneA", "cleared", 0, "", 1, 0.0),
        # 2) warning -> fault -> recovered -> cleared -> cut, cleared NOT counted
        ("2026-12-25 10:01:03", "zoneA", "warning", 1, "helmet", 1, 3.0),
        ("2026-12-25 10:01:06", "zoneA", "fault", 3, "", 0, 0.0),
        ("2026-12-25 10:01:10", "zoneA", "recovered", 0, "", 1, 0.0),
        ("2026-12-25 10:01:20", "zoneA", "cleared", 0, "", 1, 0.0),
        # 3) warning -> recovered (without fault) -> cleared -> cut, cleared NOT counted
        ("2026-12-25 10:02:03", "zoneA", "warning", 1, "vest", 1, 3.0),
        ("2026-12-25 10:02:05", "zoneA", "recovered", 0, "", 1, 0.0),
        ("2026-12-25 10:02:15", "zoneA", "cleared", 0, "", 1, 0.0),
    ]
    empty_snap = make_store().snapshot()

    def check_cut_only(_path):
        out = recap.recap(empty_snap, sim=False, span="30", nodes=["zoneA"], titles=NODE_TITLE, now=now_ts)
        assert_json_safe(out)
        assert out["durations"] == [], f"disconnected cleared events leaked into durations: {out['durations']}"
        assert out["cut"] == 2

    with_temp_event_csv(rows, check_cut_only)

    # Add one clean episode at the end -> only that episode should count
    rows_with_valid = rows + [
        ("2026-12-25 10:04:03", "zoneA", "warning", 1, "helmet", 1, 3.0),
        ("2026-12-25 10:04:08", "zoneA", "alarm", 2, "helmet", 1, 8.0),
        ("2026-12-25 10:04:12", "zoneA", "cleared", 0, "", 1, 0.0),  # 12s duration -> "8–15" bin
    ]

    def check_with_valid(_path):
        out = recap.recap(empty_snap, sim=False, span="30", nodes=["zoneA"], titles=NODE_TITLE, now=now_ts)
        assert_json_safe(out)
        assert out["cut"] == 2
        bins = {d["label"]: d["n"] for d in out["durations"]}
        assert sum(bins.values()) == 1 and bins["8–15"] == 1

    with_temp_event_csv(rows_with_valid, check_with_valid)


def test_model_page_missing_and_present_metrics():
    s = make_store(started=T - 600)
    # Feed predictions with a class change and a gap > MAX_HOLD_S
    for dt, cls in ((0, "PATUH"), (1, "PATUH"), (2, "TANPA_HELM"), (10, "TANPA_HELM")):
        s.ingest(
            "gate1",
            "detection",
            {"persons": [], "prediction": {"cls": cls, "conf": 0.9}, "frame_brightness": 0.5},
            now=T - 30 + dt,
        )
    send_status(s, "IDLE", now=T - 20)
    snap = s.snapshot()

    # Missing metrics.json -> ready=False, still valid JSON with session series
    missing = view.load_metrics(Path("nonexistent-metrics-file.json"))
    assert missing == {}
    page_missing = recap.model_page(missing, snap, ["gate1", "zoneA"], NODE_TITLE, T)
    assert_json_safe(page_missing)
    assert page_missing["ready"] is False
    assert len(page_missing["session"]["nodes"]) == 2
    assert len(page_missing["session"]["nodes"][0]["runs"]) == 3  # PATUH, TANPA_HELM, gap -> TANPA_HELM

    # Present metrics.json -> ready=True and populated fields
    real_metrics = view.load_metrics()
    if real_metrics:
        page_ready = recap.model_page(real_metrics, snap, ["gate1", "zoneA"], NODE_TITLE, T)
        assert_json_safe(page_ready)
        assert page_ready["ready"] is True
        assert page_ready["title"].startswith("Model benar pada")
        assert len(page_ready["classes"]) == len(page_ready["matrix"]) == len(page_ready["recall"])
        assert len(page_ready["compare"]) >= 1


def test_sim_past_helpers_and_special_scenes():
    # past_events determinism, sorting, time bounds, and days=0
    e1 = past_events(T, days=14)
    e2 = past_events(T, days=14)
    assert e1 == e2 and len(e1) > 0
    assert [e["_rx"] for e in e1] == sorted(e["_rx"] for e in e1)
    assert past_events(T, days=0) == []
    midnight = T - (T - time.timezone) % 86400
    assert all(midnight - 14 * 86400 <= e["_rx"] <= midnight + 300 for e in e1)
    assert all({"node", "type", "_rx", "missing", "person_count", "duration_s"} <= set(e) for e in e1)

    # past_people determinism and shape
    for node in ("gate1", "zoneA"):
        p1 = past_people(node, T)
        p2 = past_people(node, T)
        assert p1 == p2
        assert all(isinstance(p, tuple) and len(p) == 2 and all(isinstance(b, bool) for b in p) for p in p1)

    # SCENES: ramai, gelap, esp32, server
    for key in ("ramai", "gelap", "esp32", "server"):
        assert key in SCENES

    s = make_store(started=T - 30)
    sim = Simulator(s, backfill_s=0)
    sim.stop()
    sim.thread.join()

    now = T
    # ramai -> 4 people, 2 violators pointed out by side
    sim.scene = "ramai"
    now += 1.0
    sim._tick(now)
    v_ramai = view.build(s.latest(), "gate1", now)
    assert_json_safe(v_ramai)
    assert len(v_ramai["people"]) == 4
    assert [p["side"] for p in v_ramai["people"]] == [
        "paling kiri",
        "nomor 2 dari kiri",
        "nomor 3 dari kiri",
        "paling kanan",
    ]
    assert "nomor 2 dari kiri" in v_ramai["board"]["reason"] and "paling kanan" in v_ramai["board"]["reason"]

    # gelap -> dark flag True
    sim.scene = "gelap"
    now += 1.0
    sim._tick(now)
    v_dark = view.build(s.latest(), "gate1", now)
    assert_json_safe(v_dark)
    assert v_dark["dark"] is True

    # esp32 -> OFFLINE and health reports ESP32 disconnected
    sim.scene = "esp32"
    now += 1.0
    sim._tick(now)
    snap_esp = s.latest()
    v_esp = view.build(snap_esp, "gate1", now)
    assert_json_safe(v_esp)
    assert v_esp["board"]["tone"] == "off"
    assert view.health(snap_esp, "gate1", now, broker=None) == {"tone": "bad", "text": "ESP32 tidak terhubung"}

    # server -> after FAILSAFE_S, ESP32 reports FAULT and health reports camera stopped
    sim.scene = "server"
    for _ in range(int(rules.FAILSAFE_S) + 2):
        now += 1.0
        sim._tick(now)
    snap_srv = s.latest()
    v_srv = view.build(snap_srv, "gate1", now)
    assert_json_safe(v_srv)
    assert v_srv["board"]["tone"] == "fault"
    assert view.health(snap_srv, "gate1", now, broker=None) == {"tone": "bad", "text": "Kamera tidak mengirim data"}


def test_nan_in_prediction_does_not_break_json():
    """Public MQTT payloads may contain NaN/Inf (Python json.loads accepts them); build() must stay allow_nan=False safe."""
    s = make_store()
    s.ingest(
        "gate1",
        "detection",
        {
            "persons": [{"id": 1, "x": 0.5, "helmet": True, "vest": True, "violation_s": float("nan")}],
            "prediction": {
                "cls": "PATUH",
                "conf": 0.9,
                "model": "logistic_regression",
                "violation_s": float("nan"),
                "probs": {"PATUH": float("nan"), "TANPA_HELM": 0.1},
            },
            "frame_brightness": 0.5,
        },
        now=T,
    )
    out = view.build(s.latest(), "gate1", T)
    assert_json_safe(out)


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS {name}")
        except Exception as exc:
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc()
    print(f"{len(tests) - failed}/{len(tests)} tests passed")
    sys.exit(1 if failed else 0)

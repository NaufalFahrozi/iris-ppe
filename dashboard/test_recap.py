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
from store import RECENT_EVENTS, Store  # noqa: E402

import history  # noqa: E402
import recap  # noqa: E402
import rules  # noqa: E402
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
    assert view.side_names(4) == ["nomor 1 dari kiri", "nomor 2 dari kiri", "nomor 3 dari kiri", "nomor 4 dari kiri"]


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
    assert v2["board"]["reason"] == "Orang di kanan gambar tanpa helm"
    assert v2["board"]["detail"].startswith("Minta ia memakai helm.")

    # 2 people both missing same item -> "Keduanya tanpa ..."
    spots_2_both = view._spots(
        [
            {"id": 1, "x": 0.2, "helmet": True, "vest": False},
            {"id": 2, "x": 0.8, "helmet": True, "vest": False},
        ]
    )
    assert view._point_out(spots_2_both, ["vest"]) == ("Keduanya tanpa rompi", "memakai rompi")

    # 2 people missing different items -> mentions both sides + "melengkapi APD."
    spots_2_diff = view._spots(
        [
            {"id": 1, "x": 0.2, "helmet": False, "vest": True},
            {"id": 2, "x": 0.8, "helmet": True, "vest": False},
        ]
    )
    assert view._point_out(spots_2_diff, ["helmet", "vest"]) == (
        "Di kiri gambar tanpa helm, di kanan tanpa rompi",
        "melengkapi APD",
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
    assert v3["board"]["reason"] == "Orang di tengah gambar tanpa rompi"
    assert v3["board"]["detail"] == "Hubungi pengawas zona. Orangnya keluar dulu, lalu memakai rompi."

    spots_3_all = view._spots(
        [
            {"id": 1, "x": 0.1, "helmet": False, "vest": True},
            {"id": 2, "x": 0.5, "helmet": False, "vest": True},
            {"id": 3, "x": 0.9, "helmet": False, "vest": True},
        ]
    )
    assert view._point_out(spots_3_all, ["helmet"]) == ("Semuanya tanpa helm", "memakai helm")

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
        "nomor 1 dari kiri",
        "nomor 2 dari kiri",
        "nomor 3 dari kiri",
        "nomor 4 dari kiri",
    ]
    assert v4["board"]["reason"] == "Nomor 2 dari kiri tanpa helm, nomor 4 dari kiri tanpa rompi"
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
    assert view._point_out(spots_4_three, ["helmet"]) == ("3 dari 4 orang belum lengkap", "memakai helm")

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
        "text": "Menunggu kamera dan alat gerbang",
    }
    assert view.health(s.latest(), "gate1", T + 2, broker=None) == {
        "tone": "wait",
        "text": "Menunggu kamera dan alat gerbang",
    }

    # After wait, neither camera nor ESP32 connected
    assert view.health(s.latest(), "gate1", T + view.CONNECT_S + 1, broker=True) == {
        "tone": "bad",
        "text": "Kamera dan alat gerbang terputus",
    }

    # Camera live, ESP32 missing (after wait) or OFFLINE -> ESP32 disconnected
    s_cam = make_store(started=T - 30)
    send_heartbeat(s_cam, now=T)
    send_detection(s_cam, [], now=T)
    assert view.health(s_cam.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "Alat gerbang terputus",
    }
    send_status(s_cam, "OFFLINE", now=T)
    assert view.health(s_cam.latest(), "gate1", T, broker=None) == {
        "tone": "bad",
        "text": "Alat gerbang terputus",
    }

    # ESP32 connected, camera missing -> camera not sending data
    s_board = make_store(started=T - 30)
    send_status(s_board, "IDLE", now=T)
    assert view.health(s_board.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "Kamera mati, alat tersambung",
    }

    # Camera live and ESP32 connected, but ESP32 in FAULT -> ESP32 hasn't received camera data
    s_fault = make_store(started=T - 30)
    send_heartbeat(s_fault, now=T)
    send_detection(s_fault, [], now=T)
    send_status(s_fault, "FAULT", now=T)
    assert view.health(s_fault.latest(), "gate1", T, broker=True) == {
        "tone": "bad",
        "text": "Data kamera tidak sampai ke alat gerbang",
    }

    # Normal: both camera and ESP32 live
    s_ok = make_store(started=T - 30)
    send_heartbeat(s_ok, now=T)
    send_detection(s_ok, [], now=T)
    send_status(s_ok, "IDLE", now=T)
    h = view.health(s_ok.latest(), "gate1", T, broker=True)
    assert_json_safe(h)
    assert h == {"tone": "ok", "text": "Kamera dan alat tersambung"}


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
    assert view.summary(s_sum.latest(), "gate1", T + 30) == {"tone": "off", "label": "Terputus", "reason": ""}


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
        assert not any(line.startswith("Pelanggaran terbanyak") for line in out["lines"])
        assert out["lines"][0] == "1 ditolak di gerbang."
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
        for span in ("hari", "kemarin", "7", "30", "semua"):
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
        assert sum(bins.values()) == 1 and bins["8–14"] == 1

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
        "nomor 1 dari kiri",
        "nomor 2 dari kiri",
        "nomor 3 dari kiri",
        "nomor 4 dari kiri",
    ]
    assert v_ramai["board"]["reason"] == "4 orang belum lengkap"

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
    assert view.health(snap_esp, "gate1", now, broker=None) == {"tone": "bad", "text": "2 alat terputus"}

    # server -> after FAILSAFE_S, ESP32 reports FAULT and health reports camera stopped
    sim.scene = "server"
    for _ in range(int(rules.FAILSAFE_S) + 2):
        now += 1.0
        sim._tick(now)
    snap_srv = s.latest()
    v_srv = view.build(snap_srv, "gate1", now)
    assert_json_safe(v_srv)
    assert v_srv["board"]["tone"] == "fault"
    assert view.health(snap_srv, "gate1", now, broker=None) == {"tone": "bad", "text": "Kamera mati, alat tersambung"}


def test_recap_findings_rules_and_limits():
    now_ts = time.mktime(time.strptime("2026-12-25 14:30:00", "%Y-%m-%d %H:%M:%S"))
    rows = [
        # 5 events all on ONE day -> must NOT qualify as multi-day finding
        ("2026-12-24 09:05:00", "gate1", "denied", 2, "vest", 1, 0.0),
        ("2026-12-24 09:10:00", "gate1", "denied", 2, "vest", 1, 0.0),
        ("2026-12-24 09:15:00", "gate1", "denied", 2, "vest", 1, 0.0),
        ("2026-12-24 09:20:00", "gate1", "denied", 2, "vest", 1, 0.0),
        ("2026-12-24 09:25:00", "gate1", "denied", 2, "vest", 1, 0.0),
        # 4 events across 3 days at zoneA 07:xx (1 is helmet+vest -> counts in BOTH helmet and vest)
        ("2026-12-21 07:10:00", "zoneA", "alarm", 2, "helmet", 1, 8.0),
        ("2026-12-22 07:15:00", "zoneA", "alarm", 2, "helmet+vest", 1, 8.0),
        ("2026-12-24 07:20:00", "zoneA", "alarm", 2, "helmet", 1, 8.0),
        ("2026-12-25 07:25:00", "zoneA", "alarm", 2, "helmet", 1, 8.0),
        # 3 events across 2 days at zoneA 07:xx missing vest (2 vest + 1 helmet+vest above = 3 vest across 3 days!)
        ("2026-12-23 07:30:00", "zoneA", "alarm", 2, "vest", 1, 8.0),
        ("2026-12-24 07:35:00", "zoneA", "alarm", 2, "vest", 1, 8.0),
        # 3 events across 2 days at gate1 16:xx missing helmet (3rd finding -> cut off at limit=2)
        ("2026-12-22 16:05:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-23 16:10:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-23 16:15:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        # warning (not alarm) must NOT count in violations or findings
        ("2026-12-22 11:00:00", "zoneA", "warning", 1, "helmet", 1, 3.0),
        ("2026-12-23 11:00:00", "zoneA", "warning", 1, "helmet", 1, 3.0),
        ("2026-12-24 11:00:00", "zoneA", "warning", 1, "helmet", 1, 3.0),
    ]
    empty_snap = make_store().snapshot()

    def check(_path):
        out = recap.recap(empty_snap, sim=False, span="7", nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=now_ts)
        assert_json_safe(out)
        fs = out["findings"]
        assert len(fs) == 3, f"expected 3 findings (capped at 4), got {len(fs)}"
        assert fs[0]["node"] == "zoneA" and fs[0]["apd"] == "helmet" and fs[0]["hour"] == 7 and fs[0]["count"] == 4
        assert fs[0]["days_hit"] == 4
        assert "Zona kerja A" not in fs[0]["summary"] and "helm" not in fs[0]["summary"].lower()
        assert fs[1]["node"] == "zoneA" and fs[1]["apd"] == "vest" and fs[1]["count"] == 3 and fs[1]["days_hit"] == 3
        assert fs[2]["node"] == "gate1" and fs[2]["apd"] == "helmet" and fs[2]["hour"] == 16 and fs[2]["count"] == 3

        # Shelf counts: sum of all recesses == missing_total; helmet+vest counts in BOTH helmet & vest;
        # violations_total remains the count of violation events (14 events, 1 with both -> 15 recesses).
        shelves = out["shelves"]
        assert [s["node"] for s in shelves] == ["zoneA", "gate1"]
        recess_sum = sum(h["helmet"] + h["vest"] for s in shelves for h in s["hours"])
        assert out["violations_total"] == 14
        assert out["missing_total"] == 15 and recess_sum == 15
        z7 = next(h for h in shelves[0]["hours"] if h["hour"] == 7)
        assert z7["helmet"] == 4 and z7["vest"] == 3

        # Drawer query by location + hour returns exact events at that shelf row
        drawer_z7 = recap.recap(empty_snap, sim=False, span="7", nodes=["zoneA"], titles=NODE_TITLE, now=now_ts, hour=7)
        assert drawer_z7["violations_total"] == 6 and all(r["node"] == "zoneA" and r["hour"] == 7 for r in drawer_z7["violations"])

        # Single-day span (kemarin) filters cleanly
        out_yest = recap.recap(empty_snap, sim=False, span="kemarin", nodes=["gate1"], titles=NODE_TITLE, now=now_ts)
        assert len(out_yest["findings"]) == 1 and out_yest["findings"][0]["apd"] == "vest"
        assert out_yest["findings"][0]["count"] == 5 and all(not h["pending"] for h in out_yest["shelves"][0]["hours"])
        # Today marks future hours (> 14) as pending on the shelf
        out_today = recap.recap(empty_snap, sim=False, span="hari", nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=now_ts)
        assert any(h["pending"] for h in out_today["shelves"][0]["hours"])

    with_temp_event_csv(rows, check)


def test_recap_compare_partial_day_and_no_prior_data():
    now_ts = time.mktime(time.strptime("2026-12-25 12:00:00", "%Y-%m-%d %H:%M:%S"))
    rows = [
        # Today before 12:00: 2 denied, 2 granted
        ("2026-12-25 08:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-25 10:00:00", "gate1", "denied", 2, "vest", 1, 0.0),
        ("2026-12-25 09:00:00", "gate1", "granted", 0, "", 1, 0.0),
        ("2026-12-25 11:00:00", "gate1", "granted", 0, "", 1, 0.0),
        # Yesterday before 12:00: 1 denied (included in partial-day compare)
        ("2026-12-24 08:30:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        # Yesterday AFTER 12:00: 3 denied (must NOT be counted when comparing today up to 12:00!)
        ("2026-12-24 15:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-24 16:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-24 17:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        # Prior 7-day window (Dec 12..Dec 18 12:00): 1 denied + 3 granted before Dec 18 12:00
        ("2026-12-15 08:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-15 09:00:00", "gate1", "granted", 0, "", 1, 0.0),
        ("2026-12-18 10:00:00", "gate1", "granted", 0, "", 1, 0.0),
        ("2026-12-18 11:00:00", "gate1", "granted", 0, "", 1, 0.0),
        # Dec 18 AFTER 12:00: 2 denied (must NOT be counted in fair 7-day comparison!)
        ("2026-12-18 14:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
        ("2026-12-18 15:00:00", "gate1", "denied", 2, "helmet", 1, 0.0),
    ]
    empty_snap = make_store().snapshot()

    def check(_path):
        # Today vs yesterday up to 12:00
        today = recap.recap(empty_snap, sim=False, span="hari", nodes=["gate1"], titles=NODE_TITLE, now=now_ts)["compare"]
        assert today["total"] == 2 and today["prev_total"] == 1
        assert "kemarin jam segini 1" in today["short"]
        assert "membaik" not in today["short"].lower() and "memburuk" not in today["short"].lower()

        # 7 days vs prior 7 days (up to Dec 18 12:00)
        w7 = recap.recap(empty_snap, sim=False, span="7", nodes=["gate1"], titles=NODE_TITLE, now=now_ts)["compare"]
        assert w7["total"] == 6 and w7["prev_total"] == 1
        assert w7["gate_denied"] == 6 and w7["gate_total"] == 8 and w7["gate_pct"] == 75
        assert w7["prev_gate_denied"] == 1 and w7["prev_gate_total"] == 4 and w7["prev_gate_pct"] == 25
        assert "Ditolak di gerbang 75%, sebelumnya 25%" in w7["extra"]
        assert "membaik" not in (w7["short"] + w7["extra"]).lower()
        assert "memburuk" not in (w7["short"] + w7["extra"]).lower()

        # 14 days has NO prior 14-day data -> must NOT compare
        w14 = recap.recap(empty_snap, sim=False, span="14", nodes=["gate1"], titles=NODE_TITLE, now=now_ts)["compare"]
        assert w14["prev_total"] is None and w14["short"] == f"{w14['total']} pelanggaran" and w14["extra"] == ""

        # part=sore on kemarin picks only >= 15:00 events (3 denied)
        sore = recap.recap(empty_snap, sim=False, span="kemarin", nodes=["gate1"], titles=NODE_TITLE, now=now_ts, part="sore")
        assert sore["violations_total"] == 3 and all(r["hour"] >= 15 for r in sore["violations"])

    with_temp_event_csv(rows, check)


def test_model_page_extra_fields_and_incomplete_metrics():
    snap = make_store(started=T - 60).snapshot()
    # Incomplete matrix shape -> ready=False
    bad = {"selected_model": "lr", "models": {"lr": {"report": {"PATUH": {"recall": 1.0}}, "confusion_matrix": [[1, 2]]}}}
    assert recap.model_page(bad, snap, ["gate1"], NODE_TITLE, T)["ready"] is False

    real_metrics = view.load_metrics()
    if real_metrics:
        mp = recap.model_page(real_metrics, snap, ["gate1", "zoneA"], NODE_TITLE, T)
        assert_json_safe(mp)
        assert mp["ready"] is True
        assert mp["total"] == 714 and mp["right"] == 577
        assert mp["bad_total"] == 506 and mp["missed"] == 45
        assert mp["ok_total"] == 208 and mp["false_alarm"] == 17
        assert mp["tested_at"] == "9 Des 2026"
        assert mp["split_same_people"] is True
        assert mp["people_count"] is None  # not hardcoded when absent from metrics.json


def test_recap_daily_history_gaps_limit_and_location():
    empty_snap = make_store().snapshot()
    now_ts = pd.Timestamp("2026-12-25 14:00:00").timestamp()

    # 1. Empty CSV -> daily_history is []
    def check_empty(_path):
        out = recap.recap(empty_snap, sim=False, span="7", nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=now_ts)
        assert_json_safe(out)
        assert out["daily_history"] == []

    with_temp_event_csv(None, check_empty)

    # 2. Sparse data with 20 days span, explicit empty gap days, 0-violation recorded day, and node differences
    rows = []
    # 20 days ago (Dec 5) -> must be clipped by 14-day limit (Dec 12..Dec 25)
    rows.append(("2026-12-05 09:00:00", "gate1", "denied", 2, "helmet", 1, 0.0))
    # Dec 12: gate1 has 2 denied, zoneA has 1 alarm
    rows.append(("2026-12-12 08:00:00", "gate1", "denied", 2, "helmet", 1, 0.0))
    rows.append(("2026-12-12 09:00:00", "gate1", "denied", 2, "vest", 1, 0.0))
    rows.append(("2026-12-12 10:00:00", "zoneA", "alarm", 2, "helmet", 1, 0.0))
    # Dec 13: NO EVENTS AT ALL -> must be has_data=False, violations=None (never 0)
    # Dec 14: gate1 has granted ONLY (0 violations, has_data=True); zoneA has NO events (has_data=False)
    rows.append(("2026-12-14 08:00:00", "gate1", "granted", 0, "", 1, 0.0))
    # Dec 18: satu sebelum dan satu sesudah jam sekarang (22.00 WITA)
    rows.append(("2026-12-18 08:00:00", "gate1", "denied", 2, "helmet", 1, 0.0))
    rows.append(("2026-12-18 23:00:00", "zoneA", "alarm", 2, "helmet", 1, 0.0))
    # Dec 24 & Dec 25: violations on both nodes
    rows.append(("2026-12-24 07:10:00", "zoneA", "alarm", 2, "helmet", 1, 0.0))
    rows.append(("2026-12-24 07:20:00", "zoneA", "alarm", 2, "vest", 1, 0.0))
    rows.append(("2026-12-25 08:00:00", "gate1", "denied", 2, "helmet+vest", 1, 0.0))

    def check_sparse(_path):
        all_out = recap.recap(empty_snap, sim=False, span="7", nodes=["gate1", "zoneA"], titles=NODE_TITLE, now=now_ts)
        assert_json_safe(all_out)
        dh = all_out["daily_history"]
        assert len(dh) == 14
        assert dh[0]["date"] == "2026-12-12" and dh[-1]["date"] == "2026-12-25"
        by_day = {d["date"]: d for d in dh}
        assert by_day["2026-12-12"]["has_data"] is True and by_day["2026-12-12"]["violations"] == 3
        assert by_day["2026-12-13"]["has_data"] is False and by_day["2026-12-13"]["violations"] is None
        assert by_day["2026-12-14"]["has_data"] is True and by_day["2026-12-14"]["violations"] == 0
        assert by_day["2026-12-24"]["violations"] == 2 and by_day["2026-12-24"]["selected"] is True
        assert by_day["2026-12-25"]["violations"] == 1 and by_day["2026-12-25"]["selected"] is True
        assert by_day["2026-12-18"]["selected"] is False
        assert sum(1 for d in dh if d["selected"]) == 7
        # 18 Des = hari terakhir masa pembanding: yang sesudah jam sekarang tidak ikut dibandingkan
        assert by_day["2026-12-18"]["violations"] == 2 and by_day["2026-12-18"]["compared"] == 1
        assert [d["date"] for d in dh if d["compared"] is not None] == ["2026-12-18"]
        assert all_out["compare"]["prev_total"] == sum(
            d["violations"] if d["compared"] is None else d["compared"]
            for d in dh if d["has_data"] and not d["selected"])

        # Filtered to zoneA only: Dec 14 has NO zoneA records -> has_data=False, violations=None
        z_out = recap.recap(empty_snap, sim=False, span="kemarin", nodes=["zoneA"], titles=NODE_TITLE, now=now_ts)
        z_by = {d["date"]: d for d in z_out["daily_history"]}
        assert z_by["2026-12-12"]["has_data"] is True and z_by["2026-12-12"]["violations"] == 1
        assert z_by["2026-12-14"]["has_data"] is False and z_by["2026-12-14"]["violations"] is None
        assert z_by["2026-12-24"]["selected"] is True and z_by["2026-12-25"]["selected"] is False
        assert z_by["2026-12-25"]["has_data"] is False and z_by["2026-12-25"]["violations"] is None

    with_temp_event_csv(rows, check_sparse)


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


def test_sim_loop_stays_out_of_daily_recap():
    # Putaran otomatis tidak membanjiri jam sekarang; keadaan yang dipilih orang tetap dihitung.
    now = pd.Timestamp("2026-12-23 09:30").to_pydatetime().timestamp()
    base = past_events(now, today=True)
    assert base[: len(past_events(now))] == past_events(now) and max(e["_rx"] for e in base) <= now
    event = {"node": "zoneA", "type": "alarm", "_rx": now - 5, "missing": ["helmet"], "person_count": 1, "duration_s": 8}
    assert max(time.localtime(e["_rx"]).tm_hour for e in base[len(past_events(now)):]) <= 9, "tidak ada kejadian dari masa depan"
    count = lambda *held: len(recap._raw_table(  # noqa: E731
        {"events": [{**event, "held": h} for h in held]}, sim=True, span="14", now=pd.Timestamp.fromtimestamp(now)))
    assert count() == count(False, False) == count(True) - 1
    s = make_store(started=now - 30)
    sim = Simulator(s, backfill_s=0)
    sim.stop()
    sim.thread.join()
    sim.scene = "tanpa_helm"
    for i in range(12):
        sim._tick(now + i)
    assert {e["held"] for e in s.snapshot()["events"] if e["_rx"] >= now} == {True}


def _events(*rows):
    day = pd.Timestamp("2026-12-20 00:00:00").to_pydatetime().timestamp()
    out = []
    for hhmm, node, kind, missing, *rest in rows:
        h, m, s = map(int, hhmm.split(":"))
        out.append({"node": node, "type": kind, "missing": missing, "level": 2, "person_count": 1,
                    "duration_s": rest[0] if rest else 0, "_rx": day + 3600 * h + 60 * m + s, "held": True})
    return out


def test_every_total_in_recap_is_the_same():
    df = history.from_events(_events(("08:00:00", "gate1", "denied", ["vest", "helmet"]), ("08:05:00", "gate1", "denied", []),
                                     ("09:00:00", "zoneA", "alarm", ["helmet"])))
    assert history.hour_totals(df).sum() == recap.summary(df, "hari")["total"] == 3
    assert df["missing"].tolist() == ["helmet+vest", "", "helmet"]
    assert recap.hours_csv(df).splitlines()[0].endswith("APD tidak tercatat,Total")
    assert recap.hours_csv(df).splitlines()[9].endswith(",1,2")


def test_broken_csv_rows_do_not_break_recap():
    rows = [dict(zip(history.COLUMNS, r)) for r in (("2026-12-20 08:00:00", "gate1", "denied", 2, "helmet", "dua", ""),
            ("2026-12-20 09:00:00", "zoneA", "alarm", 2, "vest", 1, 1e12), ("2026-12-20 09:01:00", "zoneA", "cleared", 0, "", 0, "inf"))]
    df = history._clean(pd.DataFrame(rows))
    history.zone_episodes(df)
    assert [r["count"] for r in recap.log_rows(df, {})] == ["", "1", ""]


def test_filter_keeps_alarm_length():
    snap = {"events": _events(("07:59:53", "zoneA", "alarm", ["helmet"], 8), ("08:00:10", "zoneA", "cleared", [])),
            "detections": []}
    now = pd.Timestamp("2026-12-20 10:00:00").to_pydatetime().timestamp()
    past, recap.past_events = recap.past_events, lambda *a, **k: []
    try:
        for extra in ({}, {"apd": "helmet"}, {"hour": 7}):
            out = recap.recap(snap, sim=True, span="hari", nodes=["zoneA"], titles={}, now=now, **extra)
            assert out["violations"][0]["kind"] == "Alarm, 25 detik", (extra, out["violations"])
    finally:
        recap.past_events = past


def test_half_hour_marks_only_today():
    now = pd.Timestamp("2026-12-20 10:00:00")
    assert recap._day_range(pd.DataFrame({"time": [now - pd.Timedelta(days=9)]}), "sesi", now, None) == [now.normalize()]


def test_working_hours_skip_long_empty_stretch():
    at = lambda *hours: pd.DataFrame({"time": [pd.Timestamp("2026-12-23") + pd.Timedelta(hours=h) for h in hours]})  # noqa: E731
    day = list(range(7, 17))
    assert recap._working_hours(at(9), None) == day
    assert recap._working_hours(at(1, 9), None) == [1, *day]       # 02-06 kosong, dilewati
    assert recap._working_hours(at(5, 9), None) == [5, 6, *day]    # celah pendek tetap digambar
    assert recap._working_hours(at(9, 19), None) == [*day, 17, 18, 19]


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

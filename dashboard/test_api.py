"""HTTP and ASGI route tests for dashboard/api.py in sim mode (no MQTT broker, no network ports):
    PYTHONIOENCODING=utf-8 .venv\\Scripts\\python dashboard/test_api.py
"""

import asyncio
import csv
import io
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["IRIS_DATA_DIR"] = tempfile.mkdtemp(prefix="iris-test-")  # data asli jangan tersentuh
import api as api_module  # noqa: E402
from api import Api  # noqa: E402
from hub import Hub, NODE_TITLE, options  # noqa: E402
from sim import SCENES  # noqa: E402
import recap  # noqa: E402
from store import MqttSource  # noqa: E402


def make_client(app, *, base_url="http://127.0.0.1:8501", client=("127.0.0.1", 50000), raise_server_exceptions=False):
    return TestClient(
        app,
        base_url=base_url,
        client=client,
        raise_server_exceptions=raise_server_exceptions,
    )


def test_config_and_hub_options(app, _api, _hub):
    # Loopback client gets control=True
    for host_ip in ("127.0.0.1", "::1", "localhost"):
        c = make_client(app, client=(host_ip, 50000))
        r = c.get("/iris/config")
        assert r.status_code == 200
        data = r.json()
        assert data["mode"] == "sim"
        assert data["control"] is True
        assert [n["id"] for n in data["nodes"]] == list(NODE_TITLE)
        assert set(data["scenes"]) == set(SCENES)
        assert set(data["ranges"]) == set(recap.RANGES)

    # Non-loopback client gets control=False
    remote = make_client(app, client=("192.168.1.44", 50000))
    r_remote = remote.get("/iris/config")
    assert r_remote.status_code == 200 and r_remote.json()["control"] is False

    # Hub.options parsing & Hub.broker_up (without touching real MQTT)
    opt = options(["--sim", "--nodes", "zoneA,invalid", "--preview-port", "8765,0,abc"])
    assert opt.sim is True and opt.nodes == ["zoneA"] and opt.preview_port == [8765]
    assert Hub.broker_up(object()) is None
    stub = MqttSource.__new__(MqttSource)
    stub.client = type("C", (), {"is_connected": lambda self: True})()
    assert Hub.broker_up(stub) is True
    stub.client = type("C", (), {"is_connected": lambda self: False})()
    assert Hub.broker_up(stub) is False


def test_recap_model_csv_and_report_routes(app, _api, _hub):
    c = make_client(app)

    # Recap default (30 days) and session (sesi)
    r30 = c.get("/iris/recap?span=30&where=semua")
    assert r30.status_code == 200
    d30 = r30.json()
    json.dumps(d30, allow_nan=False)
    assert d30["span"] == "30" and d30["count"] > 0 and len(d30["chart"]["labels"]) == 24
    assert sum(sum(v) for v in d30["chart"]["kinds"].values()) == d30["total"]

    r_gate = c.get("/iris/recap?span=30&where=gate1")
    assert r_gate.status_code == 200
    assert all(row["node"] == NODE_TITLE["gate1"] for row in r_gate.json()["log"])

    r_sesi = c.get("/iris/recap?span=sesi&where=semua")
    assert r_sesi.status_code == 200
    d_sesi = r_sesi.json()
    assert d_sesi["span"] == "sesi" and "session" in d_sesi and d_sesi["chart"] is None

    # Recap findings, compare, hourly, and part/apd/date filters (e.g. kemarin sore di zona)
    r7 = c.get("/iris/recap?span=7&where=semua")
    assert r7.status_code == 200
    d7 = r7.json()
    assert isinstance(d7["findings"], list) and len(d7["findings"]) <= 4
    assert "compare" in d7 and "membaik" not in (d7["compare"]["short"] + d7["compare"]["extra"]).lower()
    assert "memburuk" not in (d7["compare"]["short"] + d7["compare"]["extra"]).lower()
    assert len(d7["hourly"]["totals"]) == 24

    r_sore = c.get("/iris/recap?span=kemarin&where=zoneA&part=sore")
    assert r_sore.status_code == 200
    d_sore = r_sore.json()
    assert all(row["hour"] >= 15 and row["node"] == "zoneA" for row in d_sore["violations"])

    # Violations-only CSV with kemarin + zoneA + sore filter
    rp_csv = c.get("/iris/csv/pelanggaran?span=kemarin&where=zoneA&part=sore")
    assert rp_csv.status_code == 200
    assert "pelanggaran" in rp_csv.headers["content-disposition"]
    p_rows = list(csv.DictReader(io.StringIO(rp_csv.text)))
    assert all(r["node"] == "zoneA" and r["type"] in ("denied", "alarm") for r in p_rows)

    # Model route
    rm = c.get("/iris/model")
    assert rm.status_code == 200
    dm = rm.json()
    json.dumps(dm, allow_nan=False)
    assert isinstance(dm["ready"], bool) and "session" in dm and len(dm["session"]["nodes"]) == 2

    # CSV event and jam routes
    re_csv = c.get("/iris/csv/event?span=30&where=semua")
    assert re_csv.status_code == 200
    assert "text/csv" in re_csv.headers["content-type"]
    assert "-simulasi.csv" in re_csv.headers["content-disposition"]
    ev_rows = list(csv.DictReader(io.StringIO(re_csv.text)))
    assert len(ev_rows) > 0 and {"time", "node", "type", "missing"} <= set(ev_rows[0])

    rj_csv = c.get("/iris/csv/jam?span=30&where=semua")
    assert rj_csv.status_code == 200
    assert "rekap-jam" in rj_csv.headers["content-disposition"]
    jam_rows = list(csv.DictReader(io.StringIO(rj_csv.text)))
    assert len(jam_rows) == 24 and list(jam_rows[0].keys()) == ["jam", "Helm", "Rompi", "Helm dan rompi", "Total"]

    # Model markdown report: 200 when present, 404 when absent
    if api_module.REPORT.is_file():
        assert c.get("/iris/model/laporan").status_code == 200
    keep = api_module.REPORT
    try:
        api_module.REPORT = Path("nonexistent-report-file.md")
        assert c.get("/iris/model/laporan").status_code == 404
    finally:
        api_module.REPORT = keep


def test_other_devices_cannot_pick_the_source(app, _api, hub):
    asked, real = [], hub.get
    hub.get = lambda mode: asked.append(mode) or real("sim")
    try:
        remote = make_client(app, client=("192.168.1.99", 54321))
        for path in ("/iris/recap?mode=live&span=sesi", "/iris/model?mode=live", "/iris/csv/event?mode=live"):
            assert remote.get(path).status_code == 200
        assert set(asked) == {"sim"}, asked
        asked.clear()
        make_client(app).get("/iris/model?mode=live")
        assert asked == ["live"], asked
    finally:
        hub.get = real


def test_bogus_query_params_do_not_500(app, _api, _hub):
    c = make_client(app)
    # Never pass mode=live here so MQTT is never touched; bogus modes fall back to sim
    queries = [
        "/iris/recap?mode=bogus&span=999&where=unknown_node",
        "/iris/recap?mode=&span=&where=",
        "/iris/recap?mode=123&span=../../etc&where=gate99",
        "/iris/recap?mode=bogus&span=tanggal&date=not-a-date&part=tengah_malam&apd=sepatu&hour=99&day=bad",
        "/iris/csv/event?mode=bogus&span=invalid&where=nope",
        "/iris/csv/pelanggaran?mode=bogus&span=tanggal&date=bad&part=nope&hour=-5",
        "/iris/csv/jam?mode=bogus&span=invalid&where=nope",
        "/iris/csv/unknown_kind?mode=bogus&span=invalid&where=nope",
        "/iris/model?mode=bogus&node=nope",
    ]
    for url in queries:
        r = c.get(url)
        assert r.status_code == 200, f"{url} returned {r.status_code}"

    # Verify fallback span is "30"
    assert c.get("/iris/recap?mode=bogus&span=ngawur&where=ngawur").json()["span"] == "30"


def test_post_origin_host_and_client_guard(app, _api, hub):
    endpoints = [
        ("/iris/reset", {"node": "gate1", "mode": "sim"}),
        ("/iris/scene", {"scene": "ramai"}),
    ]

    for path, payload in endpoints:
        # 1) Cross-site Origin -> 403
        c = make_client(app, base_url="http://127.0.0.1:8501", client=("127.0.0.1", 50000))
        r = c.post(path, json=payload, headers={"Origin": "https://evil.example"})
        assert r.status_code == 403 and r.json() == {"ok": False}, f"{path} cross-origin -> {r.status_code}"

        # 2) Different port Origin -> 403
        r_port = c.post(path, json=payload, headers={"Origin": "http://127.0.0.1:9999"})
        assert r_port.status_code == 403, f"{path} wrong-port origin -> {r_port.status_code}"

        # 3) Missing Origin header -> 403
        r_no_origin = c.post(path, json=payload)
        assert r_no_origin.status_code == 403, f"{path} missing origin -> {r_no_origin.status_code}"

        # 4) Non-loopback Host (even if Origin matches Host and client is loopback) -> 403
        c_host = make_client(app, base_url="http://192.168.1.5:8501", client=("127.0.0.1", 50000))
        r_host = c_host.post(path, json=payload, headers={"Origin": "http://192.168.1.5:8501"})
        assert r_host.status_code == 403, f"{path} non-loopback host -> {r_host.status_code}"

        # 5) Non-loopback client (even if Host and Origin are loopback) -> 403
        c_remote = make_client(app, base_url="http://127.0.0.1:8501", client=("192.168.1.77", 50000))
        r_remote = c_remote.post(path, json=payload, headers={"Origin": "http://127.0.0.1:8501"})
        assert r_remote.status_code == 403, f"{path} non-loopback client -> {r_remote.status_code}"

    # 6) All loopback (IPv4, localhost, IPv6) -> 200
    for base_url, client_ip in (
        ("http://127.0.0.1:8501", "127.0.0.1"),
        ("http://localhost:8501", "localhost"),
        ("http://[::1]:8501", "::1"),
    ):
        c_ok = make_client(app, base_url=base_url, client=(client_ip, 50000))
        hdr = {"Origin": base_url}
        r_reset = c_ok.post("/iris/reset", json={"node": "gate1", "mode": "sim"}, headers=hdr)
        assert r_reset.status_code == 200 and r_reset.json() == {"ok": True}, (base_url, r_reset.status_code)
        r_scene = c_ok.post("/iris/scene", json={"scene": "ramai"}, headers=hdr)
        assert r_scene.status_code == 200 and r_scene.json() == {"ok": True}, (base_url, r_scene.status_code)

    # Confirm scene actually changed on simulator, then restore to "auto"
    _, source = hub.get("sim")
    assert source.scene == "ramai"
    c_restore = make_client(app)
    assert c_restore.post("/iris/scene", json={"scene": "auto"}, headers={"Origin": "http://127.0.0.1:8501"}).status_code == 200
    assert source.scene == "auto"


def test_camera_routes(app, _api, hub):
    asked = []

    class Fake:
        def cameras(self):
            return [{"name": "Webcam", "used_by": None}]

        def choose(self, node, camera):
            asked.append((node, camera))
            return None if camera in ("Webcam", None) else "Kamera itu sudah tidak tercolok."

        def status(self, node):
            return {"node": node, "camera": None, "last": None, "state": "mati", "tone": "idle", "text": "Mati", "port": None}

        def close(self):
            pass

    real, hub.inputs = hub.inputs, Fake()
    try:
        c, hdr = make_client(app), {"Origin": "http://127.0.0.1:8501"}
        assert c.get("/iris/cameras").json() == {"cameras": [{"name": "Webcam", "used_by": None}]}
        assert make_client(app, client=("192.168.1.9", 5)).get("/iris/cameras").status_code == 403
        evil = make_client(app, base_url="http://evil.example:8501")
        assert evil.get("/iris/cameras").status_code == 403 and evil.get("/iris/config").json()["control"] is False
        assert c.post("/iris/camera", json={"node": "gate1", "camera": "Webcam"}, headers=hdr).json()["ok"]
        assert c.post("/iris/camera", json={"node": "gate1", "camera": None}, headers=hdr).json()["ok"]
        gone = c.post("/iris/camera", json={"node": "gate1", "camera": "rtsp://x"}, headers=hdr).json()
        assert not gone["ok"] and gone["why"]
        count = len(asked)
        for body in ({"node": "gate9", "camera": "Webcam"}, {"node": ["gate1"]}, {"node": "gate1", "camera": 1}, {}):
            assert c.post("/iris/camera", json=body, headers=hdr).status_code == 400, body
        assert c.post("/iris/camera", json={"node": "gate1", "camera": "Webcam"}).status_code == 403  # tanpa Origin
        assert len(asked) == count, "request yang ditolak tidak boleh menyentuh kamera"
        # Nama kamera hanya untuk laptop ini, dan tidak ada di mode simulasi
        store, source = hub.get("sim")
        assert [i["node"] for i in _api.live(store, source, "live", "gate1", 1.0, local=True)["inputs"]] == hub.opt.nodes
        assert _api.live(store, source, "live", "gate1", 1.0)["inputs"] == []
        assert _api.live(store, source, "sim", "gate1", 1.0, local=True)["inputs"] == []
    finally:
        hub.inputs = real


def test_move_route(app, _api, hub):
    sent, moved = [], []

    class FakeMqtt:
        def send_mode(self, board, mode):
            sent.append((board, mode))
            return True

    class FakeInputs:
        def move(self, source, target):
            moved.append((source, target))

    store = api_module.Store(log_csv=False)
    real_get, real_inputs = hub.get, hub.inputs
    hub.get, hub.inputs = lambda mode: (store, FakeMqtt()), FakeInputs()
    try:
        c, hdr = make_client(app), {"Origin": "http://127.0.0.1:8501"}
        nothing = c.post("/iris/move", json={"node": "zoneA"}, headers=hdr).json()
        assert not nothing["ok"] and nothing["why"] and not sent
        store.ingest("gate1", "status", {"state": "IDLE", "board": "board1"})
        assert c.post("/iris/move", json={"node": "zoneA"}, headers=hdr).json() == {"ok": True, "why": None}
        assert sent == [("board1", "zone")] and moved == [("gate1", "zoneA")]
        assert not c.post("/iris/move", json={"node": "gate1"}, headers=hdr).json()["ok"], "sudah di sana"
        store.ingest("gate1", "status", {"state": "OFFLINE", "moved_to": "zoneA"})
        store.ingest("zoneA", "status", {"state": "NORMAL", "board": "board1"})
        assert c.post("/iris/move", json={"node": "gate1"}, headers=hdr).json()["ok"] and sent[-1] == ("board1", "gate")
        count = len(sent)
        for body in ({"node": "gate9"}, {"node": ["gate1"]}, {}, []):
            assert c.post("/iris/move", json=body, headers=hdr).status_code == 400, body
        assert c.post("/iris/move", json={"node": "zoneA"}).status_code == 403
        remote = make_client(app, client=("192.168.1.9", 5))
        assert remote.post("/iris/move", json={"node": "zoneA"}, headers=hdr).status_code == 403
        assert len(sent) == count
    finally:
        hub.get, hub.inputs = real_get, real_inputs


def test_malformed_and_non_object_post_bodies_do_not_500(app, _api, _hub):
    c = make_client(app)
    hdr = {"Origin": "http://127.0.0.1:8501", "Content-Type": "application/json"}
    bad_raw = [b"", b"not json at all", b"{unterminated", b"\xff\xfe", b"[]", b"[1, 2]", b'"gate1"', b"123", b"null", b"true"]
    for path in ("/iris/reset", "/iris/scene"):
        for raw in bad_raw:
            r = c.post(path, content=raw, headers=hdr)
            assert r.status_code == 400 and r.json() == {"ok": False}, f"{path} body={raw!r} -> {r.status_code}"

    # Unknown string node / scene also return 400
    assert c.post("/iris/reset", json={"node": "nope"}, headers={"Origin": "http://127.0.0.1:8501"}).status_code == 400
    assert c.post("/iris/scene", json={"scene": "nope"}, headers={"Origin": "http://127.0.0.1:8501"}).status_code == 400


def test_unhashable_field_in_post_body_returns_400(app, _api, _hub):
    """JSON objects with list/dict values for node or scene should return 400, not 500."""
    c = make_client(app)
    hdr = {"Origin": "http://127.0.0.1:8501"}
    r_reset = c.post("/iris/reset", json={"node": ["gate1"]}, headers=hdr)
    assert r_reset.status_code == 400 and r_reset.json() == {"ok": False}, f"reset list -> {r_reset.status_code}"
    r_scene = c.post("/iris/scene", json={"scene": ["auto"]}, headers=hdr)
    assert r_scene.status_code == 400 and r_scene.json() == {"ok": False}, f"scene list -> {r_scene.status_code}"


def test_style_css_and_font_routes(app, _api, _hub):
    c = make_client(app)
    r = c.get("/iris/ui/style.css")
    assert r.status_code == 200
    assert "text/css" in r.headers["content-type"]
    assert r.headers.get("cache-control") == "no-cache"
    assert "#7db4c6" in r.text and "#13242c" in r.text and ".kepala" in r.text and ".panel" in r.text
    assert "font-face" not in r.text  # diabaikan di shadow DOM, jadi font dimuat main.js
    assert "instrument-sans.woff2" in c.get("/iris/ui/main.js").text

    # Local font, license, and sample photo files are served offline under /iris/ui/
    assert c.get("/iris/ui/huruf/instrument-sans.woff2").status_code == 200
    assert c.get("/iris/ui/huruf/instrument-sans-OFL.txt").status_code == 200
    assert c.get("/iris/ui/contoh/kosong.jpg").status_code == 200


def test_stream_generator_emits_valid_sse_message(_app, api, _hub):
    async def read_one(query: bytes):
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/iris/stream",
            "query_string": query,
            "headers": [],
            "client": ("127.0.0.1", 50000),
        }
        resp = await api.stream(Request(scope))
        assert resp.media_type == "text/event-stream"
        assert resp.headers.get("cache-control") == "no-store"
        it = resp.body_iterator
        try:
            first = await asyncio.wait_for(anext(it), timeout=2.0)
            second = await asyncio.wait_for(anext(it), timeout=2.0)
        finally:
            await it.aclose()
        return first, second

    first, second = asyncio.run(read_one(b"mode=sim&node=gate1"))
    assert first == "retry: 500\n\n"
    assert second.startswith("data: ") and second.endswith("\n\n")
    payload = json.loads(second.removeprefix("data: ").strip())
    json.dumps(payload, allow_nan=False)
    assert payload["node"] == "gate1" and payload["mode"] == "gate" and payload["sim"] is True
    for key in ("board", "people", "recent", "health", "points", "clock", "since", "dark", "scene"):
        assert key in payload
    assert all({"node", "short", "mode", "seconds", "tone", "label"} <= set(p) for p in payload["points"])

    # Bogus mode & node in stream query fall back cleanly without error
    _, second_bad = asyncio.run(read_one(b"mode=bogus&node=nonexistent"))
    bad_payload = json.loads(second_bad.removeprefix("data: ").strip())
    assert bad_payload["node"] == "gate1" and bad_payload["sim"] is True


if __name__ == "__main__":
    hub = Hub(options(["--sim"]))
    api = Api(hub)
    app = Starlette(routes=api.routes())
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    failed = 0
    try:
        for name, fn in tests:
            try:
                fn(app, api, hub)
                print(f"  PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
                traceback.print_exc()
    finally:
        hub.close()
    print(f"{len(tests) - failed}/{len(tests)} tests passed")
    sys.exit(1 if failed else 0)

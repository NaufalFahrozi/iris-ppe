"""Jalur data dashboard di server Streamlit yang sama (lihat st.App di app.py).

    GET  /iris/config                        titik yang ada, mode awal, dan boleh tidaknya mengendalikan
    GET  /iris/stream?node=gate1&mode=live   keadaan terbaru, didorong tiap ada pesan masuk (Server-Sent Events)
    GET  /iris/recap?span=30&where=semua     isi halaman Rekap K3
    GET  /iris/csv/event | /iris/csv/jam     download CSV dengan filter yang sama
    GET  /iris/model                         isi halaman Model; /iris/model/laporan = metrics.md
    GET  /iris/cameras                       kamera yang tercolok di laptop ini
    POST /iris/camera {"node","camera"}      menyalakan, mengganti, atau mematikan (null) kamera satu titik
    POST /iris/reset  {"node","mode"}        mendiamkan buzzer
    POST /iris/move   {"node"}               memindahkan alat (dan kameranya) ke titik ini
    POST /iris/scene  {"scene"}              menahan satu keadaan di mode simulasi
    GET  /iris/ui/...                        file tampilan (dashboard/ui)

Dari perangkat lain semuanya hanya bisa dilihat, dan daftar kameranya tidak dikirim. Semua POST hanya diterima dari browser di laptop ini.
"""

import asyncio
import json
import signal
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from hub import MODES, NODE_SHORT, NODE_TITLE, Hub  # menambahkan vision/ ke sys.path, jadi harus lebih dulu
from sim import SCENES

import recap
import view
from store import Store

HERE = Path(__file__).resolve().parent
UI = HERE / "ui"
REPORT = HERE.parent / "docs" / "assets" / "classifier" / "metrics.md"
LOOPBACK = ("127.0.0.1", "::1", "localhost")
POLL_S = 0.03       # seberapa sering memeriksa pesan baru; cukup membaca satu angka
MIN_GAP_S = 0.08    # paling banyak ±12 pembaruan per detik ke tiap browser
IDLE_S = 1.0        # tanpa pesan baru pun dikirim, supaya "putus" dan umur data tetap jalan
FRESH = {"Cache-Control": "no-cache"}


def is_local(request) -> bool:
    return request.client is not None and request.client.host in LOOPBACK


def own_page(request) -> bool:
    """Dibuka di laptop ini dengan alamat laptop ini, bukan lewat nama situs lain yang diarahkan ke sini."""
    return (is_local(request) and urlsplit(f"//{request.headers.get('host', '')}").hostname in LOOPBACK
            and request.headers.get("sec-fetch-site") != "cross-site")


def may_control(request) -> bool:
    """Perintah hanya dari halaman dashboard yang dibuka di laptop ini, bukan dari perangkat atau situs lain."""
    return own_page(request) and urlsplit(request.headers.get("origin", "")).netloc == request.headers.get("host", "")


class Api:
    def __init__(self, hub: Hub):
        self.hub = hub
        self._stopping = None

    def _watch_stop(self):
        """Tutup semua stream begitu server diminta berhenti. Tanpa ini uvicorn menunggu browser yang masih terbuka,
        jadi Ctrl+C terlihat tidak berbuat apa-apa."""
        if self._stopping is not None or threading.current_thread() is not threading.main_thread():
            return
        self._stopping = False
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, name, None)
            before = sig and signal.getsignal(sig)
            if callable(before):
                def stop(num, frame, before=before):
                    self._stopping = True
                    before(num, frame)
                signal.signal(sig, stop)

    # ---- Pembacaan request ----
    def _mode(self, request, value) -> str:
        """Perangkat lain selalu mengikuti mode server: memilih sumber data bisa menyalakan sambungan broker atau simulator."""
        return value if value in MODES and is_local(request) else "sim" if self.hub.opt.sim else "live"

    async def _source(self, mode) -> tuple[Store, object]:
        return await run_in_threadpool(self.hub.get, mode)

    def _nodes(self, where) -> list[str]:
        return [where] if where in self.hub.opt.nodes else self.hub.opt.nodes

    async def config(self, request):
        opt = self.hub.opt
        return JSONResponse({"nodes": [{"id": n, "title": NODE_TITLE[n], "short": NODE_SHORT[n]} for n in opt.nodes], "mode": self._mode(request, None),
                             "control": own_page(request), "scenes": {k: v[0] for k, v in SCENES.items()},
                             "ranges": {k: v[0] for k, v in recap.RANGES.items()}})

    # ---- Tampilan langsung ----
    @staticmethod
    def _point_seconds(snap, node, state, now) -> int:
        if node.startswith("gate") or state not in ("WARNING", "ALARM"):
            return 0
        pred = snap["latest_prediction"].get(node)
        status = snap["nodes"].get(node) or {}
        if pred and now - pred["_rx"] > view.DETECTION_STALE_S:
            pred = None
        return max(0, int(view.violation_seconds(state, status, pred)))  # ke bawah, sama dengan judul halamannya

    def live(self, store, source, mode, node, now, local=False) -> dict:
        broker = self.hub.broker_up(source)
        snap = {**store.latest(), "broker": broker}
        inputs = [self.hub.inputs.status(n) for n in self.hub.opt.nodes] if local and mode == "live" else []
        chosen = next((i for i in inputs if i["node"] == node), None)
        # Kamera yang dinyalakan dari sini portnya diketahui; vision dari terminal bisa memakai yang mana saja
        ports = [] if mode == "sim" else [chosen["port"]] if chosen and chosen["port"] else self.hub.opt.preview_port
        data = view.build(snap, node, now, preview_ports=ports, metrics=view.load_metrics(), camera_input=chosen)
        fps = view.fps(snap, node, now)
        on = sum(view.node_state(snap, n, now) not in view.AWAY for n in self.hub.opt.nodes)
        points = []
        for n in self.hub.opt.nodes:
            st = view.node_state(snap, n, now)
            points.append({
                "node": n, "title": NODE_TITLE[n], "short": NODE_SHORT[n],
                "mode": "gate" if n.startswith("gate") else "zone",
                "seen": n in snap["nodes"], "alive": st not in view.AWAY,
                "seconds": self._point_seconds(snap, n, st, now),
                **view.summary(snap, n, now),
            })
        return {**data, "online": f"Kamera dan {on} alat tersambung", "sim": data["sim"] or mode == "sim",
                "clock": time.strftime("%H.%M.%S", time.localtime(now)),
                "health": view.health(snap, node, now, broker, chosen), "fps": None if fps is None else round(fps),
                "scene": getattr(source, "scene", None), "log_error": bool(store.log_error), "points": points,
                "inputs": inputs}

    async def stream(self, request):
        mode = self._mode(request, request.query_params.get("mode"))
        node, local = self._nodes(request.query_params.get("node"))[0], own_page(request)
        store, source = await self._source(mode)
        self._watch_stop()

        async def messages():
            yield "retry: 500\n\n"
            seen, sent = -1, 0.0
            while not self._stopping:
                now = time.time()
                if (store.version != seen and now - sent >= MIN_GAP_S) or now - sent >= IDLE_S:
                    seen, sent = store.version, now
                    yield f"data: {json.dumps(self.live(store, source, mode, node, now, local), allow_nan=False)}\n\n"
                await asyncio.sleep(POLL_S)
        return StreamingResponse(messages(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    # ---- Rekap dan model ----
    async def _filtered(self, request):
        q = request.query_params
        mode, span = self._mode(request, q.get("mode")), q.get("span")
        store, _ = await self._source(mode)
        extra = {
            "date": q.get("date"),
            "part": q.get("part") if q.get("part") in recap.TIME_PARTS else None,
            "apd": q.get("apd") if q.get("apd") in recap.APD_KEYS else None,
            "hour": recap._parse_hour(q.get("hour")),
            "day": q.get("day"),
            "from_day": q.get("from_day"),
            "to_day": q.get("to_day"),
        }
        return mode, span if span in recap.RANGES else "30", self._nodes(q.get("where")), store, extra

    async def recap(self, request):
        mode, span, nodes, store, extra = await self._filtered(request)
        return JSONResponse(await run_in_threadpool(lambda: recap.recap(
            store.snapshot(), sim=mode == "sim", span=span, nodes=nodes, titles=NODE_TITLE, now=time.time(), **extra)))

    async def csv(self, request):
        mode, span, nodes, store, extra = await self._filtered(request)
        what = request.path_params["what"]
        df = await run_in_threadpool(lambda: recap.events_table(
            store.snapshot(), sim=mode == "sim", span=span, nodes=nodes, now=recap.pd.Timestamp.now(), **extra))
        if what == "jam":
            text, tag = recap.hours_csv(df), "rekap-jam"
        elif what == "pelanggaran":
            text, tag = df[df["type"].isin(recap.history.VIOLATIONS)].to_csv(index=False), "pelanggaran"
        else:
            text, tag = df.to_csv(index=False), "event"
        name = f"iris-{tag}-{time.strftime('%Y%m%d')}{'-simulasi' if mode == 'sim' else ''}.csv"
        return Response(text, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})

    async def model(self, request):
        store, _ = await self._source(self._mode(request, request.query_params.get("mode")))
        return JSONResponse(await run_in_threadpool(lambda: recap.model_page(
            view.load_metrics(), store.snapshot(), self.hub.opt.nodes, NODE_TITLE, time.time())))

    async def report(self, _request):
        if not REPORT.is_file():
            return Response("Belum ada laporan evaluasi.", status_code=404)
        return FileResponse(REPORT, media_type="text/plain; charset=utf-8", headers=FRESH)

    # ---- Perintah ----
    async def reset(self, request):
        body = await self._command(request)
        if body is None or body.get("node") not in self.hub.opt.nodes:
            return JSONResponse({"ok": False}, status_code=403 if body is None else 400)
        _, source = await self._source(self._mode(request, body.get("mode")))
        return JSONResponse({"ok": await run_in_threadpool(source.send_reset, body["node"])})

    async def cameras(self, request):
        if not own_page(request):
            return JSONResponse({"cameras": []}, status_code=403)
        return JSONResponse({"cameras": await run_in_threadpool(self.hub.inputs.cameras)}, headers={"Cache-Control": "no-store"})

    async def camera(self, request):
        body = await self._command(request)
        if body is None:
            return JSONResponse({"ok": False}, status_code=403)
        node, name = body.get("node"), body.get("camera")
        if node not in self.hub.opt.nodes or not (name is None or isinstance(name, str)):
            return JSONResponse({"ok": False}, status_code=400)
        why = await run_in_threadpool(self.hub.inputs.choose, node, name)
        return JSONResponse({"ok": why is None, "why": why})

    async def move(self, request):
        """Satu alat, dua titik: alat yang sedang dipakai di titik lain dipindah ke `node`."""
        body = await self._command(request)
        if body is None or body.get("node") not in self.hub.opt.nodes:
            return JSONResponse({"ok": False}, status_code=403 if body is None else 400)
        node = body["node"]
        store, source = await self._source("live")
        found = view.movable({**store.latest(), "broker": self.hub.broker_up(source)}, node, time.time())
        if not found or not await run_in_threadpool(source.send_mode, found[0], "gate" if node.startswith("gate") else "zone"):
            return JSONResponse({"ok": False, "why": "Alatnya belum tersambung, jadi belum bisa dipindah."})
        if found[1] in self.hub.opt.nodes:
            return JSONResponse({"ok": True, "why": await run_in_threadpool(self.hub.inputs.move, found[1], node)})
        return JSONResponse({"ok": True, "why": None})

    async def scene(self, request):
        body = await self._command(request)
        if body is None or body.get("scene") not in list(SCENES):
            return JSONResponse({"ok": False}, status_code=403 if body is None else 400)
        _, source = await self._source("sim")
        source.scene = body["scene"]
        return JSONResponse({"ok": True})

    @staticmethod
    async def _command(request) -> dict | None:
        if not may_control(request):
            return None
        try:
            body = await request.json()
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    def routes(self) -> list:
        return [Route("/iris/config", self.config), Route("/iris/stream", self.stream), Route("/iris/recap", self.recap),
                Route("/iris/csv/{what:str}", self.csv), Route("/iris/model", self.model),
                Route("/iris/model/laporan", self.report), Route("/iris/reset", self.reset, methods=["POST"]),
                Route("/iris/cameras", self.cameras), Route("/iris/camera", self.camera, methods=["POST"]),
                Route("/iris/move", self.move, methods=["POST"]),
                Route("/iris/scene", self.scene, methods=["POST"]), Mount("/iris/ui", UiFiles(directory=UI))]


class UiFiles(StaticFiles):
    """Browser selalu bertanya dulu apakah file-nya berubah, supaya versi lama tidak menempel setelah diperbarui."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers.update(FRESH)
        return response

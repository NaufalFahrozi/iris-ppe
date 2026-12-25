"""Pratinjau kamera untuk dashboard: satu gambar JPEG terbaru lewat HTTP, hanya di laptop ini.

    preview = open_preview("gate1", 8765)   # None kalau port terpakai
    if preview.wants_frame():        # True hanya kalau ada yang menonton dan sudah waktunya
        preview.update(frame, marks) # simpan referensi saja; encoding di thread lain
    preview.close()

Alamat: http://127.0.0.1:<port>/<node>/frame.jpg
Gambarnya polos. Kotak dan status orang di frame yang sama ikut di header X-Iris-Marks (JSON).

Batas yang disengaja:
  - Terikat ke 127.0.0.1, jadi perangkat lain di jaringan yang sama tidak bisa membukanya.
  - Permintaan dari situs lain ditolak (Host dan Sec-Fetch-Site), supaya halaman web asing tidak bisa menempelkan
    gambar kamera ini.
  - Frame hanya ada di memori: tidak ditulis ke disk dan tidak dikirim lewat MQTT (brokernya publik).
  - Loop inferensi tidak pernah menunggu: update() cuma menukar referensi, dan frame lama yang belum sempat di-encode
    dibuang. Kalau tidak ada yang menonton, tidak ada encoding sama sekali.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import cv2

HOST = "127.0.0.1"
LOOPBACK = ("127.0.0.1", "localhost")
WATCH_S = 2.0   # dianggap masih ditonton selama ini sejak permintaan terakhir
STALE_S = 2.0   # frame lebih tua dari ini tidak dikirim, supaya gambar beku tidak terlihat seperti siaran langsung


class PreviewServer:
    def __init__(self, node: str, port: int, max_fps: float = 12.0, max_width: int = 960, quality: int = 80):
        self.node, self.max_width, self.quality = node, max_width, quality
        self.interval = 1.0 / max_fps
        self._cond = threading.Condition()
        self._frame = None                       # (frame, marks) terbaru yang belum di-encode
        self._jpeg: tuple[bytes, str] | None = None  # (gambar, marks sebagai JSON), selalu dari frame yang sama
        self._jpeg_at = self._taken_at = 0.0
        self._last_request = float("-inf")
        self._closed = False
        self.encoded = 0                         # jumlah frame yang di-encode (untuk uji)
        self._http = _LocalServer((HOST, port), _handler_for(self))
        self.port = self._http.server_address[1]
        self._threads = [threading.Thread(target=self._encode_loop, daemon=True, name="preview-encode"),
                         threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True,
                                          name="preview-http")]

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/{self.node}/frame.jpg"

    def start(self) -> "PreviewServer":
        for t in self._threads:
            t.start()
        return self

    def wants_frame(self) -> bool:
        """Murah dipanggil tiap frame. False = tidak perlu menggambar anotasi untuk pratinjau."""
        now = time.monotonic()
        return not self._closed and now - self._last_request <= WATCH_S and now - self._taken_at >= self.interval

    def update(self, frame, marks=()) -> None:
        """Serahkan frame BGR terbaru dan tanda orangnya. Jangan ubah keduanya lagi setelah diserahkan."""
        with self._cond:
            self._frame, self._taken_at = (frame, marks), time.monotonic()
            self._cond.notify()

    def latest(self) -> tuple[bytes, str] | None:
        """(JPEG, marks) terbaru, atau None kalau belum ada atau sudah basi. Sekaligus menandai ada yang menonton."""
        now = time.monotonic()
        with self._cond:
            self._last_request = now
            return self._jpeg if self._jpeg and now - self._jpeg_at <= STALE_S else None

    def _encode_loop(self) -> None:
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._closed or self._frame is not None)
                if self._closed:
                    return
                (frame, marks), taken, self._frame = self._frame, self._taken_at, None
            try:
                h, w = frame.shape[:2]
                if w > self.max_width:
                    frame = cv2.resize(frame, (self.max_width, round(h * self.max_width / w)),
                                       interpolation=cv2.INTER_AREA)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
                info = json.dumps(list(marks), separators=(",", ":"))
            except Exception as exc:  # satu frame rusak tidak boleh mematikan pratinjau, apalagi vision
                print(f"[PREVIEW] frame dilewati: {exc}", flush=True)
                continue
            if ok:
                with self._cond:
                    self._jpeg, self._jpeg_at = (buf.tobytes(), info), taken
                    self.encoded += 1

    def close(self) -> None:
        with self._cond:
            if self._closed:
                return
            self._closed, self._frame, self._jpeg = True, None, None
            self._cond.notify_all()
        if self._threads[1].is_alive():
            self._http.shutdown()
        self._http.server_close()
        for t in self._threads:
            if t.is_alive():
                t.join(timeout=2)


def open_preview(node: str, port: int | None) -> PreviewServer | None:
    """Untuk run_vision.py: None kalau tidak diminta atau port terpakai. Pratinjau tidak boleh menggagalkan gerbang."""
    if not port:
        return None
    try:
        preview = PreviewServer(node, port).start()
    except (OSError, OverflowError) as exc:
        print(f"[PREVIEW] port {port} tidak bisa dipakai, lanjut tanpa pratinjau: {exc}", flush=True)
        return None
    print(f"[PREVIEW] {preview.url} (hanya laptop ini)", flush=True)
    return preview


class _LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    # Di Windows SO_REUSEADDR membuat dua proses bisa memakai port yang sama diam-diam; lebih baik gagal jelas.
    allow_reuse_address = False


def _handler_for(preview: PreviewServer):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 10

        def do_GET(self):
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host not in LOOPBACK or self.headers.get("Sec-Fetch-Site") == "cross-site":
                return self._send(403)
            if self.path.split("?", 1)[0] != f"/{preview.node}/frame.jpg":
                return self._send(404)
            latest = preview.latest()
            return self._send(200, *latest) if latest else self._send(503)

        def _send(self, code: int, body: bytes = b"", marks: str = ""):
            self.send_response(code)
            if body:
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("X-Iris-Marks", marks)
            origin = self.headers.get("Origin", "")
            if urlsplit(origin).hostname in LOOPBACK:  # dashboard di port lain, tetap laptop yang sama
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Expose-Headers", "X-Iris-Marks")
                self.send_header("Vary", "Origin")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Cross-Origin-Resource-Policy", "same-site")
            self.end_headers()
            try:
                self.wfile.write(body)
            except OSError:  # penonton menutup halaman di tengah kiriman
                self.close_connection = True

        def log_message(self, *_args):  # jangan penuhi terminal vision
            pass

    return Handler

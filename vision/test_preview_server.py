"""Uji preview_server dengan frame sintetis (tanpa kamera): .venv\\Scripts\\python vision/test_preview_server.py"""

import http.client
import json
import socket
import threading
import time

import cv2
import numpy as np

from preview_server import PreviewServer, open_preview


def get(port, path="/gate1/frame.jpg", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    body = r.read()
    c.close()
    return r, body


def frame(value, w=1280, h=720):
    return np.full((h, w, 3), value, np.uint8)


def wait_encoded(p, n):
    end = time.time() + 2
    while p.encoded < n and time.time() < end:
        time.sleep(0.005)
    assert p.encoded >= n, "encoder tidak menghasilkan frame"


def with_server(fn, **kw):
    p = PreviewServer("gate1", port=0, **kw).start()
    try:
        fn(p)
    finally:
        p.close()


def test_no_encoding_without_viewer():
    def run(p):
        assert not p.wants_frame()
        assert get(p.port)[0].status == 503  # permintaan pertama: belum ada frame, tapi penonton tercatat
        assert p.wants_frame()
    with_server(run)


def test_serves_latest_frame_resized():
    def run(p):
        get(p.port)
        p.update(frame(40))
        wait_encoded(p, 1)
        p.update(frame(200))
        wait_encoded(p, 2)
        r, body = get(p.port)
        img = cv2.imdecode(np.frombuffer(body, np.uint8), cv2.IMREAD_COLOR)
        assert r.status == 200 and r.getheader("Content-Type") == "image/jpeg"
        assert r.getheader("Cache-Control") == "no-store"
        assert img.shape == (540, 960, 3) and abs(int(img.mean()) - 200) <= 2
    with_server(run)


def test_marks_travel_with_their_frame():
    def run(p):
        get(p.port)
        for n in (1, 2, 3):
            p.update(frame(n * 60, 320, 180), [{"id": n, "box": [0.1, 0.2, 0.3, 0.9]}])
            wait_encoded(p, n)
            r, body = get(p.port, headers={"Origin": "http://localhost:8501"})
            img = cv2.imdecode(np.frombuffer(body, np.uint8), cv2.IMREAD_COLOR)
            assert json.loads(r.getheader("X-Iris-Marks"))[0]["id"] == n == round(img.mean() / 60)
            assert r.getheader("Access-Control-Allow-Origin") == "http://localhost:8501"
        assert get(p.port, headers={"Origin": "http://jahat.example"})[0].getheader("Access-Control-Allow-Origin") is None
        assert get(p.port, headers={"Origin": "http://localhost.jahat.example"})[0].getheader("Access-Control-Allow-Origin") is None
    with_server(run)


def test_update_never_blocks_and_drops_old_frames():
    def run(p):
        frames = [frame(i % 255, 1920, 1080) for i in range(20)]
        t = time.perf_counter()
        for i in range(300):
            p.update(frames[i % 20])
        elapsed = time.perf_counter() - t
        assert elapsed < 0.15, f"update() memakan {elapsed / 300 * 1000:.2f} ms per frame"
        time.sleep(0.2)
        assert p.encoded < 300, "frame lama seharusnya dibuang"
    with_server(run)


def test_fps_limit():
    def run(p):
        taken, end = 0, time.time() + 1.0
        while time.time() < end:
            p.latest()
            if p.wants_frame():
                p.update(frame(1, 320, 180))
                taken += 1
            time.sleep(0.002)
        assert 7 <= taken <= 11, f"{taken} frame dalam 1 s, batasnya 10"
    with_server(run, max_fps=10)


def test_stale_frame_is_not_served():
    def run(p):
        p.update(frame(9, 320, 180))
        wait_encoded(p, 1)
        assert get(p.port)[0].status == 200
        time.sleep(2.2)
        assert get(p.port)[0].status == 503
    with_server(run)


def test_rejects_other_sites_and_nodes():
    def run(p):
        p.update(frame(9, 320, 180))
        wait_encoded(p, 1)
        assert get(p.port, "/zoneA/frame.jpg")[0].status == 404
        assert get(p.port, headers={"Host": "jahat.example"})[0].status == 403
        assert get(p.port, headers={"Sec-Fetch-Site": "cross-site"})[0].status == 403
        assert get(p.port, headers={"Sec-Fetch-Site": "same-site"})[0].status == 200
    with_server(run)


def test_bound_to_loopback_only():
    def run(p):
        assert p._http.server_address[0] == "127.0.0.1"
        lan = {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} - {"127.0.0.1"}
        for ip in lan:
            s = socket.socket()
            s.settimeout(0.5)
            assert s.connect_ex((ip, p.port)) != 0, f"terbuka di {ip}"
            s.close()
    with_server(run)


def test_bad_frame_does_not_kill_encoder():
    def run(p):
        p.update(np.zeros((0, 0, 3), np.uint8))
        time.sleep(0.05)
        p.update(frame(9, 320, 180))
        wait_encoded(p, 1)
    with_server(run)


def test_busy_port_does_not_raise():
    p = PreviewServer("gate1", port=0).start()
    try:
        assert open_preview("zoneA", p.port) is None
        assert open_preview("zoneA", None) is None
    finally:
        p.close()


def test_close_frees_port_and_threads():
    p = PreviewServer("gate1", port=0).start()
    port = p.port
    get(port)
    p.close()
    p.close()  # aman dipanggil dua kali
    assert not [t.name for t in threading.enumerate() if t.name.startswith("preview-")]
    q = PreviewServer("gate1", port=port).start()  # port langsung bisa dipakai lagi
    q.close()
    PreviewServer("gate1", port=0).close()  # belum pernah start


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"  lulus {name}")
    print(f"{len(tests)}/{len(tests)} tes lulus")

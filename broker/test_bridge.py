"""Uji jembatan broker dengan dua Mosquitto di laptop ini, tanpa internet:
    .venv\\Scripts\\python broker/test_bridge.py
"""

import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import paho.mqtt.client as mqtt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge  # noqa: E402
from local_broker import tool  # noqa: E402

P, LOCAL, CLOUD = "uji/iris", 18931, 18932
real_getaddrinfo = socket.getaddrinfo


def broker(folder, port):
    conf = Path(folder) / f"{port}.conf"
    conf.write_text(f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n", encoding="ascii")
    p = subprocess.Popen([tool("mosquitto"), "-c", str(conf)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            return p
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("mosquitto tidak menyala")


class Peer:
    """Klien biasa yang mencatat semua pesan: (waktu, topic tanpa prefix, isi, retained)."""

    def __init__(self, port):
        self.got = []
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.c.on_connect = lambda c, *_: c.subscribe(f"{P}/#")
        self.c.on_message = lambda _c, _u, m: self.got.append(
            (time.monotonic(), m.topic[len(P) + 1:], m.payload.decode(), bool(m.retain)))
        self.c.connect("127.0.0.1", port)
        self.c.loop_start()
        wait(self.c.is_connected)
        time.sleep(0.2)

    def send(self, leaf, payload, retain=False):
        self.c.publish(f"{P}/{leaf}", payload, retain=retain)

    def seen(self, leaf, payload=None):
        return [g for g in self.got if g[1] == leaf and (payload is None or g[2] == payload)]


def wait(ok, seconds=15):
    end = time.monotonic() + seconds
    while not ok() and time.monotonic() < end:
        time.sleep(0.05)
    return ok()


def main():
    results = []

    def check(name, ok):
        results.append(bool(ok))
        print(f"  {'LULUS' if ok else 'GAGAL'}  {name}", flush=True)

    folder = tempfile.TemporaryDirectory(prefix="iris-bridge-", ignore_cleanup_errors=True)
    procs = {LOCAL: broker(folder.name, LOCAL), CLOUD: broker(folder.name, CLOUD)}
    cloud_peer = Peer(CLOUD)
    cloud_peer.send("gate1/status", json.dumps({"state": "OFFLINE"}), retain=True)  # sisa sesi lama di broker publik
    time.sleep(0.3)
    local_peer = Peer(LOCAL)
    b = bridge.Bridge(P, {"host": "127.0.0.1", "port": LOCAL}, {"host": "cloud.uji", "port": CLOUD})
    socket.getaddrinfo = lambda host, *a, **k: real_getaddrinfo("127.0.0.1" if host == "cloud.uji" else host, *a, **k)
    try:
        b.start()
        wait(lambda: b.local.is_connected() and b.cloud.is_connected())
        time.sleep(0.5)
        check("status lama di broker publik tidak masuk", not local_peer.seen("gate1/status"))

        out = ["gate1/detection", "gate1/explain", "gate1/override", "server/heartbeat", "gate1/event"]
        for leaf in out:
            local_peer.send(leaf, "keluar")
        local_peer.send("gate1/status", "baru", retain=True)
        wait(lambda: all(cloud_peer.seen(x, "keluar") for x in out) and cloud_peer.seen("gate1/status", "baru"))
        check("semua topic lokal sampai ke publik", all(cloud_peer.seen(x, "keluar") for x in out))
        check("status di publik ikut diperbarui (retained)",
              any(g[3] for g in Peer(CLOUD).got if g[1:3] == ("gate1/status", "baru")))

        for leaf in ("zoneA/status", "zoneA/event", "zoneA/detection", "zoneA/override", "server/heartbeat", "gate1/status"):
            cloud_peer.send(leaf, "masuk")
        wait(lambda: local_peer.seen("zoneA/event", "masuk"))
        time.sleep(0.5)
        check("status dan event node lain masuk", local_peer.seen("zoneA/status", "masuk") and local_peer.seen("zoneA/event", "masuk"))
        check("detection, override, dan heartbeat dari publik ditolak",
              not any(local_peer.seen(x, "masuk") for x in ("zoneA/detection", "zoneA/override", "server/heartbeat")))
        check("node yang aktif di lokal tidak bisa ditimpa dari publik", not local_peer.seen("gate1/status", "masuk"))
        check("tidak ada pesan berputar", all(len(p.seen(x, y)) == 1 for p in (local_peer, cloud_peer)
                                              for x, y in (("gate1/event", "keluar"), ("zoneA/event", "masuk"))))

        # Internet mati, dan pencarian alamat broker publik menggantung 3 detik tiap percobaan
        def dns_down(host, *a, **k):
            if host == "cloud.uji":
                lookups.append(time.monotonic())
                time.sleep(3)
                raise socket.gaierror("tidak ada internet")
            return real_getaddrinfo(host, *a, **k)
        lookups = []
        socket.getaddrinfo = dns_down
        procs[CLOUD].terminate()
        procs[CLOUD].wait()
        end = time.monotonic() + 10
        while time.monotonic() < end:
            local_peer.send("gate1/detection", f"t{time.monotonic()}")
            time.sleep(0.1)
        time.sleep(0.3)
        late = [t - float(p[1:]) for t, leaf, p, _ in local_peer.got if leaf == "gate1/detection" and p.startswith("t")]
        check(f"internet mati: {len(late)} pesan lokal, paling telat {max(late) * 1000:.0f} ms, {len(lookups)} kali mencari alamat",
              len(late) >= 80 and max(late) < 0.3 and len(lookups) >= 2)

        socket.getaddrinfo = lambda host, *a, **k: real_getaddrinfo("127.0.0.1" if host == "cloud.uji" else host, *a, **k)
        procs[CLOUD] = broker(folder.name, CLOUD)
        back = Peer(CLOUD)
        wait(b.cloud.is_connected, 30)
        time.sleep(0.5)
        local_peer.send("gate1/event", "setelah")
        check("internet kembali, jembatan tersambung lagi", wait(lambda: back.seen("gate1/event", "setelah")))
    finally:
        socket.getaddrinfo = real_getaddrinfo
        b.stop()
        for p in procs.values():
            p.terminate()
            p.wait()
        folder.cleanup()
    print(f"{sum(results)}/{len(results)} lulus")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()

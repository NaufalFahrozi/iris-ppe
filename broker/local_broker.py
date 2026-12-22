"""Broker MQTT lokal (Mosquitto) di laptop server, supaya gerbang tidak bergantung pada internet.

    .venv\\Scripts\\python broker/local_broker.py setup     # sekali: sertifikat, password, berkas untuk ESP32
    .venv\\Scripts\\python broker/local_broker.py run       # nyalakan broker + jembatan ke broker publik

Lalu jalankan vision dan dashboard dengan IRIS_BROKER=local. Tanpa itu keduanya tetap memakai broker publik.

- Data laptop -> ESP32 cukup lewat WiFi yang sama, tidak lagi memutar lewat server di luar negeri.
- Jembatan meneruskan topic IRIS ke broker publik, jadi dashboard jarak jauh dan simulasi Wokwi tetap bisa ikut. Saat
  internet putus, bagian lokal jalan terus. `run --no-bridge` mematikannya.
- Dari broker publik hanya `status` dan `event` yang boleh masuk. `detection` dan `override` tidak, karena siapa pun
  bisa menulis di sana dan pesan "PATUH" palsu akan membuka gerbang.
- Beda dengan broker publik, broker ini meminta password, dan ESP32 hanya percaya sertifikat buatan `setup`.

Semua rahasia ada di broker/local/ dan firmware/src/local_broker.h; keduanya tidak di-commit. Setelah `setup`
dijalankan ulang, firmware harus di-flash ulang karena sertifikatnya ganti.
"""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "broker" / "local"
HEADER = ROOT / "firmware" / "src" / "local_broker.h"
MSYS = Path("C:/msys64/ucrt64/bin")
PORT = 8883


def tool(name: str) -> str:
    for path in (shutil.which(name), MSYS / f"{name}.exe", Path("C:/Program Files/mosquitto") / f"{name}.exe"):
        if path and Path(path).exists():
            return str(path)
    sys.exit(f"{name} belum terpasang (pacman -S mingw-w64-ucrt-x86_64-mosquitto, atau mosquitto.org/download).")


def lan_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # tidak mengirim apa pun; hanya menanyakan rute keluar
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def setup() -> None:
    LOCAL.mkdir(exist_ok=True)
    host, ip = socket.gethostname().lower(), lan_ip()

    def openssl(*args):
        subprocess.run([tool("openssl"), *args], cwd=LOCAL, check=True, capture_output=True,
                       env={**os.environ, "MSYS_NO_PATHCONV": "1"})

    # Kunci EC P-256: handshake TLS di ESP32 jauh lebih ringan daripada RSA 2048
    for name in ("ca", "server"):
        openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", f"{name}.key")
    openssl("req", "-x509", "-new", "-key", "ca.key", "-sha256", "-days", "365", "-subj", "/CN=IRIS local CA",
            "-addext", "basicConstraints=critical,CA:TRUE", "-out", "ca.crt")
    (LOCAL / "san.cnf").write_text(
        f"subjectAltName=DNS:{host}.local,DNS:{host},DNS:localhost,IP:127.0.0.1,IP:{ip}\n"
        "basicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n", encoding="ascii")
    openssl("req", "-new", "-key", "server.key", "-subj", f"/CN={host}.local", "-out", "server.csr")
    openssl("x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial", "-sha256",
            "-days", "365", "-extfile", "san.cnf", "-out", "server.crt")
    for f in ("ca.key", "server.csr", "san.cnf", "ca.srl"):  # kunci CA tidak dipakai lagi, jadi tidak disimpan
        (LOCAL / f).unlink(missing_ok=True)

    users = {u: secrets.token_urlsafe(18) for u in ("server", "node")}
    passwd = LOCAL / "passwd"
    passwd.write_text("".join(f"{u}:{p}\n" for u, p in users.items()), encoding="ascii")
    subprocess.run([tool("mosquitto_passwd"), "-U", str(passwd)], check=True, capture_output=True)
    (LOCAL / "client.env").write_text(
        f"MQTT_HOST=localhost\nMQTT_PORT={PORT}\nMQTT_USERNAME=server\nMQTT_PASSWORD={users['server']}\n"
        f"MQTT_CA_FILE={(LOCAL / 'ca.crt').as_posix()}\n", encoding="ascii")
    ca = (LOCAL / "ca.crt").read_text(encoding="ascii").strip()
    HEADER.write_text(f"""// Dibuat broker/local_broker.py setup. JANGAN di-commit: berisi password broker lokal.
#pragma once
constexpr const char* LOCAL_BROKER_NAME = "{host}";      // dicari lewat mDNS sebagai {host}.local
constexpr const char* LOCAL_BROKER_TLS_NAME = "{host}.local";
constexpr const char* LOCAL_BROKER_IP = "{ip}";  // cadangan kalau mDNS tidak menjawab
constexpr int LOCAL_BROKER_PORT = {PORT};
constexpr const char* LOCAL_BROKER_USERNAME = "node";
constexpr const char* LOCAL_BROKER_PASSWORD = "{users['node']}";
static const char LOCAL_BROKER_CA[] = R"EOF(
{ca}
)EOF";
""", encoding="utf-8")
    print(f"Siap. Nama {host}.local, IP {ip}. Flash ulang firmware supaya ESP32 mengenal broker ini.")


def write_config(prefix: str, bridge: bool, port: int) -> Path:
    # ESP32 (user node) tidak boleh berpura-pura jadi server vision, dan sebaliknya
    (LOCAL / "acl").write_text(f"""user server
topic readwrite {prefix}/#
topic read $SYS/#
user node
topic read {prefix}/server/#
topic read {prefix}/+/detection
topic read {prefix}/+/override
topic write {prefix}/+/status
topic write {prefix}/+/event
topic write {prefix}/+/trace
""", encoding="ascii")
    p = LOCAL.as_posix()
    conf = f"""# Dibuat otomatis oleh local_broker.py run
listener {port}
allow_anonymous false
password_file {p}/passwd
acl_file {p}/acl
cafile {p}/ca.crt
certfile {p}/server.crt
keyfile {p}/server.key
persistence false
set_tcp_nodelay true
log_type error
log_type warning
log_type notice
"""
    if bridge:
        import certifi
        conf += f"""
connection iris-cloud
address broker.hivemq.com:8883
bridge_cafile {Path(certifi.where()).as_posix()}
bridge_protocol_version mqttv50
remote_clientid iris-bridge-{secrets.token_hex(4)}
cleansession true
notifications false
restart_timeout 5 30
topic {prefix}/# out 0
topic {prefix}/+/status in 0
topic {prefix}/+/event in 0
"""
    path = LOCAL / "mosquitto.conf"
    path.write_text(conf, encoding="ascii")
    return path


def run(bridge: bool, port: int) -> None:
    if not (LOCAL / "server.crt").exists():
        sys.exit("Jalankan `local_broker.py setup` dulu.")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    prefix = os.getenv("MQTT_TOPIC_PREFIX", "sic8-montblanc/iris")
    print(f"[BROKER] port {port}, IP {lan_ip()}, prefix {prefix}, jembatan {'ke broker.hivemq.com' if bridge else 'mati'}", flush=True)
    try:
        sys.exit(subprocess.run([tool("mosquitto"), "-c", str(write_config(prefix, bridge, port))]).returncode)
    except KeyboardInterrupt:
        pass


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["setup", "run"])
    ap.add_argument("--no-bridge", action="store_true", help="tanpa sambungan ke broker publik")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    setup() if args.action == "setup" else run(not args.no_bridge, args.port)


if __name__ == "__main__":
    main()

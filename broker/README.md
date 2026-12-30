<img src="../docs/assets/readme/plat-broker.svg" width="100%" alt="IRIS, broker lokal">

# Broker lokal

Bawaannya, laptop dan ESP32 bertukar pesan lewat broker publik HiveMQ. Praktis, tetapi gerbang ikut berhenti saat internet
putus, dan siapa pun yang tahu topic-nya bisa mengirim pesan. Folder ini memindahkan brokernya ke laptop, dengan TLS dan
password.

```
ESP32 ──► Mosquitto di laptop ──► bridge.py ──► broker publik (untuk dashboard jarak jauh)
               ▲
       vision dan dashboard
```

Kalau internet mati, yang terputus cuma bagian kanan.

```powershell
.venv\Scripts\python broker/local_broker.py setup    # sekali: buat sertifikat dan password, lalu flash ulang ESP32
.venv\Scripts\python broker/local_broker.py run
$env:IRIS_BROKER = "local"                            # di jendela vision dan dashboard
```

Butuh Mosquitto dan OpenSSL, cara memasangnya di [docs/menjalankan.md](../docs/menjalankan.md#memakai-broker-lokal).
Sertifikat dan password tersimpan di `broker/local/` dan tidak ikut ke git.

> [!NOTE]
> Baru diuji di laptop dengan ESP32 tiruan. Median waktu kirim 0,6 ms, dibanding 502 ms lewat broker publik, tanpa WiFi.

| Berkas | Tugasnya |
|---|---|
| [`local_broker.py`](local_broker.py) | `setup` dan `run` |
| [`bridge.py`](bridge.py) | meneruskan pesan ke broker publik di thread terpisah, supaya internet mati tidak menahan pesan lokal |
| [`test_bridge.py`](test_bridge.py) | tes jembatan dengan dua Mosquitto, tanpa internet |

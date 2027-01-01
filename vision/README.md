<img src="../docs/assets/readme/plat-vision.svg" width="100%" alt="IRIS, vision">

Program di laptop yang membaca kamera, menilai tiap orang, lalu mengirim hasilnya lewat MQTT.

```
camera.py → YOLO26m + ByteTrack → features.py → ppe_classifier.py → run_vision.py → MQTT
 gambar        orang, helm,         17 fitur        dipakai atau        yang paling
 terbaru       rompi, kepala        per orang       cuma dibawa?        parah dikirim
```

```powershell
# dari root repo: lihat nama kamera yang tercolok, lalu pakai namanya
.venv\Scripts\python vision/cameras.py
.venv\Scripts\python vision/run_vision.py --source "JETE-W7" --node gate1 --show

# tidak punya kamera? kirim data contoh ke ESP32 dan dashboard
.venv\Scripts\python vision/sim_publisher.py --node gate1 --scenario demo
```

Bobot YOLO di-download dulu ke `models/`, caranya di [README utama](../README.md#coba-sendiri). Opsi lain, termasuk threshold helm
dan exposure webcam, ada di [docs/menjalankan.md](../docs/menjalankan.md).

| File | Tugasnya |
|---|---|
| [`run_vision.py`](run_vision.py) | menjalankan semuanya, menggambar window anotasi, mengirim `detection` dan `heartbeat` |
| [`camera.py`](camera.py) | selalu memberi gambar terbaru, supaya keputusan tidak dibuat dari gambar lama |
| [`cameras.py`](cameras.py) | daftar kamera dan membukanya lewat nama, karena nomornya bergeser |
| [`features.py`](features.py) | mengubah bounding box YOLO jadi 17 fitur per orang |
| [`ppe_classifier.py`](ppe_classifier.py) | menjalankan classifier dan merekam CSV untuk melatihnya |
| [`compliance.py`](compliance.py) | merata-rata keputusan selama 1 detik dan menghitung lama pelanggaran tiap orang; aturan manual Stage 2 juga di sini, sebagai fallback kalau modelnya tidak ada |
| [`explain.py`](explain.py) | fitur mana yang paling mendorong keputusan, tampil di dashboard |
| [`preview_server.py`](preview_server.py) | gambar kamera untuk dashboard, hanya bisa dibuka di laptop ini |
| [`latency.py`](latency.py), [`bench_camera.py`](bench_camera.py) | alat ukur latency dan kamera |

Tesnya skrip biasa tanpa kamera: jalankan `test_*.py` satu per satu dengan `.venv\Scripts\python`.

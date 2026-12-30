<img src="../docs/assets/readme/plat-vision.svg" width="100%" alt="IRIS, vision">

# Vision

Bagian yang melihat. Berjalan di laptop: kamera masuk, keputusan keluar lewat MQTT.

```
camera.py → YOLO26m + ByteTrack → features.py → ppe_classifier.py → run_vision.py → MQTT
 gambar        orang, helm,         17 angka        dipakai atau        yang paling
 terbaru       rompi, kepala        per orang       cuma dibawa?        parah dikirim
```

```powershell
# gerbang dengan webcam nomor 1 (dari root repo)
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show

# tidak punya kamera? kirim data contoh ke ESP32 dan dashboard
.venv\Scripts\python vision/sim_publisher.py --node gate1 --scenario demo
```

Bobot YOLO diunduh dulu ke `models/`, caranya di [README utama](../README.md#coba-sendiri). Opsi lain, termasuk ambang helm
dan eksposur webcam, ada di [docs/menjalankan.md](../docs/menjalankan.md).

| Berkas | Tugasnya |
|---|---|
| [`run_vision.py`](run_vision.py) | menjalankan semuanya, menggambar jendela anotasi, mengirim `detection` dan `heartbeat` |
| [`camera.py`](camera.py) | selalu memberi gambar terbaru, supaya keputusan tidak dibuat dari gambar lama |
| [`features.py`](features.py) | mengubah kotak YOLO jadi 17 angka per orang |
| [`ppe_classifier.py`](ppe_classifier.py) | menjalankan classifier dan merekam CSV untuk melatihnya |
| [`compliance.py`](compliance.py) | aturan buatan tangan dari Stage 2, dipakai kalau modelnya tidak ada |
| [`explain.py`](explain.py) | angka mana yang paling mendorong keputusan, tampil di dashboard |
| [`preview_server.py`](preview_server.py) | gambar kamera untuk dashboard, hanya bisa dibuka di laptop ini |
| [`latency.py`](latency.py), [`bench_camera.py`](bench_camera.py) | alat ukur latensi dan kamera |

Tesnya skrip biasa tanpa kamera: jalankan `test_*.py` satu per satu dengan `.venv\Scripts\python`.

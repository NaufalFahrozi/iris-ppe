# Menjalankan IRIS

Pemasangan dari nol ada di [README](../README.md#coba-sendiri). Halaman ini berisi perintah lengkapnya.

## Menjalankan semuanya

```powershell
# 1. Dashboard (data live dari MQTT)
.venv\Scripts\streamlit run dashboard/app.py

# 2. Kamera: buka http://localhost:8501, tekan "Kamera dan data", lalu pilih kamera untuk gerbang dan zona.
#    Dashboard menyalakan vision-nya sendiri. Menutup halaman browser tidak mematikan kamera; mematikan program dashboard iya.

# 3. ESP32 (dari folder firmware/): salin src/secrets.example.h jadi src/secrets.h,
#    isi nama dan password WiFi (harus 2,4 GHz dan WPA2; ESP32 tidak bisa 5 GHz), lalu:
pio run -e esp32dev -t upload
pio device monitor
#    Tanpa rakitan: buka proyek Wokwi, tekan ▶, tunggu "[MQTT] connected", lalu geser SOURCE ke LIVE.
```

### Vision dari terminal

Untuk merekam dataset, melihat jendela anotasi, atau memakai opsi lain. Satu titik hanya bisa dikirimi satu vision, jadi
matikan dulu kamera titik itu di dashboard.

```powershell
.venv\Scripts\python vision/cameras.py                       # nama kamera yang tercolok
.venv\Scripts\python vision/run_vision.py --source "JETE-W7" --node gate1 --show
```

`--source` menerima nama kamera (cukup sebagian, asal khas), nomornya, berkas video, atau alamat stream. Pakai nama:
nomornya bergeser tiap ada kamera yang dicolok atau dicabut. Tambahkan `--preview-port 8765` kalau gambarnya mau tampil di
dashboard (hanya di laptop ini).

### HP sebagai kamera kedua

Sambungkan HP sebagai webcam (di laptop tim lewat Smart Connect) dan nyalakan kameranya di HP. Namanya lalu muncul di
pilihan kamera. Selama HP belum mengirim gambar, aplikasinya cuma mengirim gambar diam; vision menolaknya dan
dashboard menulis "Gambarnya diam".

## Memakai broker lokal

Supaya gerbang tidak bergantung pada internet. Butuh Mosquitto dan OpenSSL
(`pacman -S mingw-w64-ucrt-x86_64-mosquitto` di MSYS2, atau dari mosquitto.org).

```powershell
.venv\Scripts\python broker/local_broker.py setup    # sekali; membuat sertifikat dan password, lalu flash ulang ESP32
.venv\Scripts\python broker/local_broker.py run
$env:IRIS_BROKER = "local"                            # di jendela vision dan dashboard
```

Setelah `setup`, `start-iris.bat` memakainya otomatis. Saat pertama jalan, Windows menanyakan izin firewall: pilih
*Allow*, kalau tidak ESP32 tidak bisa masuk. Cara kerjanya ada di [design.md](design.md) bagian 5.

## Melatih classifier dari data sendiri (Stage 3)

Cukup tiga langkah. Panduan lengkapnya, termasuk pembagian babak rekaman, ada di
[docs/panduan-rekam-dataset.md](panduan-rekam-dataset.md).

```powershell
# 1. Rekam. Tombol 1-4 = label (PATUH / TANPA_HELM / TANPA_ROMPI / TANPA_APD), 0 = jeda.
#    Tambahkan --no-mqtt kalau cuma mau merekam tanpa menyambung ke broker.
.venv\Scripts\python vision/run_vision.py --source "JETE-W7" --node gate1 --show --log-csv data/ppe-clf/raw/sesi01.csv

# 2. Cek apakah datanya sudah cukup (target tiap kelas: minimal 5 segmen dan 300 baris)
.venv\Scripts\python training/dataset_stats.py

# 3. Latih dan evaluasi. Hasilnya models/ppe-clf.joblib, plus metrik dan grafik di docs/assets/classifier/
.venv\Scripts\python training/train_classifier.py
```

Begitu `models/ppe-clf.joblib` ada, `run_vision.py` otomatis memakainya. Kalau file itu belum ada, ia kembali ke
aturan geometri. Hasil evaluasinya juga otomatis muncul di dashboard.

<details>
<summary><b>Perintah lain: simulator, uji otomatis, Wokwi, unit test</b></summary>

<br>

| Untuk apa | Perintah (dari root repo) |
|---|---|
| Simulator server vision (tanpa kamera) | `.venv\Scripts\python vision/sim_publisher.py --node gate1 --scenario demo` |
| Cek kabel rakitan: semua keluaran menyala bergiliran, tanpa WiFi dan kamera | `pio run -d firmware -e esp32cek -t upload` |
| Build firmware versi Wokwi | `cd firmware` lalu `pio run -e wokwi` |
| Ekspor proyek wokwi.com | `.venv\Scripts\python firmware/export_wokwi_web.py`, lalu tempel isi `firmware/wokwi-web/` ke editor |
| Tes otomatis | `vision/test_*.py`, `training/test_person_split.py`, `dashboard/test_*.py`, masing-masing dengan `.venv\Scripts\python` |
| Firmware di ESP32 tiruan (butuh g++) | `.venv\Scripts\python firmware/test/host/run_host.py` |
| Pakai aturan geometri saja, sebagai pembanding | tambahkan `--no-classifier` di `run_vision.py` |
| Dashboard dilihat dari HP di WiFi yang sama | `.venv\Scripts\streamlit run dashboard/app.py --server.address 0.0.0.0`, lalu buka `http://<IP laptop>:8501` di HP. Perangkat lain cuma bisa melihat: tanpa diamkan bunyi, ganti sumber data, dan gambar kamera. Tidak ada login, jadi pakai hotspot sendiri |
| Helm yang dipakai berwarna gelap | tambahkan `--helmet-bright 0`. Bawaannya 0,7, supaya rambut gelap tidak dikira helm |
| Palang tertahan dan layar menulis LAMPU | Gambar terlalu gelap (di bawah 0,08). Nyalakan lampu. Kalau memang mau dimatikan, tambahkan `--min-light 0` |
| Webcam cuma memberi 15 gambar baru per detik | Biasanya karena ruangan kurang terang. Tambah lampu. `--exposure -5` mengunci eksposur supaya kembali ±30, tetapi gambarnya jauh lebih gelap, jadi hanya untuk tempat yang terang sekali |
| Helm atau rompi susah terdeteksi | tambahkan `--conf-helmet 0.2 --conf-vest 0.3` |

Panduan uji dan demo langkah demi langkah ada di [docs/demo-runbook.md](demo-runbook.md).

Satu hal yang perlu diingat: satu node cukup dilayani **satu** server vision. Kalau dua laptop sama-sama menjalankan
`--node gate1`, ESP32 akan menerima dua aliran deteksi yang saling bertentangan. Laptop lain cukup membuka dashboard
(boleh banyak sekaligus) atau memakai node lain, misalnya `--node zoneA`.

</details>

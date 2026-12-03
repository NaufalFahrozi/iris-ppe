<div align="center">

<img src="docs/assets/readme/banner.svg" alt="IRIS — kamera mendeteksi helm dan rompi pekerja, palang gerbang terbuka saat patuh dan menutup saat helm dilepas" width="100%">

<h3>Gerbang APD yang <i>melihat</i>: helm dan rompi dicek kamera, palang dibuka ESP32, pelanggaran dilaporkan ke dashboard.</h3>

<p>
<img src="https://img.shields.io/badge/SIC%20Batch%208-Stage%202%20%E2%80%94%20%232%20dari%2088%20tim-f59e0b?style=for-the-badge" alt="SIC Batch 8 Stage 2: peringkat 2 dari 88 tim">
<img src="https://img.shields.io/badge/Stage%203-sedang%20dikerjakan-38bdf8?style=for-the-badge" alt="Stage 3 sedang dikerjakan">
</p>

<p>
<img src="https://img.shields.io/badge/ESP32-PlatformIO-E7352C?logo=espressif&logoColor=white" alt="ESP32">
<img src="https://img.shields.io/badge/YOLO26m-Ultralytics-111F68" alt="YOLO26m">
<img src="https://img.shields.io/badge/scikit--learn-classifier-F7931E?logo=scikitlearn&logoColor=white" alt="scikit-learn">
<img src="https://img.shields.io/badge/MQTT-HiveMQ%20TLS-660066?logo=mqtt&logoColor=white" alt="MQTT HiveMQ">
<img src="https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
<img src="https://img.shields.io/badge/Plotly-charts-3F4F75?logo=plotly&logoColor=white" alt="Plotly">
<img src="https://img.shields.io/badge/Wokwi-simulasi-2D9C6F" alt="Wokwi">
<img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
<img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="Lisensi AGPL-3.0">
</p>

<b>
<a href="https://drive.google.com/file/d/1giYchnkk2TzmtZAvprm3sBxQMqTbNg5-/view?usp=drive_link">🎬 Video demo Stage 2</a> ·
<a href="https://wokwi.com/projects/479194485722835969">🔌 Coba di Wokwi</a> ·
<a href="https://github.com/NaufalFahrozi/iris-ppe/releases/tag/model-v1">🧠 Unduh model</a> ·
<a href="#-mulai-cepat">⚡ Mulai cepat</a> ·
<a href="docs/design.md">📐 Desain lengkap</a>
</b>

</div>

<br>

> **TL;DR (English).** IRIS is a PPE compliance gate built by Team Montblanc (Universitas Mulawarman) for Samsung
> Innovation Campus Batch 8. A webcam feeds a fine-tuned **YOLO26m** detector, a **scikit-learn** classifier decides
> per person whether the helmet and vest are actually *worn*, and the verdict travels over **MQTT (TLS)** to an
> **ESP32** that drives a servo barrier, LEDs, buzzer and OLED. A **Streamlit** dashboard shows live compliance.
> Stage 2 (IoT) ranked **#2 of 88 teams**; Stage 3 (AI) is in progress.

---

## 🦺 Kenapa IRIS?

Di area kerja berisiko (konstruksi, pabrik, tambang), pengecekan Alat Pelindung Diri (APD) / *Personal Protective
Equipment* (PPE) biasanya dilakukan manual: tergantung siapa yang jaga, gampang kelewat, dan tidak ada catatannya.
IRIS bikin pengecekan itu **otomatis, konsisten, dan tercatat**, tanpa merekam wajah atau menyimpan video.

<table>
<tr>
<td width="50%" valign="top">

### 🚧 Mode Gerbang (preventif)
Kamera di pintu masuk. Palang **hanya terbuka kalau semua orang** di area masuk pakai helm **dan** rompi. Pengecekan
jalan terus selama palang terbuka: ada pelanggar yang nyelonong masuk, palang langsung menutup dan alarm bunyi.

</td>
<td width="50%" valign="top">

### 📹 Mode Monitoring Zona (detektif)
Kamera ala CCTV di area kerja. Lepas helm sebentar? Diabaikan. Lebih dari **3 detik** → peringatan (LED kuning).
Lebih dari **8 detik** → alarm (buzzer, LED merah, event ke dashboard). Pakai lagi → reset otomatis.

</td>
</tr>
<tr>
<td valign="top">

### 🛡️ Fail-safe
Server vision kirim *heartbeat* tiap detik. Kalau berhenti lebih dari **8 detik**, ESP32 masuk `FAULT`: gerbang
**terkunci**, OLED menampilkan `OFFLINE`. Lebih baik terkunci daripada terbuka tanpa pengawasan.

</td>
<td valign="top">

### 🔒 Privasi duluan
Tidak ada *face recognition*, tidak ada video yang disimpan. Yang dikirim lewat MQTT cuma angka dan status
(jumlah orang, kelas, durasi pelanggaran).

</td>
</tr>
</table>

## 📊 Dalam angka

Semua angka di bawah **sudah diukur**, sumbernya ditautkan. Yang belum diukur ditulis apa adanya.

<table>
<tr>
<td align="center"><h2>#2 / 88</h2>tim di Stage 2 SIC Batch 8<br><sub>skor rata-rata 91</sub></td>
<td align="center"><h2>0,846</h2>mAP50 di test set publik<br><sub>data yang tidak dipakai training</sub></td>
<td align="center"><h2>~78 FPS</h2>YOLO26m + ByteTrack, 640 px<br><sub>laptop RTX 4050</sub></td>
</tr>
<tr>
<td align="center"><h2>6 / 6</h2>skenario uji utama T1–T6 lulus<br><sub>webcam, helm & rompi asli</sub></td>
<td align="center"><h2>&lt; 1,2 s</h2>kamera → broker → palang bergerak<br><sub>uji end-to-end T1–T5 (0,78–1,12 s)</sub></td>
<td align="center"><h2>⏳</h2>metrik classifier Stage 3<br><sub>menunggu rekaman dataset tim</sub></td>
</tr>
</table>

<sub>Sumber: <a href="docs/assets/model/metrics.md">metrik model</a> · <a href="docs/testing-log.md">log pengujian</a>.
FPS = <code>model.track</code> tanpa tampilan/MQTT; pipeline lengkap ±75 FPS (uji V9).</sub>

## 👀 Lihat langsung

<div align="center">

<img src="docs/assets/readme/dashboard-sim.png" alt="Dashboard Streamlit IRIS dalam mode simulasi: kartu gerbang dan zona, prediksi model, sensor fisik, grafik kepatuhan" width="100%">

<sub><b>Dashboard Streamlit (mode simulasi).</b> Kartu per node, prediksi classifier + keyakinannya, sensor fisik,
compliance rate, pelanggaran per waktu, event terbaru, dan tombol <i>Reset alarm</i> yang dikirim balik ke ESP32.</sub>

<img src="docs/assets/readme/dashboard-prediksi.png" width="49%" alt="Tab Prediksi model: pita waktu kelas classifier per node dan peluang tiap kelas">
<img src="docs/assets/readme/dashboard-pelanggaran.png" width="49%" alt="Tab Pelanggaran: jumlah event ditolak/alarm per 30 detik menurut APD yang kurang">

<sub>Tab <b>Prediksi model</b> (kelas classifier dari waktu ke waktu + peluang tiap kelas) dan tab <b>Pelanggaran</b>
(event per 30 detik, ditumpuk menurut APD yang kurang). Angka di tangkapan ini data contoh, bukan hasil lapangan.</sub>

<br><br>

<img src="docs/assets/readme/oled-gate-granted.png" width="19%" alt="OLED: MASUK, APD lengkap">
<img src="docs/assets/readme/oled-gate-denied.png" width="19%" alt="OLED: DITOLAK, kurang helm dan rompi">
<img src="docs/assets/readme/oled-zone-warning.png" width="19%" alt="OLED: AWAS, kurang helm, durasi 3 detik">
<img src="docs/assets/readme/oled-zone-alarm.png" width="19%" alt="OLED: ALARM, kurang helm, durasi 8 detik">
<img src="docs/assets/readme/oled-gate-fault.png" width="19%" alt="OLED: OFFLINE, gerbang terkunci">

<sub><b>Layar OLED ESP32</b> (tangkapan simulasi Wokwi Stage 2): masuk · ditolak · peringatan 3 s · alarm 8 s · fail-safe.</sub>

<br><br>

<img src="docs/assets/irisan1/wokwi-circuit.png" alt="Rangkaian ESP32 di Wokwi: input di kiri (switch, tombol), output di kanan (buzzer, OLED, LED, servo)" width="70%">

<sub><b>Rangkaian di Wokwi.</b> Input di kiri, output di kanan. Satu ESP32 bisa jadi gerbang atau zona lewat switch
<code>ROLE</code>; switch <code>SOURCE</code> memilih data asli (MQTT) atau tombol uji.
<a href="https://wokwi.com/projects/479194485722835969">Buka & jalankan di browser →</a></sub>

</div>

> 🎞️ **Slot GIF demo Stage 3:** belum ada. Nanti diisi cuplikan rakitan fisik (webcam → palang servo asli) setelah
> video Stage 3 direkam.

## 🧠 Cara kerjanya

<div align="center">
<img src="docs/assets/readme/architecture.svg" alt="Arsitektur IRIS: webcam ke server vision (YOLO26m, ByteTrack, 23 fitur, classifier scikit-learn), lewat broker MQTT HiveMQ TLS ke ESP32 gerbang, ESP32 zona, dan dashboard Streamlit" width="100%">
</div>

**Alurnya, versi singkat:**

1. **Lihat.** YOLO26m (di-*fine-tune* dari bobot COCO pakai 5 dataset publik) mencari kotak `person`, `head`,
   `helmet`, dan `safety-vest` di tiap frame. ByteTrack memberi ID ke tiap orang supaya durasi pelanggarannya bisa dihitung.
2. **Pahami.** Kotak-kotak itu diubah jadi **23 angka per orang** (keyakinan dan posisi helm/rompi/kepala relatif
   terhadap badan). Dari angka itu, **classifier scikit-learn** memutuskan: helm dan rompi benar-benar *dipakai*, atau
   cuma ditenteng? Model terbaik dipilih otomatis dari Decision Tree / Random Forest / Logistic Regression lewat
   cross-validation.
3. **Kirim.** Hasilnya dipublish ke broker MQTT (TLS) sebagai `detection.prediction` beserta *heartbeat*.
4. **Bertindak.** ESP32 tidak punya `if-else` per sensor. Ia cukup mencari kelas yang diterima di tabel `CLASS_TABLE`
   lalu menjalankan aksinya:

| Kelas dari model | 🚧 Gerbang | 📹 Zona | Aktuator |
|---|---|---|---|
| `KOSONG` | `IDLE` | `NORMAL` | palang tertutup, LED mati |
| `PATUH` | `GRANTED` | `NORMAL` | servo buka 5 s, LED hijau, bip singkat |
| `TANPA_HELM` | `DENIED` | `WARNING` ≥ 3 s → `ALARM` ≥ 8 s | LED merah/kuning, buzzer, OLED "Kurang: HELM" |
| `TANPA_ROMPI` | `DENIED` | `WARNING` ≥ 3 s → `ALARM` ≥ 8 s | LED merah/kuning, buzzer, OLED "Kurang: ROMPI" |
| `TANPA_APD` | `DENIED` | `ALARM` langsung | LED merah, buzzer, relay sirene (opsional) |
| *(kelas tak dikenal)* | `DENIED` | `ALARM` | respons terkuat, demi keamanan |

5. **Laporkan.** ESP32 mengirim `status`, `event`, dan bacaan sensor fisik balik ke broker; dashboard menampilkannya
   dan bisa mengirim perintah `reset` ke ESP32.

> 💡 **Kenapa pakai classifier, bukan aturan geometri saja?** Di Stage 2, "helm dipakai" ditentukan aturan buatan
> tangan (tepi atas helm harus di 20% teratas kotak orang). Ambang seperti itu kita tebak sendiri. Classifier
> belajar batasnya dari data rekaman nyata, termasuk kasus helm ditenteng atau rompi disampirkan. Selama file
> modelnya belum ada, pipeline otomatis kembali ke aturan geometri (`model = "rule"`), jadi sistem tetap jalan.

<details>
<summary><b>🔁 State machine ESP32 (klik untuk buka)</b></summary>

<br>

**Gerbang**

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> IDLE: data & heartbeat masuk
    IDLE --> GRANTED: PATUH
    IDLE --> DENIED: ada pelanggar
    GRANTED --> DENIED: pelanggar masuk saat palang terbuka
    GRANTED --> IDLE: jendela buka 5 s habis
    DENIED --> GRANTED: semua patuh
    DENIED --> IDLE: KOSONG
    IDLE --> FAULT: tanpa data > 8 s
    GRANTED --> FAULT: tanpa data > 8 s
    DENIED --> FAULT: tanpa data > 8 s
```

**Zona**

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> NORMAL: data & heartbeat masuk
    NORMAL --> WARNING: melanggar ≥ 3 s
    WARNING --> ALARM: melanggar ≥ 8 s
    NORMAL --> ALARM: TANPA_APD
    WARNING --> NORMAL: patuh lagi
    ALARM --> NORMAL: patuh lagi (event cleared)
    NORMAL --> FAULT: tanpa data > 8 s
    WARNING --> FAULT: tanpa data > 8 s
    ALARM --> FAULT: tanpa data > 8 s
```

Tombol `RESET` (fisik) atau tombol *Reset alarm* di dashboard membungkam buzzer tanpa membuka palang.
Detail lengkap: [docs/design.md](docs/design.md) bagian 4.

</details>

<details>
<summary><b>📡 Kontrak MQTT (topic & payload)</b></summary>

<br>

Prefix default `sic8-montblanc/iris` (bisa diganti lewat env `MQTT_TOPIC_PREFIX`). Broker publik dipakai bersama,
jadi prefix ini untuk menghindari tabrakan, **bukan** pengaman.

| Topic | Arah | Isi |
|---|---|---|
| `<prefix>/<node>/detection` | server → ESP32, dashboard | orang terdeteksi + `prediction` dari classifier |
| `<prefix>/<node>/status` | ESP32 → dashboard | mode, state, palang, APD kurang, kelas yang dijalankan |
| `<prefix>/<node>/event` | ESP32 → dashboard | `granted`, `denied`, `warning`, `alarm`, `cleared`, `fault`, `recovered` |
| `<prefix>/<node>/sensors` | ESP32 → dashboard, logger | PIR, LDR, DHT11 (IR opsional), tiap 2 s |
| `<prefix>/<node>/override` | dashboard → ESP32 | `{"cmd":"reset"}` |
| `<prefix>/server/heartbeat` | server → ESP32 | `{"ts":...}` tiap 1 s |

Contoh `prediction` di dalam payload `detection`:

```json
"prediction": {
  "cls": "TANPA_HELM", "conf": 0.91, "model": "random_forest", "violation_s": 3.5,
  "probs": {"PATUH": 0.05, "TANPA_APD": 0.03, "TANPA_HELM": 0.91, "TANPA_ROMPI": 0.01}
}
```

Format lengkap semua payload: [docs/design.md](docs/design.md) bagian 5.

</details>

## 🔧 Hardware

| Komponen | Fungsi | Pin ESP32 |
|---|---|---|
| ESP32 DevKit | otak node: logika, WiFi, MQTT (TLS) | – |
| Servo SG90 | palang gerbang | GPIO 19 |
| LED hijau / kuning / merah + resistor | patuh / peringatan / pelanggaran | GPIO 18 / 17 / 16 |
| Buzzer aktif | alarm (di Wokwi: piezo pasif dengan nada PWM) | GPIO 23 |
| OLED SSD1306 128×64 (I2C) | status + APD yang kurang | SDA 22, SCL 21 |
| Push button ×4 | uji `PERSON` / `HELMET` / `VEST`, `RESET` supervisor | GPIO 25 / 26 / 27 / 14 |
| Slide switch ×2 | `ROLE` gerbang/zona, `SOURCE` live/uji | GPIO 32 / 33 |
| PIR HC-SR501 | ada gerakan di titik pantau | GPIO 34 |
| LDR | tingkat cahaya (dicatat, membantu analisis akurasi kamera) | GPIO 35 |
| DHT11 | suhu & kelembapan | GPIO 13 |
| IR obstacle · relay *(opsional)* | halangan · sirene/lampu alarm | GPIO 36 · GPIO 4 |
| Webcam USB | sumber gambar untuk server vision | – |

Sensor lingkungan **dicatat dan ditampilkan**, tapi sengaja **tidak** dipakai sebagai fitur classifier: cahaya atau
suhu tidak menentukan apakah seseorang memakai helm. Panduan rakit langkah demi langkah ada di
[`stage3-hardware/`](stage3-hardware/) (termasuk sketch tes per komponen).

## ⚡ Mulai cepat

### Cara paling gampang: launcher (Windows)

Double-click **`start-iris.bat`**, lalu pilih nomor:

| No | Mode |
|---|---|
| 1 / 2 | Gerbang / Zona dengan webcam (helm + rompi) |
| 3 / 4 | Gerbang / Zona latihan tanpa rompi (jangan untuk demo) |
| 5 | Simulator tanpa kamera (data contoh) |
| 6 | Dashboard saja (data live dari MQTT) |
| 7 | Dashboard mode simulasi (tanpa internet, ESP32, maupun kamera) |

Launcher mengecek venv, model, dan GPU, menyalakan dashboard, membuka dashboard + proyek wokwi.com di browser, lalu
menjalankan vision di jendela sendiri. Di wokwi.com tetap klik ▶ dan atur slide switch (`SOURCE` kiri = LIVE;
`ROLE` kiri = GATE, kanan = ZONE) sesuai petunjuk di layar launcher.

### Pasang dari nol

Butuh: Windows 10/11, [Git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`),
dan webcam. GPU NVIDIA disarankan; tanpa GPU tetap jalan di CPU, tapi jauh lebih lambat.

```powershell
git clone https://github.com/NaufalFahrozi/iris-ppe.git
cd iris-ppe
uv venv --python 3.12 .venv
uv pip install --python .venv torch torchvision --torch-backend=auto
uv pip install --python .venv -r requirements.txt
copy .env.example .env
mkdir models
curl.exe -L -o models/iris-best.pt https://github.com/NaufalFahrozi/iris-ppe/releases/download/model-v1/iris-best.pt
```

### Cuma mau lihat dashboard-nya? 30 detik

```powershell
.venv\Scripts\streamlit run dashboard/app.py -- --sim    # buka http://localhost:8501
```

Mode simulasi membuat data contoh di laptop sendiri: tanpa internet, ESP32, kamera, maupun model.

### Jalankan semuanya

```powershell
# 1. Dashboard (data live dari MQTT)
.venv\Scripts\streamlit run dashboard/app.py

# 2. Server vision: webcam → YOLO → classifier → MQTT
#    --source = nomor kamera (0 = kamera bawaan; di laptop tim, webcam USB = 1)
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show

# 3. ESP32: buka proyek wokwi.com, klik ▶, tunggu "[MQTT] connected", geser SOURCE ke LIVE
#    atau di rakitan fisik (dari folder firmware/):
#    salin src/secrets.example.h → src/secrets.h, isi WiFi, lalu
pio run -e esp32dev -t upload
pio device monitor
```

### Stage 3: latih classifier dari data sendiri

Tiga langkah, panduan lengkapnya di [docs/panduan-rekam-dataset.md](docs/panduan-rekam-dataset.md):

```powershell
# 1. Rekam: tombol 1-4 = label (PATUH / TANPA_HELM / TANPA_ROMPI / TANPA_APD), 0 = jeda
#    tambah --no-mqtt kalau rakitan ESP32 belum nyala
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --log-csv data/ppe-clf/raw/sesi01.csv

# 2. Cek datanya cukup (target tiap kelas OK: ≥ 5 segmen, ≥ 300 baris)
.venv\Scripts\python training/dataset_stats.py

# 3. Latih + evaluasi → models/ppe-clf.joblib + metrik & grafik di docs/assets/classifier/
.venv\Scripts\python training/train_classifier.py
```

Begitu `models/ppe-clf.joblib` ada, `run_vision.py` otomatis memakai classifier; tanpa file itu, ia kembali ke aturan
geometri. Dashboard juga otomatis menampilkan hasil evaluasinya.

<details>
<summary><b>🧰 Perintah lain (simulator, uji otomatis, dataset, training)</b></summary>

<br>

| Tujuan | Perintah (dari root repo) |
|---|---|
| Simulator server vision (tanpa kamera) | `.venv\Scripts\python vision/sim_publisher.py --node gate1 --scenario demo` |
| Uji logika ESP32 di Wokwi (mode tombol) | `.venv\Scripts\python firmware/test/run_tests.py` |
| Uji end-to-end MQTT di Wokwi | `.venv\Scripts\python firmware/test/mqtt_e2e.py gate` / `zone` |
| Build firmware versi Wokwi | `cd firmware` lalu `pio run -e wokwi` |
| Ekspor proyek wokwi.com | `.venv\Scripts\python firmware/export_wokwi_web.py` lalu tempel isi `firmware/wokwi-web/` ke editor |
| Unit test vision (21 tes) | `.venv\Scripts\python vision/test_compliance.py` dan `vision/test_features.py` (atau `pytest vision/`) |
| Aturan geometri saja (pembanding) | tambah `--no-classifier` di `run_vision.py` |
| Helm/rompi susah terdeteksi | tambah `--conf-helmet 0.2 --conf-vest 0.3` |

Panduan uji & demo: [docs/demo-runbook.md](docs/demo-runbook.md).

**Penting:** satu node hanya boleh dilayani **satu** server vision. Kalau dua laptop sama-sama menjalankan
`--node gate1`, ESP32 menerima dua aliran deteksi yang saling bertentangan. Laptop lain cukup membuka dashboard
(boleh banyak sekaligus) atau memakai node lain (`--node zoneA`).

</details>

## 🧪 Pengujian

Setiap irisan diuji dulu sebelum lanjut, dan semuanya dicatat di [docs/testing-log.md](docs/testing-log.md)
(input, hasil yang diharapkan, hasil aktual, status, bukti).

| ID | Skenario | Hasil |
|---|---|---|
| T1 | Satu orang, APD lengkap di gerbang | ✅ palang terbuka, LED hijau, `GRANTED` |
| T2 | Satu orang, rompi tidak dipakai | ✅ palang tertutup, buzzer, OLED "Kurang: ROMPI" |
| T3 | Server vision mati | ✅ `FAULT`, gerbang terkunci, OLED "OFFLINE" |
| T4 | Dua orang, satu tidak patuh | ✅ palang tetap tertutup |
| T5 | Pelanggar masuk saat palang terbuka | ✅ palang menutup + alarm |
| T6 | Zona: helm dilepas makin lama | ✅ abaikan → `WARNING` 3,1 s → `ALARM` 8,4 s → reset saat patuh |

<sub>Hasil uji resmi Stage 2 dengan webcam, helm, dan rompi asli; bukti di video demo dan
<code>docs/assets/demo/events-rekaman.csv</code>. Selain itu ada 8 uji logika Wokwi, 10 uji end-to-end MQTT, 13 uji
pipeline vision (termasuk bug yang ketemu dan perbaikannya), 5 uji dashboard, dan 21 unit test vision. Firmware
di-build untuk dua target: <code>esp32dev</code> (rakitan fisik) dan <code>wokwi</code>. Uji di board asli Stage 3 menyusul.</sub>

## 🗺️ Roadmap

**Stage 2 · IoT: Device & Hardware Discovery** ✅ selesai, peringkat 2 dari 88 tim
- [x] Gerbang + monitoring zona end-to-end (vision → MQTT → ESP32 → aktuator)
- [x] Fail-safe heartbeat, eskalasi berbasis durasi, timer per orang
- [x] YOLO26m dilatih di 5 dataset publik, rilis [`model-v1`](https://github.com/NaufalFahrozi/iris-ppe/releases/tag/model-v1)
- [x] Simulasi Wokwi, dashboard, laporan, video demo

**Stage 3 · AI: Crafting Thoughts for Machine** 🚧 sedang dikerjakan
- [x] Pipeline classifier scikit-learn (fitur, perekam dataset, training + evaluasi, inferensi live)
- [x] Firmware rakitan fisik: aktuator dari kelas ML, sensor PIR / LDR / DHT11
- [x] Dashboard pindah ke Streamlit, lengkap dengan mode simulasi
- [ ] Rakit hardware fisik dan uji di board asli
- [ ] Rekam dataset tim, latih classifier, masukkan metriknya ke laporan
- [ ] Video demo Stage 3

## 🗂️ Isi repo

```
iris-ppe/
├── vision/          # YOLO + ByteTrack + fitur + classifier + publisher MQTT (run_vision.py)
├── training/        # skrip training YOLO, evaluasi, dan training classifier sklearn
├── firmware/        # firmware ESP32 (PlatformIO) + rangkaian Wokwi + uji otomatis
├── dashboard/       # dashboard Streamlit + Plotly, mode live & simulasi
├── stage3-hardware/ # panduan rakit fisik + sketch tes komponen
├── data/ppe-clf/    # tempat CSV rekaman dataset classifier (tanpa gambar/wajah)
├── docs/            # desain, log uji, kontribusi, aset laporan
└── start-iris.bat   # launcher menu untuk Windows
```

## 👥 Tim Montblanc · Universitas Mulawarman

<table>
<tr>
<td align="center" width="25%"><a href="https://github.com/NaufalFahrozi"><img src="https://github.com/NaufalFahrozi.png?size=200" width="96" alt="Foto profil GitHub Muhammad Naufal Fahrozi"><br><b>Muhammad Naufal Fahrozi</b></a><br><sub>Project Lead &amp; System Integrator</sub></td>
<td align="center" width="25%"><a href="https://github.com/ChristianMahatma"><img src="https://github.com/ChristianMahatma.png?size=200" width="96" alt="Foto profil GitHub Christian Mahatma Bima Alpindo"><br><b>Christian Mahatma Bima Alpindo</b></a><br><sub>Hardware &amp; Embedded Engineer</sub></td>
<td align="center" width="25%"><a href="https://github.com/delima-sitompul"><img src="https://github.com/delima-sitompul.png?size=200" width="96" alt="Foto profil GitHub Tua Delima Sitompul"><br><b>Tua Delima Sitompul</b></a><br><sub>AI &amp; Backend Engineer</sub></td>
<td align="center" width="25%"><a href="https://github.com/whateverkmeans"><img src="https://github.com/whateverkmeans.png?size=200" width="96" alt="Foto profil GitHub Kalingga Dwindra Putraka"><br><b>Kalingga Dwindra Putraka</b></a><br><sub>Product &amp; Visual Designer</sub></td>
</tr>
</table>

Dibuat untuk **Samsung Innovation Campus Batch 8**. Siapa mengerjakan apa: [docs/contributions.md](docs/contributions.md).

## ⚠️ Keterbatasan (jujur aja)

- IRIS adalah **alat bantu pengawasan**, bukan pengganti prosedur K3.
- Akurasi bergantung pada cahaya, sudut kamera, oklusi, dan kerumunan. *Tailgating* belum tertutup 100%.
- Satu GPU punya kapasitas terbatas, dan server vision terpusat adalah titik tunggal kegagalan (karena itu ada fail-safe).
- Broker MQTT publik tidak memakai autentikasi dan tidak punya SLA. Host, port, kredensial, dan prefix dibaca dari
  konfigurasi, jadi bisa pindah ke broker ber-autentikasi tanpa mengubah logika.
- Wokwi tidak bisa menjalankan YOLO atau kamera, jadi server vision selalu berjalan di luar simulasi.

## 📚 Atribusi dataset

Model dilatih memakai **SH17 Dataset** (lisensi CC BY-NC-SA 4.0, non-komersial):

> H. M. Ahmad and A. Rahimi, "SH17: A dataset for human safety and personal protective equipment detection in
> manufacturing industry," arXiv:2407.04590, 2024. Sumber: https://github.com/ahmadmughees/SH17dataset

Ditambah **Ultralytics Construction-PPE** (AGPL-3.0, https://docs.ultralytics.com/datasets/detect/construction-ppe/)
serta [Construction Site Safety Image Dataset (Roboflow)](https://www.kaggle.com/datasets/snehilsanyal/construction-site-safety-image-dataset-roboflow)
(CC BY 4.0), [Safety Helmet and Reflective Jacket](https://www.kaggle.com/datasets/niravnaik/safety-helmet-and-reflective-jacket)
(Apache 2.0), dan [HardHat-Vest Dataset v3](https://www.kaggle.com/datasets/muhammetzahitaydn/hardhat-vest-dataset-v3) (CC0)
untuk memperkuat deteksi helm dan rompi. Dataset tidak disertakan di repo ini. Karena dilatih dengan SH17, **bobot model
mengikuti CC BY-NC-SA 4.0 (non-komersial)**.

## 📄 Lisensi

Kode di repo ini dirilis di bawah [GNU AGPL-3.0](LICENSE), selaras dengan Ultralytics YOLO.

<div align="center">
<br>
<sub>Dibuat dengan banyak kopi, cuma satu rompi, dan laptop yang sempat mati mendadak di tengah training. 🦺</sub>
</div>

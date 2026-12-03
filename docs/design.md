# Design — IRIS

Rancangan dasar (langkah 1). Penanggung jawab hardware/firmware: Christian; integrasi: Naufal.
Nilai yang ditandai *(tuning)* adalah nilai awal dan difinalkan saat pengujian.

## 1. Alur sistem

```mermaid
flowchart LR
    subgraph Input
        CAM[Kamera gerbang / zona]
        BTN[Push button<br/>reset supervisor + simulasi deteksi]
        SW[Slide switch<br/>peran & sumber data]
    end
    subgraph Server["Server vision (laptop RTX 4050)"]
        YOLO[YOLO26 + tracking<br/>+ aturan kepatuhan]
    end
    BROKER[(HiveMQ public broker<br/>broker.hivemq.com:8883 TLS)]
    subgraph Node["ESP32 node (Wokwi)"]
        LOGIC[State machine<br/>gerbang / zona]
    end
    subgraph Output
        SERVO[Servo palang]
        LED[LED hijau/kuning/merah]
        BUZ[Buzzer]
        OLED[OLED SSD1306]
        SER[Serial Monitor]
    end
    DASH[Dashboard Python<br/>paho-mqtt + Plotly]

    CAM --> YOLO -->|detection, heartbeat| BROKER --> LOGIC
    BTN --> LOGIC
    SW --> LOGIC
    LOGIC --> SERVO & LED & BUZ & OLED & SER
    LOGIC -->|status, event| BROKER --> DASH
    DASH -->|override| BROKER
```

Hasil deteksi YOLO diperlakukan sebagai **sensor virtual** yang masuk lewat MQTT. Wokwi tidak bisa menjalankan
kamera/YOLO, jadi pada mode uji (TEST) hasil deteksi disimulasikan dengan push button.

## 2. Komponen dan alasan pemilihan

| Komponen (part Wokwi) | Jumlah | Fungsi | Alasan teknis |
|---|---|---|---|
| ESP32 DevKit C v4 (`board-esp32-devkit-c-v4`) | 1 | Controller, logic, WiFi/MQTT | Wajib dari tugas; WiFi bawaan untuk MQTT; GPIO cukup untuk semua I/O |
| Servo SG90 (`wokwi-servo`) | 1 | Palang gerbang (0° tutup, 90° buka) | Aktuasi mekanis yang terlihat jelas di demo; dikendalikan PWM 50 Hz |
| LED hijau, kuning, merah (`wokwi-led`) + resistor 220 Ω | 3 + 3 | Status patuh / peringatan & gangguan / pelanggaran | Indikator murah, terbaca dari jauh; resistor membatasi arus ±(3,3−2)/220 ≈ 6 mA |
| Buzzer piezo (`wokwi-buzzer`) | 1 | Alarm audio | Peringatan yang tetap terdengar walau pekerja tidak melihat lampu; nada diatur PWM (LEDC) |
| OLED SSD1306 128×64 I2C (`board-ssd1306`) | 1 | Menampilkan status dan APD yang kurang | Informasi spesifik untuk pekerja ("HELM TIDAK TERDETEKSI"); I2C hanya butuh 2 pin |
| Push button (`wokwi-pushbutton`) | 4 | `RESET` supervisor; `PERSON`, `HELMET`, `VEST` untuk simulasi deteksi | Input fisik; satu-satunya input yang bisa diotomatisasi oleh scenario `wokwi-cli` (`set-control pressed`) |
| Slide switch (`wokwi-slide-switch`) | 2 | `ROLE` (GATE/ZONE), `SOURCE` (LIVE/TEST) | Pilihan mode yang terlihat di rangkaian; satu rangkaian bisa mendemokan kedua mode |
| Label teks (`wokwi-text`) | 4 | Keterangan INPUT/OUTPUT dan fungsi slide switch | Hanya visual di Wokwi, agar rangkaian mudah dibaca |
| Kamera (di luar Wokwi) | 1/titik | Sumber citra server vision | Komponen utama deteksi APD |

Catatan implementasi nyata (stage 3): tombol `PERSON/HELMET/VEST` hanya ada untuk mode uji; node lapangan cukup
punya `RESET`. Satu ESP32 per titik (gerbang/zona) dengan `ROLE` tetap. Servo diberi catu 5 V terpisah, dan buzzer
memakai modul atau transistor driver.

## 3. Pemetaan GPIO

Status: final (2026-10-30), lulus uji wokwi-cli, dicek visual di editor wokwi.com, dan sudah direview Christian.

Prinsip tata letak: **input di sisi kiri board, output di sisi kanan**, dan urutan komponen di diagram mengikuti
urutan pin dari atas ke bawah, sehingga kabel tidak saling silang (lihat `firmware/diagram.json`).

| GPIO | Sisi | Arah | Terhubung ke | Catatan |
|---|---|---|---|---|
| 32 | kiri | Input, pull-up internal | Slide switch `ROLE` (kaki tengah; kaki kiri ke GND) | Kiri = LOW = GATE, kanan (lepas) = HIGH = ZONE |
| 33 | kiri | Input, pull-up internal | Slide switch `SOURCE` | Kiri = LOW = LIVE (MQTT), kanan = HIGH = TEST (tombol) |
| 25 | kiri | Input, pull-up internal | Tombol `PERSON` → GND | Aktif LOW, toggle (mode TEST) |
| 26 | kiri | Input, pull-up internal | Tombol `HELMET` → GND | Aktif LOW, toggle (mode TEST) |
| 27 | kiri | Input, pull-up internal | Tombol `VEST` → GND | Aktif LOW, toggle (mode TEST) |
| 14 | kiri | Input, pull-up internal | Tombol `RESET` → GND | Aktif LOW; reset/ack alarm |
| 23 | kanan | Output (PWM) | Buzzer (+) | `ledcWriteTone` |
| 22 | kanan | I2C SDA | OLED SDA | I2C bisa di pin mana pun via `Wire.begin(SDA, SCL)` |
| 21 | kanan | I2C SCL | OLED SCL | |
| 19 | kanan | Output (PWM) | Servo PWM | LEDC 50 Hz via ESP32Servo |
| 18 | kanan | Output | 220 Ω → LED hijau → GND | |
| 17 | kanan | Output | 220 Ω → LED kuning → GND | |
| 16 | kanan | Output | 220 Ω → LED merah → GND | |
| 34 | kiri | Input-only | PIR HC-SR501 OUT (VCC 5 V) | Stage 3. HIGH = ada gerakan; pemanasan ±1 menit |
| 35 | kiri | Input-only, ADC1 | LDR AO (VCC 3V3) | Stage 3. 0..4095; `LDR_DARK_IS_HIGH` menentukan arah `light_pct` |
| 13 | kiri | Input | DHT11 DATA (VCC 3V3) | Stage 3. Suhu & kelembapan, dibaca tiap 2 s |
| 36 (VP) | kiri | Input-only | Modul IR obstacle OUT (VCC 3V3) | Stage 3, opsional (`USE_IR`). LOW = ada halangan |
| 4 | kanan | Output | Relay IN1 (VCC 5 V) | Stage 3, opsional (`USE_RELAY`). Aktif LOW, untuk lampu/sirene alarm |

**Rakitan fisik stage 3** (panduan wiring: `stage3-hardware/` di folder proyek): pin stage 2 tidak berubah; slide
switch diganti kabel jumper ke GND (posisi "kiri" = jumper terpasang). Buzzer di kit adalah **buzzer aktif**, jadi
firmware menyalakannya dengan `digitalWrite` (build Wokwi tetap memakai nada PWM karena piezo Wokwi pasif). ADC2
(GPIO 0, 2, 4, 12–15, 25–27) tidak bisa dibaca saat WiFi aktif, karena itu LDR memakai GPIO 35 (ADC1).

Pin yang **dihindari**: 0, 2, 5, 12, 15 (strapping), 6–11 (flash), 1/3 (UART Serial Monitor), 34–39 (input-only tanpa
pull-up internal). GPIO 16/17 aman pada modul ESP32-WROOM (DevKitC v4); pada modul WROVER keduanya dipakai PSRAM.

Perubahan dari draft v1: slide switch pindah dari GPIO 34/35 (perlu kabel 3V3) ke 32/33 dengan pull-up internal
(hanya perlu kabel GND), dan semua output dipindah ke sisi kanan agar wiring rapi.

**Power & ground:** semua komponen berbagi GND ESP32 (bus GND di kiri dan trunk bawah ke GND.1; buzzer ke GND.2,
OLED ke GND.3). OLED dari 3V3. Servo V+ dari pin 5V (di Wokwi; pada hardware nyata dari catu 5 V terpisah dengan ground
bersama).

## 4. State machine

Evaluasi dilakukan setiap loop dari **snapshot deteksi** terakhir: `person_count`, daftar pelanggar, APD yang kurang,
dan umur snapshot. Pada `SOURCE=LIVE` snapshot berasal dari MQTT; pada `SOURCE=TEST` dari tombol.

**Stage 3: aktuator digerakkan oleh kelas prediksi classifier.** Snapshot sekarang berisi `cls` (kelas ML),
`conf`, dan `person_count`. Firmware tidak lagi menghitung "patuh/tidak" sendiri: ia mencari baris kelas di tabel
`CLASS_TABLE` (`firmware/src/main.cpp`) lalu menjalankan aksinya.

| Kelas (`cls`) | Gerbang | Zona | Relay sirene | OLED |
|---|---|---|---|---|
| `kosong` | `IDLE` | `NORMAL` | — | SIAP / AMAN |
| `patuh` | `GRANTED` (jendela buka & rearm tetap berlaku) | `NORMAL` | — | MASUK / AMAN |
| `tanpa_helm` | `DENIED` | eskalasi: `NORMAL` < `ZONE_WARN_S` ≤ `WARNING` < `ZONE_ALARM_S` ≤ `ALARM` (durasi `violation_s`) | saat `ALARM` | "Kurang: HELM" |
| `tanpa_rompi` | `DENIED` | sama seperti `tanpa_helm` | saat `ALARM` | "Kurang: ROMPI" |
| `tanpa_apd` | `DENIED` + sirene | `ALARM` langsung | ya | "HELM + ROMPI" |
| `bahaya` (cadangan) | `DENIED` + sirene | `ALARM` langsung | ya | "AREA BAHAYA" |
| kelas tak dikenal | seperti `tanpa_apd` (fail-safe) | | | |

Nama kelas dinormalisasi (huruf kecil; `kurang_helm`/`kurang_rompi` disamakan dengan `tanpa_*`). Baris kedua OLED
selalu menampilkan output model, mis. `ML tanpa_helm 91%`, dan Serial mencetak `[ML] cls=... conf=...`.

Asal kelas dicatat sebagai `driver` di status:

| `driver` | Kapan | Sumber kelas |
|---|---|---|
| `ml` | `SOURCE=LIVE` dan server mengirim `prediction` | classifier scikit-learn di server |
| `rule` | `SOURCE=LIVE`, server lama tanpa `prediction` (mis. simulator stage 2) | orang terburuk dari `helmet`/`vest` per orang |
| `test` | `SOURCE=TEST` | tombol `PERSON/HELMET/VEST` meniru keluaran classifier |

Eskalasi zona untuk `tanpa_helm`/`tanpa_rompi` memakai durasi pelanggaran dari server (`violation_s`, hasil tracking
per orang; fallback timer lokal). Itu kebijakan waktu (berapa lama pelanggaran dibiarkan sebelum alarm, sama seperti
stage 2), bukan klasifikasi: jenis pelanggaran dan keputusan patuh/tidak tetap dari model.

### 4.1 Mode gerbang

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> IDLE: data/heartbeat kembali
    IDLE --> GRANTED: ada orang & semua patuh
    IDLE --> DENIED: ada pelanggar
    GRANTED --> DENIED: pelanggar masuk ROI (T5)
    GRANTED --> IDLE: ROI kosong / jendela buka habis
    DENIED --> GRANTED: semua patuh
    DENIED --> IDLE: ROI kosong
    IDLE --> FAULT: timeout
    GRANTED --> FAULT: timeout
    DENIED --> FAULT: timeout
```

| State | Palang | LED | Buzzer | OLED |
|---|---|---|---|---|
| `FAULT` | tertutup (terkunci) | kuning berkedip | — | "VISION OFFLINE" |
| `IDLE` | tertutup | — | — | "SIAP" |
| `GRANTED` | **terbuka** maks `OPEN_WINDOW_MS` | hijau | 1 bip pendek | "SILAKAN MASUK" |
| `DENIED` | tertutup | merah | bip berulang (bisa di-ack `RESET`) | APD yang kurang |

- Palang terbuka hanya jika **semua** orang di ROI patuh. Satu pelanggar → `DENIED`.
- Setelah `OPEN_WINDOW_MS` palang menutup (`IDLE`); jika antrean masih patuh, dibuka lagi pada evaluasi berikutnya.

### 4.2 Mode zona (monitoring)

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> NORMAL: data/heartbeat kembali
    NORMAL --> WARNING: durasi pelanggaran ≥ WARN_S
    WARNING --> ALARM: durasi ≥ ALARM_S
    WARNING --> NORMAL: patuh kembali
    ALARM --> NORMAL: patuh kembali (reset otomatis)
```

| State | LED | Buzzer | OLED | Event MQTT |
|---|---|---|---|---|
| `NORMAL` | hijau | — | "ZONA AMAN" (atau hitung mundur bila pelanggaran < `WARN_S`, diabaikan) | — |
| `WARNING` | kuning | — | APD yang kurang + durasi | `warning` |
| `ALARM` | merah | bip berulang (bisa di-ack `RESET`) | APD yang kurang + durasi | `alarm` |
| `FAULT` | kuning berkedip | — | "VISION OFFLINE" | `fault` |

Durasi pelanggaran: utamakan `violation_s` per orang dari server (berbasis tracking ID); jika tidak ada, ESP32
menghitung sendiri sejak pelanggar pertama terlihat (fallback durasi level frame).

### 4.3 Konstanta konfigurasi (`firmware/src/config.h`)

| Nama | Nilai awal | Arti |
|---|---|---|
| `FAILSAFE_TIMEOUT_MS` | 5000 *(tuning)* | Tanpa heartbeat/deteksi selama ini → `FAULT` |
| `OPEN_WINDOW_MS` | 5000 *(tuning)* | Lama palang terbuka per izin |
| `GATE_REARM_MS` | 2000 *(tuning)* | Jeda palang tertutup sebelum boleh dibuka lagi |
| `ZONE_WARN_S` | 3 *(tuning)* | Pelanggaran lebih singkat dari ini diabaikan |
| `ZONE_ALARM_S` | 8 *(tuning)* | Batas eskalasi ke alarm |
| `STATUS_PERIOD_MS` | 5000 | Publikasi status periodik |
| `SENSOR_PERIOD_MS` | 2000 | Baca & publish sensor lingkungan (DHT11 maks 1 Hz) |
| `USE_PIR`, `USE_LDR`, `USE_DHT`, `USE_IR`, `USE_RELAY` | true, true, true, false, false | Komponen yang terpasang (build Wokwi: sensor mati) |
| `BUZZER_ACTIVE` | true (Wokwi: false) | Buzzer aktif `digitalWrite`; pasif `ledcWriteTone` |
| `RELAY_ACTIVE_LOW`, `LDR_DARK_IS_HIGH` | true, true | Polaritas modul; cek saat uji hardware |

**WiFi:** SSID & password hotspot di `firmware/src/secrets.h` (salin dari `secrets.example.h`; masuk `.gitignore`).
Tanpa file itu firmware memakai `Wokwi-GUEST` dengan channel 6 (khusus simulasi). Build: `pio run -e esp32dev -t
upload` untuk hardware, `pio run -e wokwi` untuk simulasi (menambah `-DIRIS_WOKWI`).

## 5. MQTT (final irisan 2)

Broker `broker.hivemq.com:8883` (TLS). ESP32 memverifikasi sertifikat server dengan **Amazon Root CA 1**
(`firmware/src/ca_cert.h`; rantai: `Amazon RSA 2048 M04` → `Amazon Root CA 1`), bukan `setInsecure()`.
Prefix `<prefix>` = `sic8-montblanc/iris`. Semua payload JSON dan punya `ts` (detik Unix; ESP32 memakai NTP dan
mengirim `0` sebelum jam tersinkron).

| Topic | Arah | QoS / retain | Payload |
|---|---|---|---|
| `<prefix>/<node>/detection` | server → ESP32, dashboard | 0 | `{"ts":1793210995.2,"person_count":2,"persons":[{"id":1,"helmet":true,"vest":true,"violation_s":0.0},{"id":2,"helmet":false,"vest":true,"violation_s":4.5}],"violators":[2]}` |
| `<prefix>/<node>/status` | ESP32 → dashboard | 0 / **retain** | `{"ts":...,"node":"gate1","mode":"gate","source":"live","state":"DENIED","gate":"closed","missing":["helmet"],"person_count":2,"violation_s":0.0,"cls":"tanpa_helm","conf":0.91,"driver":"ml"}` |
| `<prefix>/<node>/event` | ESP32 → dashboard | 0 | `{"ts":...,"node":"gate1","type":"denied","level":2,"missing":["helmet"],"person_count":2,"duration_s":0.0,"cls":"tanpa_helm","conf":0.91}` |
| `<prefix>/<node>/override` | dashboard/supervisor → ESP32 | 1 | `{"cmd":"reset"}` |
| `<prefix>/server/heartbeat` | server → ESP32 | 0 | `{"ts":...,"fps":24.5,"source":"vision"}` |
| `<prefix>/<node>/sensors` | ESP32 → server, dashboard (stage 3) | 0 | `{"ts":...,"node":"gate1","ldr":1830,"light_pct":45,"pir":1,"ir":0,"temp_c":29.5,"hum":71}` |

**Stage 3: prediksi classifier di `detection`.** Payload `detection` di atas tetap, ditambah field dari classifier
scikit-learn (`vision/ppe_classifier.py`, rincian di bagian 7):

```json
{"ts":1796316248.2,"person_count":1,
 "persons":[{"id":2,"helmet":false,"vest":true,"violation_s":3.5,"cls":"TANPA_HELM","conf":0.91}],
 "violators":[2],
 "prediction":{"cls":"TANPA_HELM","conf":0.91,"model":"random_forest","violation_s":3.5,
               "probs":{"PATUH":0.05,"TANPA_APD":0.03,"TANPA_HELM":0.91,"TANPA_ROMPI":0.01}}}
```

- `cls` ∈ `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD`; `prediction.cls` = orang dengan pelanggaran terberat
  (TANPA_APD > TANPA_HELM > TANPA_ROMPI > PATUH, lalu terlama), atau `KOSONG` jika tidak ada orang di ROI.
- `helmet`/`vest` per orang selalu konsisten dengan `cls`. `model` = `rule` jika server berjalan tanpa file model.
- ESP32 menggerakkan aktuator dari `prediction.cls` lewat tabel pemetaan `CLASS_TABLE` (bagian 4), bukan ambang
  buatan sendiri. `cls`/`conf` di status dan event = kelas terakhir yang dijalankan ESP32.
- ESP32 juga menerima topic opsional `<prefix>/<node>/prediction` berisi `{"ts","label"|"cls","confidence"|"conf",
  "model","person_count","violation_s"}`. Selama topic itu aktif, `detection` tanpa `prediction` diabaikan.
- `sensors`: dikirim tiap `SENSOR_PERIOD_MS` dan langsung saat PIR berubah. Field sensor yang tidak terpasang atau
  gagal dibaca (DHT11 → NaN) tidak dikirim. `ts` = 0 sebelum NTP sinkron, jadi penerima memakai waktu terima.

- `<node>`: `gate1`, `zoneA`. `type` event: `granted`, `denied`, `warning`, `alarm`, `cleared`, `fault`, `recovered`;
  `level`: 0 info, 1 peringatan, 2 pelanggaran, 3 gangguan.
- Server mengirim `detection` ±2 Hz dan `heartbeat` 1 Hz. ESP32 masuk `FAULT` bila salah satunya berhenti
  > `FAILSAFE_TIMEOUT_MS`.
- ESP32 publish `status` saat state/APD berubah dan tiap `STATUS_PERIOD_MS`. *Last Will* broker:
  `{"node":"gate1","state":"OFFLINE"}` (retain) jika ESP32 putus tidak wajar.
- ESP32 memakai PubSubClient, yang hanya bisa publish QoS 0; karena itu `event` QoS 0.
- `vision/iris_mqtt.py` = modul koneksi Python bersama; `vision/sim_publisher.py` = simulator server vision.

**Keterbatasan diketahui:** saat (re)connect TLS, `loop()` tertahan beberapa detik (handshake dibatasi 30 s karena
simulator browser wokwi.com lambat). Pada mode LIVE, ESP32 masuk `FAULT` sebelum menyambung ulang, jadi palang selalu
tertutup selama itu; pada mode TEST aktuator mempertahankan state terakhir dan timer lokal ikut berjalan. Pada mode
LIVE durasi pelanggaran dihitung server, jadi timer zona tidak terpengaruh.

**Perilaku simulasi Wokwi (uji 2026-10-30):** saat halaman tersembunyi, kecepatan simulasi turun ke ±3%, sehingga ESP32
terlambat mengirim status dan broker menganggapnya putus (Last Will `OFFLINE`). Saat halaman terlihat, kecepatan 93–102%
dan status terkirim tiap 5 s. Client ID diturunkan dari MAC yang sama, jadi dua simulasi node yang sama akan saling
memutus koneksi; jalankan satu simulasi saja.

## 6. Dashboard (`dashboard/`)

**Stage 3: Streamlit** (`streamlit run dashboard/app.py`, http://localhost:8501), menggantikan Plotly Dash stage 2.
Grafik tetap Plotly (`st.plotly_chart`). Bagian live digambar ulang tiap 1 detik (`st.fragment`).

| File | Isi |
|---|---|
| `store.py` | `Store` = penampung data di memori (30 menit) + log event ke `dashboard/data/events.csv`; `MqttSource` = subscribe broker (tidak memblokir, menyambung ulang sendiri) |
| `sim.py` | `Simulator` = data contoh di dalam proses (gate1 + zoneA, sensor, prediksi classifier), tanpa internet |
| `charts.py` | Grafik Plotly: compliance, pelanggaran, pita prediksi classifier, peluang tiap kelas, tren sensor |
| `app.py` | Tampilan Streamlit |

Sumber data dipilih di sidebar: **Live · MQTT** (default) atau **Simulasi** (`-- --sim`). Mode simulasi tidak
menulis `events.csv`. Kalau broker tidak tersambung > 10 s, dashboard menampilkan peringatan dan saran pindah ke
Simulasi; tampilan tetap jalan.

| Bagian | Isi | Sumber data |
|---|---|---|
| Indikator koneksi | Broker terhubung / mode simulasi; server vision online (heartbeat ≤ 5 s) | koneksi paho, heartbeat |
| Metrik | Compliance rate sesi, pelanggaran (denied+alarm), izin masuk (granted), FPS server vision | detection, event, heartbeat |
| Kartu node `gate1`, `zoneA` | State (warna + ikon + label), **prediksi model** (kelas + keyakinan), **sensor fisik** (suhu, kelembapan, cahaya, LDR, PIR, IR), palang/durasi, orang, APD kurang, umur data; tombol **Reset alarm** → `override` | status, detection.prediction, sensors |
| Tab Kepatuhan | % orang patuh per 30 s | detection |
| Tab Pelanggaran | Event denied/alarm per 30 s, ditumpuk menurut APD kurang | event |
| Tab Prediksi model | Pita waktu kelas classifier per node + bar peluang tiap kelas (jika `probs` dikirim) | detection.prediction |
| Tab Sensor fisik | Tren suhu, kelembapan, cahaya per node | sensors |
| Event terbaru | 15 event terakhir; tombol unduh CSV (mode live) | event |
| Evaluasi classifier | Muncul otomatis jika `docs/assets/classifier/metrics.md` ada (plus confusion matrix & feature importance) | file |

Kelas classifier yang dikenali: `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD`, `KOSONG` (huruf kecil/`label`/
`confidence` dan topic `<node>/prediction` juga diterima sebagai cadangan). Nama field sensor alternatif
(`humidity`, `light_raw`, `motion`, `obstacle`) dipetakan ke `hum`, `ldr`, `pir`, `ir`.
Hook asisten LLM (opsional): `build_context()` di `app.py` merangkum data asli sebagai konteks; API key di `.env`.

Warna: palet status (good/warning/serious/critical) hanya untuk state dan kelas, selalu bersama ikon/label teks; seri
grafik memakai warna kategorikal biru/oranye (lolos validator palet: CVD ΔE 24,7, kontras ≥ 3:1).

## 7. Format log Serial

Satu baris per kejadian, diawali tag:

```
[BOOT] IRIS node=gate1 role=GATE source=TEST
[INPUT] person=1 helmet=1 vest=0
[STATE] IDLE -> DENIED cls=tanpa_rompi missing=vest persons=1
[ACT] servo=0 gate=closed
[ACT] relay=ON                              (stage 3, jika USE_RELAY)
[NET] wifi connected ip=10.10.0.2          (irisan 2)
[ML] cls=tanpa_helm conf=0.91 model=random_forest driver=ml persons=1   (stage 3)
[SENSOR] {"ts":0,"node":"gate1","ldr":2710,"light_pct":34,"pir":1,"temp_c":29.0,"hum":71}   (stage 3, tiap 10 s)
```

## 7. Classifier APD scikit-learn (stage 3)

YOLO26 tetap pendeteksi utama (person, head, helmet, safety-vest). Keputusan "APD dipakai atau tidak" per orang, yang
di stage 2 dibuat oleh aturan geometri (`compliance.py`), di stage 3 dibuat oleh classifier scikit-learn yang dilatih
dari rekaman webcam tim.

| Bagian | Isi |
|---|---|
| Kelas | `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD` (4 kelas; `KOSONG` hanya dari pipeline) |
| Fitur (23, `vision/features.py`) | Orang: conf, lebar/tinggi relatif frame, rasio tinggi/lebar, posisi kaki, kecerahan area orang. Helm & rompi terbaik milik orang itu: conf, posisi vertikal relatif badan, geser horizontal, lebar/tinggi relatif, porsi di dalam kotak orang, jumlah. Kepala: conf, posisi, IoU kepala-helm |
| Data | CSV per sesi di `data/ppe-clf/raw/` dari `run_vision.py --log-csv` (label lewat argumen/tombol 1-4, hanya frame berisi satu orang); kolom tambahan: `rule_cls` (hasil aturan stage 2) dan sensor ESP32 (`light_pct`, `light_raw`, `motion`, `obstacle`, `temp_c`, `hum`) |
| Training | `training/train_classifier.py`: bersihkan → split per segmen rekaman (StratifiedGroupKFold) → Decision Tree, Random Forest, Logistic Regression → pilih CV-F1 terbaik di train → evaluasi test (accuracy, precision, recall, F1, confusion matrix) + pembanding aturan stage 2 |
| Inferensi | `run_vision.py` memuat `models/ppe-clf.joblib`; probabilitas dihaluskan 1 s per track, lalu voting helm/rompi 1 s seperti stage 2 |

Sensor lingkungan (LDR, PIR, DHT11, IR) dicatat di setiap baris dan ditampilkan di dashboard, tetapi **tidak** dipakai
sebagai fitur: suhu/kelembapan tidak menentukan apakah seseorang memakai helm, dan memasukkannya hanya membuat model
menghafal kondisi ruangan saat rekaman. Kecerahan dari kamera sudah menjadi fitur.


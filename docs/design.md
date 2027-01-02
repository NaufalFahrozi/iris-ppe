# Design — IRIS

Rancangan sistem, diperbarui sampai Stage 4 (branch `stage4`). Penanggung jawab hardware/firmware: Christian;
integrasi: Naufal. Nilai di bagian 4.3 sudah final setelah pengujian.

## 1. Alur sistem

```mermaid
flowchart LR
    subgraph Input
        CAM[Kamera gerbang / zona]
        BTN[Tombol RESET]
        SW[Mode tersimpan<br/>gerbang atau zona]
    end
    subgraph Server["Server vision (laptop RTX 4050)"]
        YOLO[YOLO26m + ByteTrack<br/>+ classifier scikit-learn]
    end
    BROKER[(HiveMQ public broker<br/>broker.hivemq.com:8883 TLS)]
    subgraph Node["ESP32 node (rakitan fisik / Wokwi)"]
        LOGIC[State machine<br/>gerbang / zona]
    end
    subgraph Output
        SERVO[Servo palang]
        LED[LED hijau/kuning/merah]
        BUZ[Buzzer]
        OLED[OLED SSD1306<br/>simulasi Wokwi saja]
        MAT[LED matrix MAX7219 32x8<br/>untuk pekerja]
        SER[Serial Monitor]
    end
    DASH[Dashboard Streamlit<br/>paho-mqtt]

    CAM --> YOLO -->|detection, explain, heartbeat| BROKER --> LOGIC
    BTN --> LOGIC
    SW --> LOGIC
    LOGIC --> SERVO & LED & BUZ & OLED & MAT & SER
    LOGIC -->|status, event| BROKER
    BROKER -->|semua topic| DASH
    DASH -->|override| BROKER
    YOLO -.->|preview, 127.0.0.1 saja| DASH
```

Hasil deteksi YOLO, yang di Stage 3 diputuskan oleh classifier per orang, diperlakukan sebagai **sensor virtual** yang
masuk lewat MQTT. Wokwi tidak bisa menjalankan kamera/YOLO, jadi di simulasi hasil deteksinya bisa ditirukan dengan
push button (mode TEST). Firmware untuk rakitan fisik tidak punya mode itu.

### Flowchart

Urutan kerja dari kamera sampai dashboard. Aturan gerbang dan zona dirinci di bagian 4.1 dan 4.2. Kelas terberat berarti
urutan `TANPA_APD`, `TANPA_HELM`, `TANPA_ROMPI`, lalu `PATUH`.

![Flowchart 1: alur utama IRIS di laptop, ESP32, dan dashboard](assets/flowchart/1-alur-utama.png)

## 2. Komponen dan alasan pemilihan

| Komponen (part Wokwi) | Jumlah | Fungsi | Alasan teknis |
|---|---|---|---|
| ESP32 DevKit C v4 (`board-esp32-devkit-c-v4`) | 1 | Controller, logic, WiFi/MQTT | Wajib dari tugas; WiFi bawaan untuk MQTT; GPIO cukup untuk semua I/O |
| Servo SG90 (`wokwi-servo`) | 1 | Palang gerbang (0° tutup, 90° buka) | Aktuasi mekanis yang terlihat jelas di demo; dikendalikan PWM 50 Hz |
| LED hijau, kuning, merah (`wokwi-led`) + resistor 220 Ω | 3 + 3 | Status patuh / peringatan & gangguan / pelanggaran | Indikator murah, terbaca dari jauh; resistor membatasi arus ±(3,3−2)/220 ≈ 6 mA |
| Buzzer piezo (`wokwi-buzzer`) | 1 | Alarm audio | Peringatan yang tetap terdengar walau pekerja tidak melihat LED; nada diatur PWM (LEDC) |
| OLED SSD1306 128×64 I2C (`board-ssd1306`) | 1 | Rincian di simulasi. **Tidak dipasang di rakitan Stage 4** | Muat empat baris rincian. Di alat asli petugas melihatnya di dashboard dan pekerja melihat LED matrix, jadi OLED tidak punya tugas lagi |
| LED matrix MAX7219 4-in-1, 32×8 titik merah (rakitan fisik saja) | 1 | Satu kata besar untuk pekerja: SIAP, MASUK, HELM, ROMPI | Huruf OLED terlalu kecil dibaca dari 2,5 m; huruf di layar ini setinggi ±28 mm (hitungan, belum diukur) |
| Push button (`wokwi-pushbutton`) | 1 (Wokwi: 4) | `RESET` untuk petugas; di Wokwi ditambah `PERSON`, `HELMET`, `VEST` | Mute alarm tetap bisa dilakukan tanpa laptop |
| Slide switch (`wokwi-slide-switch`) | 2 (hanya di Wokwi) | `ROLE` (GATE/ZONE) dan `SOURCE` (LIVE/TEST) | Satu rangkaian bisa mendemokan kedua mode. Di rakitan fisik modenya dipindah dari dashboard |
| Label teks (`wokwi-text`) | 4 | Keterangan INPUT/OUTPUT dan fungsi slide switch | Hanya visual di Wokwi, agar rangkaian mudah dibaca |
| Kamera (di luar Wokwi) | 1/titik | Sumber citra server vision | Komponen utama deteksi APD, sekaligus satu-satunya sensor IRIS. Tingkat cahaya juga diukur dari gambar kamera (`frame_brightness`), jadi tidak perlu sensor cahaya terpisah |

Tombol `PERSON/HELMET/VEST` dan kabel `SOURCE` ada di rakitan Stage 3, lalu dicabut di Stage 4: gunanya cuma menguji
tanpa kamera, dan tiga pinnya sekarang dipakai layar pekerja. Menguji tanpa kamera tetap bisa lewat
`vision/sim_publisher.py`, dan kabelnya dicek dengan build `esp32cek`.

Satu ESP32 menjaga satu titik dalam satu waktu. Di rakitan fisik modenya dipindah dari dashboard lewat topic `mode` dan
disimpan di NVS, jadi tetap sama setelah listriknya mati; alat yang belum pernah diberi mode menjadi gerbang. Kabel `ROLE`
(D32) di rakitan Stage 3 tidak dipakai lagi. Di rakitan fisik Stage 3, servo mendapat 5 V dari pin `VIN`
(USB) dengan elko 16 V di rail 5 V dekat servo, dan buzzer aktif dari kit cukup diberi logika HIGH.

**Kenapa tidak ada sensor tambahan (keputusan 2026-12-04):** IRIS adalah gerbang APD berbasis kamera. PIR, LDR,
DHT11, IR obstacle, dan relay sempat ditambahkan di awal stage 3 hanya karena ada di kit, lalu dicabut lagi karena
tidak membantu menjawab pertanyaan inti ("APD-nya dipakai atau tidak?"). Rakitan fisik stage 3 memakai set yang sama
dengan stage 2.

## 3. Pemetaan GPIO

Set dasarnya final sejak 2026-10-30. Layar pekerja (25–27) ditambahkan 25 Desember 2026 dan **belum diuji di board**.

Prinsip layout: **input di sisi kiri board, output di sisi kanan**, dan urutan komponen di diagram mengikuti
urutan pin dari atas ke bawah, sehingga kabel tidak saling silang (lihat `firmware/diagram.json`).

| GPIO | Sisi | Arah | Terhubung ke | Catatan |
|---|---|---|---|---|
| 32 | kiri | – | Tidak dipakai | Wokwi: switch `ROLE`, kiri = GATE, kanan = ZONE |
| 25 | kiri | Output | Layar pekerja, DIN | Wokwi: tombol `PERSON` |
| 26 | kiri | Output | Layar pekerja, CS | Wokwi: tombol `HELMET` |
| 27 | kiri | Output | Layar pekerja, CLK | Wokwi: tombol `VEST` |
| 33 | kiri | – | Tidak dipakai | Wokwi: switch `SOURCE`, kiri = LIVE (MQTT), kanan = TEST (tombol) |
| 14 | kiri | Input, pull-up internal | Tombol `RESET` → GND | Aktif LOW; reset/ack alarm |
| 23 | kanan | Output (PWM) | Buzzer (+) | `ledcWriteTone` |
| 22 | kanan | I2C SDA | OLED SDA | Wokwi saja; kosong di rakitan Stage 4 |
| 21 | kanan | I2C SCL | OLED SCL | Wokwi saja; kosong di rakitan Stage 4 |
| 19 | kanan | Output (PWM) | Servo PWM | LEDC 50 Hz via ESP32Servo |
| 18 | kanan | Output | 220 Ω → LED hijau → GND | |
| 17 | kanan | Output | 220 Ω → LED kuning → GND | |
| 16 | kanan | Output | 220 Ω → LED merah → GND | |

**Rakitan fisik stage 3** (panduan wiring: `stage3-hardware/rakitan-iris.html`): pin stage 2 tidak berubah; slide
switch diganti kabel jumper ke GND (posisi "kiri" = jumper terpasang). Buzzer di kit adalah **buzzer aktif**, jadi
firmware menyalakannya dengan `digitalWrite` (build Wokwi tetap memakai nada PWM karena piezo Wokwi pasif). Servo
SG90 tidak ada di kit, jadi dibeli terpisah; kabel merahnya ke pin VIN (5 V dari USB), dengan elko 16 V di rail 5 V
dekat servo untuk menahan lonjakan arus. Rakitan ini dipakai di semua uji Stage 3 (`docs/testing-log.md`).

**Rakitan fisik Stage 4** disusun ulang dari breadboard kosong, pin tetap sama dengan tabel di atas. Semua 5 V dan GND lewat
rail atas kolom 1–29 (rail breadboard putus di tengah), dan kedua pin GND ESP32 dipakai. OLED tidak dipasang, jadi 3V3, D21, dan
D22 kosong. Kode OLED hanya ikut di build `wokwi` (`IRIS_OLED`); tiga build untuk alat asli tidak menyentuh I2C sama sekali.
Susunan ini baru diperiksa di atas kertas, belum dirakit.

**Jangan memasang firmware Stage 4 di rakitan Stage 3 selama tombol di D25, D26, dan D27 masih tersambung.** Ketiganya sekarang
output; tombol yang ditekan akan menyambungkannya langsung ke GND. Kabel `SOURCE` (D33) tidak dipasang di rakitan
Stage 4. Kalau kembali ke firmware lama, D33 harus disambung ke GND, karena di sana kabel yang lepas berarti mode tombol.

**Yang dulu ditulis OLED, sekarang dibaca di mana:**

| Keterangan | Di alat | Di dashboard |
|---|---|---|
| Boleh lewat, kurang apa, tunggu, gelap, aman | LED matrix dan LED | Ada, lebih lengkap |
| Terputus | Kuning berkedip, LED matrix TUTUP atau PUTUS | Ada |
| Gerbang atau zona | Kata LED matrix: SIAP/TUTUP di gerbang, AMAN/PUTUS di zona | Ada |
| Alasan TUNGGU, jumlah orang, lama pelanggaran, confidence, nama node | Tidak ada | Ada |

Jadi kalau laptop atau broker mati, yang tersisa di alat cuma tanda terputus. Gerbang tetap terkunci.

**Layar pekerja** (`firmware/src/matrix.cpp`): VCC ke 5 V, GND bersama. Input MAX7219 menurut datasheet baru pasti
terbaca HIGH mulai 3,5 V, sedangkan ESP32 mengeluarkan 3,3 V. Karena itu seluruh isi layar ditulis ulang tiap detik, dan
kalau tetap kacau disiapkan level shifter 74HCT125. Brightness-nya dibatasi `MATRIX_INTENSITY` karena arus USB dibagi dengan
servo.

**Power budget 5 V (hitungan, belum diukur).** Semuanya lewat satu port micro USB ESP32.

| Beban | Arus | Asal angka |
|---|---|---|
| ESP32 saat memancarkan WiFi | 240 mA puncak | [Datasheet ESP32](https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf), tabel 5-4 |
| Layar, brightness 3 dari 15 | ±130 mA untuk kata terboros | 330 mA per chip kalau semua menyala ([datasheet MAX7219](https://www.analog.com/media/en/technical-documentation/data-sheets/max7219-max7221.pdf)), dikali duty cycle 7/32 dan titik yang menyala di huruf kami |
| Servo bergerak tanpa beban | 100–250 mA | [Datasheet penjual](https://www.nznelectronics.co.nz/apps/nzn/doc/sg90-micro-servo-9g/46760462090336); versi clone bisa lebih besar |
| Servo macet (stall) | ±700 mA | Sama |
| Satu LED dan buzzer | ±60 mA | Perkiraan, dihitung waktu OLED masih ada, jadi sekarang sedikit di bawahnya |

Jumlahnya ±440 mA saat diam, ±680 mA saat palang bergerak, dan ±1,1 A kalau servo macet. Port USB 2.0 laptop hanya
menjamin 500 mA, jadi untuk demo dipakai charger atau power bank 5 V minimal 2 A; ESP32 memakai WiFi, sehingga tidak perlu tersambung ke laptop.
Kalau ESP32 masih restart saat palang bergerak, servo dan layar diberi 5 V terpisah dengan GND disambung.

Pin yang **dihindari**: 0, 2, 5, 12, 15 (strapping), 6–11 (flash), 1/3 (UART Serial Monitor), 34–39 (input-only tanpa
pull-up internal). GPIO 16/17 aman pada modul ESP32-WROOM (DevKitC v4); pada modul WROVER keduanya dipakai PSRAM.

Perubahan dari draft v1: slide switch pindah dari GPIO 34/35 (perlu kabel 3V3) ke 32/33 dengan pull-up internal
(hanya perlu kabel GND), dan semua output dipindah ke sisi kanan agar wiring rapi.

**Power & ground:** semua komponen berbagi GND ESP32 (bus GND di kiri dan trunk bawah ke GND.1; buzzer ke GND.2,
OLED ke GND.3, dari 3V3; keduanya di Wokwi). Servo V+ dari pin 5V di Wokwi; di rakitan fisik dari pin VIN (5 V USB) dengan elko
16 V, dan rail GND atas-bawah breadboard disambung supaya semua komponen berbagi satu ground.

## 4. State machine

Evaluasi dilakukan setiap loop dari **snapshot deteksi** terakhir: `person_count`, daftar pelanggar, APD yang kurang,
dan umur snapshot. Snapshot berasal dari MQTT, atau dari tombol pada mode TEST di Wokwi.

**Stage 3: aktuator digerakkan oleh kelas prediksi classifier.** Snapshot sekarang berisi `cls` (kelas ML),
`conf`, dan `person_count`. Firmware tidak lagi menghitung "patuh/tidak" sendiri: ia mencari baris kelas di tabel
`CLASS_TABLE` (`firmware/src/ppe_class.cpp`) lalu menjalankan aksinya.

| Kelas (`cls`) | Gerbang | Zona | OLED (Wokwi) |
|---|---|---|---|
| `kosong` | `IDLE` | `NORMAL` | SIAP / AMAN |
| `patuh` | `GRANTED` (jeda rearm tetap berlaku) | `NORMAL` | MASUK / AMAN |
| `tanpa_helm` | `DENIED` | eskalasi: `NORMAL` < `ZONE_WARN_S` ≤ `WARNING` < `ZONE_ALARM_S` ≤ `ALARM` (durasi `violation_s`) | "Kurang: HELM" |
| `tanpa_rompi` | `DENIED` | sama seperti `tanpa_helm` | "Kurang: ROMPI" |
| `tanpa_apd` | `DENIED` | `ALARM` setelah bertahan `ZONE_NO_PPE_HOLD_MS` | "HELM + ROMPI" |
| kelas tak dikenal | seperti `tanpa_apd` (fail-safe) | | |

Nama kelas dinormalisasi (huruf kecil; `kurang_helm`/`kurang_rompi` disamakan dengan `tanpa_*`). Output model
ditampilkan dashboard dan OLED simulasi, mis. `ML tanpa_helm 91%`, dan Serial mencetak `[ML] cls=... conf=...`.

Asal kelas dicatat sebagai `driver` di status:

| `driver` | Kapan | Sumber kelas |
|---|---|---|
| `ml` | `SOURCE=LIVE` dan server mengirim `prediction` | classifier scikit-learn di server |
| `rule` | `SOURCE=LIVE`, server lama tanpa `prediction` (mis. simulator stage 2) | orang terburuk dari `helmet`/`vest` per orang |
| `test` | `SOURCE=TEST` | tombol `PERSON/HELMET/VEST` meniru output classifier |

Eskalasi zona untuk `tanpa_helm`/`tanpa_rompi` memakai durasi pelanggaran dari server (`violation_s`, hasil tracking
per orang; fallback timer lokal). Itu kebijakan waktu (berapa lama pelanggaran dibiarkan sebelum alarm, sama seperti
stage 2), bukan klasifikasi: jenis pelanggaran dan keputusan patuh/tidak tetap dari model.

### 4.1 Mode gerbang

![Flowchart 2: aturan gerbang di ESP32](assets/flowchart/2-aturan-gerbang.png)

Dua kejadian langka sengaja tidak digambar: palang langsung menutup kalau orang yang diizinkan hilang sementara masih ada
orang lain yang belum dinilai, dan data kamera yang tersendat lebih dari 16 detik berujung `OFFLINE` walaupun heartbeat
masih datang.

Diagram state-nya:

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> IDLE: data/heartbeat kembali
    IDLE --> GRANTED: ada orang & semua patuh
    IDLE --> DENIED: ada pelanggar
    GRANTED --> DENIED: pelanggar masuk ROI (T5)
    GRANTED --> IDLE: ROI kosong ≥ 1 s / kamera tidak pasti ≥ 3 s
    DENIED --> GRANTED: semua patuh
    DENIED --> IDLE: ROI kosong
    IDLE --> FAULT: timeout
    GRANTED --> FAULT: timeout
    DENIED --> FAULT: timeout
```

| State | Palang | LED | Buzzer | OLED (Wokwi) |
|---|---|---|---|---|
| `FAULT` | tertutup (terkunci) | kuning berkedip | — | "OFFLINE" |
| `IDLE` | tertutup | — | — | "SIAP", "TUNGGU" selama izin ditahan, atau "TUNGGU / Gambar gelap / Nyalakan lampu" (layar pekerja: LAMPU) |
| `GRANTED` | **terbuka** selama semua orang patuh dan masih ada | hijau | 1 bip pendek | "MASUK" |
| `DENIED` | tertutup | merah | kode bunyi per pelanggaran (bisa di-ack `RESET`) | "DITOLAK" + APD yang kurang |

- **Kode bunyi di gerbang** (usulan Christian, 2 Januari 2027): tanpa helm 2 bip pendek lalu jeda, tanpa rompi 3 bip pendek
  lalu jeda, tanpa keduanya bip panjang. Kalau beberapa orang melanggar, kodenya mengikuti orang yang paling parah.
- Palang terbuka hanya jika **semua** orang di ROI patuh. Satu pelanggar → `DENIED`.
- Palang tetap terbuka selama orangnya patuh dan masih ada, lalu menutup 1 detik setelah area kosong (sejak 2 Januari
  2027). Sebelumnya palang menutup setelah 5 detik dan membuka lagi 2 detik kemudian kalau orangnya masih berdiri di situ.
- Selagi terbuka, palang ditutup kalau data tersendat, gambar gelap, atau ada orang yang belum dinilai selama
  `GATE_UNSURE_MS`. Pelanggar yang masuk tetap menutupnya seketika.
- **Palang bergerak bertahap ±0,5 detik (Stage 4).** Perintah tutup di tengah gerakan langsung membalik arah. Status
  MQTT dan LED mengikuti perintahnya, jadi palang fisik selesai bergerak sampai 0,5 detik setelah status
  berubah. Belum diuji di rakitan asli.
- **Izin baru butuh data yang masih mengalir (Stage 4):** broker tersambung dan deteksi terakhir tidak lebih tua dari
  `GRANT_FRESH_MS`. Batas `FAULT` 8 detik terlalu longgar untuk ini: di firmware Stage 3, buka 5 detik ditambah jeda 2 detik cuma
  7 detik, jadi palang masih bisa terbuka sekali lagi setelah datanya berhenti. Begitu ESP32 menyambung
  ulang, data lama dibuang dan node tetap `FAULT` sampai deteksi dan heartbeat baru masuk.
- **Setelah data tersendat, izin ditahan dulu.** Yang datang pertama sesudah jeda biasanya antrean pesan lama. Jadi
  setelah jeda di atas `GRANT_FRESH_MS`, data harus mengalir lagi selama seperempat lama jedanya (2–8 detik) sebelum
  palang boleh terbuka. `DENIED` tidak pernah ditahan. Kalau datanya terus tersendat 16 detik, node masuk `FAULT`.
- **Orang yang belum pasti menahan izin baru.** Orang yang terlihat kurang dari 1 detik belum dinilai, jadi server
  mengirim jumlahnya di `pending`. Selama itu palang tidak mulai membuka, supaya orang kedua yang baru masuk tidak ikut
  lolos. Orang yang datang sendirian tidak jadi lebih lama. Orang kedua yang masuk setelah palang terbuka tetap baru
  ketahuan sekitar 1 detik kemudian.
- **Patuh harus bertahan 1 detik** (`GRANT_HOLD_S` di `vision/compliance.py`). Orang yang tadinya kurang APD lalu terbaca
  patuh ikut dihitung di `pending` sampai hasilnya bertahan. Salah baca sekejap jadi tidak cukup untuk membuka palang.
- **Helm harus terang.** Rambut gelap dari belakang kadang terbaca sebagai helm. Bounding box helm yang separuh atasnya lebih
  gelap dari 0,7 kali rata-rata gambar dibuang (`--helmet-bright`, `helmet_is_bright` di `vision/features.py`). Ini cocok
  untuk helm putih atau terang. Kalau helmnya gelap, isi `0`.
- **Helm harus helm proyek** (`vision/helmet_type.py`). YOLO tidak diajari jenis helm, jadi helm motor pun terbaca sebagai
  helm. Tiap helm yang ditemukan dipotong, lalu CLIP ViT-B/32 membandingkannya dengan dua kelompok kalimat: helm proyek dan
  helm motor. Nilainya dirata-rata 1 detik per orang; di bawah 0,6 helmnya dibuang dan orangnya terbaca tanpa helm.
  Tidak ada training. Batas 0,6 diambil dari helm di dataset publik, bukan dari rekaman yang dipakai menguji. Filenya
  `models/helmet-type.pt`, dibuat `training/build_helmet_type.py`; tanpa file itu semua helm dihitung sebagai APD dan
  vision menulis peringatan. `--any-helmet` mematikannya.
- **Pelanggar yang hilang sekejap tetap dihitung.** Pelanggar yang bounding box-nya lenyap dari deteksi masih dianggap di tempat
  selama 1 detik (`LOST_HOLD_S` di `vision/compliance.py`). Tanpa itu, satu frame yang meleset cukup membuat sisa
  rombongan terbaca patuh dan palang mulai membuka.
- **Orang yang hilang sekejap tidak menutup palang.** `kosong` harus bertahan `GATE_EMPTY_HOLD_MS`, kecuali ada orang
  lain yang belum dinilai. Orang yang muncul di tempat orang yang baru hilang juga dihitung belum dinilai, karena server
  mewariskan riwayat patuh ke tracking ID baru.

### 4.2 Mode zona (monitoring)

![Flowchart 3: aturan zona di ESP32](assets/flowchart/3-aturan-zona.png)

Diagram state-nya:

```mermaid
stateDiagram-v2
    [*] --> FAULT
    FAULT --> NORMAL: data/heartbeat kembali
    NORMAL --> WARNING: durasi pelanggaran ≥ WARN_S
    NORMAL --> ALARM: tanpa_apd ≥ 1 s
    WARNING --> ALARM: durasi ≥ ALARM_S
    WARNING --> NORMAL: patuh, atau kosong ≥ 2 s
    ALARM --> NORMAL: patuh, atau kosong ≥ 2 s
```

| State | LED | Buzzer | OLED (Wokwi) | Event MQTT |
|---|---|---|---|---|
| `NORMAL` | hijau; padam selama gambar terlalu gelap | — | "AMAN" + jumlah orang (juga selama pelanggaran < `WARN_S`), atau "GELAP / Nyalakan lampu" | — |
| `WARNING` | kuning | — | "AWAS" + APD yang kurang + durasi | `warning` |
| `ALARM` | merah | bip cepat tanpa jeda (bisa di-ack `RESET`) | "ALARM!" + APD yang kurang + durasi | `alarm` |
| `FAULT` | kuning berkedip | — | "OFFLINE" | `fault` |

Durasi pelanggaran: utamakan `violation_s` per orang dari server (berbasis tracking ID); jika tidak ada, ESP32
menghitung sendiri sejak pelanggar pertama terlihat (fallback durasi level frame).

**Penahan alarm (Stage 4).** Di uji zona 10 Desember alarm sering berkedip: 29 dari 43 event `cleared` terjadi karena
orang hilang sesaat dari deteksi. Sekarang selama `WARNING`/`ALARM` state tidak turun sebelum semua orang patuh atau
pelanggarnya tidak terlihat 2 detik penuh. Pelanggar dianggap hilang, bukan sudah lengkap, kalau kamera kosong, ada orang yang
belum dinilai, atau jumlah orangnya lebih sedikit daripada saat pelanggaran terakhir terlihat. Selain itu, `tanpa_apd` harus bertahan 1 detik sebelum alarm. Memakai helm saja saat alarm
`tanpa_apd` juga belum memadamkannya. Hasil replay rekaman aslinya ada di `docs/testing-log.md`.

**Mute lewat `RESET` hanya untuk pelanggaran yang sedang berlangsung.** Selama alarm ditahan, orangnya bisa berganti tanpa
state berubah. Karena itu ESP32 menghitung kapan pelanggaran sekarang dimulai (waktu terima dikurangi `violation_s`).
Kalau mulainya setelah RESET dan sudah melewati batas alarm biasa, buzzer berbunyi lagi dan event `alarm` baru dikirim.
Ini butuh `violation_s` dari server. Kalau tracking ID orang yang sama berganti, hitungannya mulai dari nol, jadi
buzzer bisa berbunyi lagi untuk orang itu. Pelanggar baru yang datang selagi pelanggar lama masih ada juga dihitung sendiri,
dan membunyikan buzzer lagi dengan batas yang sama seperti biasa: 8 detik, atau 1 detik kalau tanpa helm dan rompi.

### 4.3 Konstanta konfigurasi (`firmware/src/config.h`)

| Nama | Nilai | Arti |
|---|---|---|
| `FAILSAFE_TIMEOUT_MS` | 8000 (awalnya 5000; dinaikkan karena jeda broker publik memicu FAULT palsu, uji V6) | Tanpa heartbeat/deteksi selama ini → `FAULT` |
| `GRANT_FRESH_MS` | 2000 | Umur data paling tua untuk izin baru |
| `BACKLOG_HOLD_MAX_MS` | 8000 | Batas atas masa tahan izin setelah data tersendat |
| `FLOW_STEP_MS` | 500 | Jeda antarpesan yang masih dihitung mengalir |
| `GATE_UNSURE_MS` | 3000 | Palang terbuka ditutup kalau kamera tidak bisa dipastikan selama ini |
| `GATE_EMPTY_HOLD_MS` | 1000 | Orang hilang kurang dari ini tidak menutup palang |
| `GATE_MOVE_MS` | 500 | Lama palang bergerak dari tutup ke buka penuh atau sebaliknya; 0 = langsung loncat seperti Stage 3 |
| `GATE_REARM_MS` | 2000 | Jeda palang tertutup sebelum boleh dibuka lagi |
| `ZONE_WARN_S` | 3 | Pelanggaran lebih singkat dari ini diabaikan |
| `ZONE_ALARM_S` | 8 | Batas eskalasi ke alarm |
| `ZONE_NO_PPE_HOLD_MS` | 1000 | `tanpa_apd` harus bertahan selama ini sebelum alarm |
| `ZONE_EMPTY_HOLD_MS` | 2000 | Pelanggar yang hilang dari kamera kurang dari ini tidak mengakhiri peringatan/alarm, juga kalau di sebelahnya ada orang yang patuh |
| `STATUS_PERIOD_MS` | 5000 | Publish status periodik |
| `MATRIX_INTENSITY` | 3 (0–15) | Brightness layar pekerja |
| `MATRIX_WORD_MS` | 800 | Lama tiap kata saat bergantian |
| `MATRIX_DIN_LEFT` | false | Konektor DIN di kanan kalau dilihat dari depan; ganti kalau tulisannya terbalik |
| `BUZZER_ACTIVE` | true (Wokwi: false) | Buzzer aktif `digitalWrite`; pasif `ledcWriteTone` |

**WiFi:** SSID & password hotspot di `firmware/src/secrets.h` (salin dari `secrets.example.h`; masuk `.gitignore`).
Tanpa file itu firmware memakai `Wokwi-GUEST` dengan channel 6 (khusus simulasi). Build: `pio run -e esp32dev -t
upload` untuk hardware, `-e esp32cek` untuk mengecek kabel, `-e wokwi` untuk simulasi (menambah `-DIRIS_WOKWI`).

### 4.4 Modul firmware (`firmware/src/`)

Sampai Stage 3 firmware ada di satu `main.cpp` 648 baris. Di Stage 4 dipecah menurut tugasnya:

| Modul | Tugas |
|---|---|
| `main.cpp` | `setup()` dan urutan kerja `loop()` |
| `app` | State node yang dipakai bersama (`App app`), nama topic, umur data, durasi pelanggaran |
| `ppe_class` | `CLASS_TABLE`: kelas prediksi → aksi gerbang dan zona |
| `detection` | Payload `detection` → `Snapshot`; tidak menyentuh pin atau jaringan |
| `state_machine` | Aturan pindah state gerbang dan zona |
| `gate_servo` | Gerakan palang bertahap, dijalankan timer supaya tidak ikut berhenti saat `loop()` tertahan jaringan |
| `actuators`, `inputs` | LED/buzzer/servo; tombol RESET dan mode gerbang/zona (tombol dan switch simulasi hanya di Wokwi) |
| `display`, `matrix` | Pilihan kata layar pekerja, dan isi OLED di simulasi; driver MAX7219 |
| `net_mqtt`, `report` | WiFi, TLS, MQTT; isi payload `status` dan `event` |

Firmware bisa dijalankan di laptop tanpa board lewat `firmware/test/host/run_host.py`: source yang sama dikompilasi
dengan mock Arduino dan jam simulasi. Opsi `--base <commit>` membandingkan trace lengkapnya dengan versi lama.

### 4.5 Format log Serial

Satu baris per kejadian, diawali tag:

```
[BOOT] IRIS node=gate1 role=GATE source=LIVE
[STATE] IDLE -> DENIED cls=tanpa_rompi missing=vest persons=1
[ACT] servo=0 gate=closed
[NET] wifi connected ip=10.10.0.2
[ML] cls=tanpa_helm conf=0.67 model=logistic_regression driver=ml persons=1
```

## 5. MQTT (final slice 2)

Broker `broker.hivemq.com:8883` (TLS). ESP32 memverifikasi sertifikat server dengan **Amazon Root CA 1**
(`firmware/src/ca_cert.h`; rantai: `Amazon RSA 2048 M04` → `Amazon Root CA 1`), bukan `setInsecure()`.
Prefix `<prefix>` = `sic8-montblanc/iris`. Semua payload JSON dan punya `ts` (detik Unix; ESP32 memakai NTP dan
mengirim `0` sebelum jam tersinkron).

**Kenapa broker publik:** paket gratis HiveMQ Cloud Serverless sudah tidak bisa dibuat pengguna baru, dan paket
Starter hanya trial 15 hari dengan kartu, jadi demo dan proyek Wokwi bisa mati setelah trial (dicek 2026-10-29).
Konsekuensinya: tidak ada login, siapa pun yang tahu topic bisa membaca atau mengirim pesan, dan tidak ada jaminan
layanan. Prefix topic hanya mencegah tabrakan, bukan pengaman. Host, port, kredensial, dan prefix dibaca dari `.env`,
jadi server vision dan dashboard bisa pindah ke broker berautentikasi tanpa mengubah logika.

**Broker lokal (Stage 4, belum diuji di board).** `broker/local_broker.py` menjalankan Mosquitto di laptop server, jadi
gerbang tidak bergantung pada internet dan pesannya tidak memutar lewat server di luar negeri.

- `setup` (sekali) membuat sertifikat, password, dan `firmware/src/local_broker.h`; ketiganya tidak di-commit. `run`
  menyalakan broker. `start-iris.bat` memakainya otomatis kalau `setup` pernah dijalankan. Untuk perintah manual:
  `IRIS_BROKER=local`.
- Broker ini meminta login. ESP32 (user `node`) hanya boleh membaca `detection`, `override`, `mode`, dan `heartbeat`, serta
  menulis `status`, `event`, dan `trace`.
- Bridge (`broker/bridge.py`) meneruskan semua topic ke broker publik supaya dashboard jarak jauh dan Wokwi tetap bisa
  ikut. Dari arah sebaliknya hanya `status` dan `event` yang masuk, jadi pesan `PATUH` palsu di broker publik tidak
  sampai ke gerbang. Node yang sedang aktif di broker lokal juga tidak bisa ditimpa dari publik.
- Bridge-nya tidak memakai yang bawaan Mosquitto. Yang itu melakukan DNS lookup broker publik di thread pengirim pesan, jadi
  saat internet mati pesan lokal ikut tertahan (uji H14).
- ESP32 mencoba broker lokal dulu (dicari lewat mDNS, fallback-nya IP saat `setup`, timeout 3 detik), lalu broker publik.
  Selama ESP32 memakai broker publik, gerbang tetap rentan terhadap pesan palsu seperti di Stage 3.
- Setelah tersambung ke satu broker, ESP32 baru berpindah kalau sambungannya putus. Jadi vision harus memakai broker
  yang sama; kalau broker lokal menyala tapi vision memakai yang publik, `iris_mqtt.py` menulis peringatan.

| Topic | Arah | QoS / retain | Payload |
|---|---|---|---|
| `<prefix>/<node>/detection` | server → ESP32, dashboard | 0 | `{"ts":1793210995.2,"person_count":2,"persons":[{"id":1,"helmet":true,"vest":true,"violation_s":0.0},{"id":2,"helmet":false,"vest":true,"violation_s":4.5}],"violators":[2]}` |
| `<prefix>/<node>/status` | ESP32 → dashboard | 0 / **retain** | `{"ts":...,"node":"gate1","mode":"gate","source":"live","state":"DENIED","gate":"closed","missing":["helmet"],"person_count":2,"violation_s":0.0,"cls":"tanpa_helm","conf":0.91,"driver":"ml"}` |
| `<prefix>/<node>/event` | ESP32 → dashboard | 0 | `{"ts":...,"node":"gate1","type":"denied","level":2,"missing":["helmet"],"person_count":2,"duration_s":0.0,"cls":"tanpa_helm","conf":0.91}` |
| `<prefix>/<node>/override` | dashboard/supervisor → ESP32 | 1 | `{"cmd":"reset"}` |
| `<prefix>/<board>/mode` | dashboard → ESP32 | 1 / **retain** | `{"mode":"gate"}` atau `{"mode":"zone"}`. `<board>` adalah `BOARD_ID` di `config.h` (`board1`), yang juga disebut di `status.board` |
| `<prefix>/<node>/explain` | server → dashboard | 0 | Alasan keputusan classifier, maks. 2 Hz, lihat di bawah. Opsional dan tidak dibaca ESP32 |
| `<prefix>/server/heartbeat` | server → ESP32 | 0 | `{"ts":...,"fps":24.5,"source":"vision","node":"gate1"}`; `node` hanya untuk dashboard, ESP32 mengabaikannya |

**Stage 4: pindah mode.** Topic-nya memakai nama alat, bukan nama titik, karena nama titiknya ikut berganti. Saat menerima
mode baru ESP32 menutup palang, membuang data mode lama, mengirim `{"state":"OFFLINE","moved_to":"zoneA"}` (retain) ke
`status` titik lama, lalu tersambung ulang sebagai titik baru dalam `FAULT` sampai datanya masuk. Palang tidak terbuka dari
pesan pertama. `moved_to` membedakan alat yang dipindah dari alat yang rusak: dashboard menulis "Tidak dipakai", bukan
"Terputus", dan tidak mencatatnya sebagai gangguan. Di broker publik siapa pun bisa mengirim `mode`, sama seperti
`detection` dan `override`; akibat terburuknya palang tertutup atau zona berhenti terpantau. Broker lokal menolaknya.

**Stage 3: prediksi classifier di `detection`.** Payload `detection` di atas tetap, ditambah field dari classifier
scikit-learn (`vision/ppe_classifier.py`, rincian di bagian 7):

```json
{"ts":1796316248.2,"person_count":1,"frame_brightness":0.47,
 "persons":[{"id":2,"x":0.71,"helmet":false,"vest":true,"violation_s":3.5,"cls":"TANPA_HELM","conf":0.91}],
 "violators":[2],
 "prediction":{"cls":"TANPA_HELM","conf":0.91,"model":"logistic_regression","violation_s":3.5,
               "probs":{"PATUH":0.05,"TANPA_APD":0.03,"TANPA_HELM":0.91,"TANPA_ROMPI":0.01}}}
```

- `cls` ∈ `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD`; `prediction.cls` = orang dengan pelanggaran terberat
  (TANPA_APD > TANPA_HELM > TANPA_ROMPI > PATUH, lalu terlama), atau `KOSONG` jika tidak ada orang di ROI.
- `x` (Stage 4): letak tengah orang di gambar, 0 kiri sampai 1 kanan. Hanya untuk dashboard ("orang di kanan").
- `helmet`/`vest` per orang selalu konsisten dengan `cls`. `model` = `rule` jika server berjalan tanpa file model.
- ESP32 menggerakkan aktuator dari `prediction.cls` lewat tabel pemetaan `CLASS_TABLE` (bagian 4), bukan threshold
  buatan sendiri. `cls`/`conf` di status dan event = kelas terakhir yang dijalankan ESP32.
- Prediksi hanya dikirim di dalam `detection`; tidak ada topic prediksi terpisah, jadi ESP32 dan dashboard selalu
  membaca satu sumber yang sama.
- `pending` (Stage 4): jumlah orang di area yang belum 1 detik terlihat, yang tracking ID-nya baru berganti, atau
  yang belum 1 detik bertahan patuh. ESP32
  tidak mulai membuka palang selama angkanya di atas nol. Kalau field ini tidak ada, dianggap nol.
- `status.held` (Stage 4): `"people"`, `"data"`, atau `"dark"`, ada hanya selama izin ditahan. `status` langsung dikirim begitu penahanan mulai atau
  selesai, tidak menunggu jadwal 5 detik.
- `frame_brightness`: rata-rata brightness seluruh frame kamera (0..1), pengganti sensor cahaya. Untuk dashboard,
  analisis akurasi vs cahaya, dan aturan gelap di bawah; **bukan** fitur model dan tidak dibaca ESP32.
- `dark` (Stage 4): `true` setelah `frame_brightness` di bawah 0,08 selama 1 detik, dan hilang lagi setelah di atas 0,10
  selama 1 detik (`DarkGuard` di `vision/features.py`). Selama itu ESP32 tidak mulai membuka palang, layar pekerja
  menulis LAMPU, dan OLED simulasi menulis "Gambar gelap". Palang yang sudah terbuka tidak ditutup paksa, dan penolakan serta alarm
  tetap jalan. Di zona, LED hijau padam karena AMAN tidak bisa dijamin. Kalau field ini tidak ada, dianggap `false`.
  Mematikannya: `run_vision.py --min-light 0`. Alasan angkanya ada di log pengujian, L1 sampai L3.

**Pesan `detection` yang ditolak ESP32 (Stage 4).** JSON malformed, `person_count` hilang/negatif/bukan angka, `prediction`
tanpa `cls`, `PATUH` dengan nol orang, serta fallback tanpa `prediction` yang jumlah `persons`-nya kurang dari
`person_count`. Pesan itu diabaikan dan dicatat di Serial, jadi kalau terus-menerus malformed node masuk `FAULT` setelah
8 detik dan gerbang terkunci. `conf` dan `violation_s` yang tidak masuk akal cukup dianggap tidak ada. Daftar contoh:
`firmware/test/invalid_cases.py`.

**Stage 4: alasan keputusan di `explain`** (`vision/explain.py`). Topic terpisah supaya payload `detection` yang dibaca
ESP32 tidak berubah. ESP32 tidak subscribe topic ini.

```json
{"ts":1797965088.422,"node":"gate1","track":3,"cls":"TANPA_HELM",
 "p":{"PATUH":0.114,"TANPA_HELM":0.877,"TANPA_ROMPI":0.006,"TANPA_APD":0.003},
 "top":[{"feature":"hel","label":"helm","value":0.0,"contrib":4.12},
        {"feature":"head","label":"kepala","value":0.8312,"contrib":-0.655},
        {"feature":"vest","label":"rompi","value":0.7419,"contrib":-0.208}]}
```

- Orangnya sama dengan yang menentukan `prediction` (pelanggaran terberat, lalu terlama). `p` sudah di-smoothing 1 s,
  sedangkan `top` dihitung dari frame saat itu.
- `top` berisi tiga benda (helm, rompi, kepala), urut `|contrib|` terbesar. `contrib` dalam logit: jumlah koefisien ×
  nilai setelah scaling dari semua fitur benda itu. Dijumlah per benda karena fitur dari benda yang sama saling berkaitan dan
  tandanya sering berlawanan. Untuk pelanggaran, pembandingnya kelas `PATUH` ("kenapa bukan patuh?"); untuk `PATUH`,
  rata-rata keempat kelas. Positif = mendorong ke kelas terpilih.
- `value` = confidence deteksi benda itu, 0 kalau tidak terlihat. Baca `top` sebagai "cara model menghitung", bukan sebab.
  Angka di contoh atas hanya ilustrasi.
- Tidak ada pesan kalau area kosong, mode aturan geometri, atau modelnya bukan StandardScaler + LogisticRegression.
  Penerima perlu memakai umur `ts`, bukan menganggap pesan terakhir masih berlaku.
  Di dashboard, bagian Model di Rincian menampilkan benda yang paling menentukan.

- `<node>`: `gate1`, `zoneA`. `type` event: `granted`, `denied`, `warning`, `alarm`, `cleared`, `fault`, `recovered`;
  `level`: 0 info, 1 peringatan, 2 pelanggaran, 3 gangguan.
- Server mengirim `detection` paling banyak 5 kali per detik (`run_vision.py --rate`, default 5; terukur ±4,3 pesan/s
  saat uji zona Stage 3) dan `heartbeat` 1 Hz. ESP32 masuk `FAULT` bila salah satunya berhenti > `FAILSAFE_TIMEOUT_MS`.
- ESP32 publish `status` saat state/APD berubah dan tiap `STATUS_PERIOD_MS`. *Last Will* broker:
  `{"node":"gate1","state":"OFFLINE"}` (retain) jika ESP32 putus tidak wajar.
- ESP32 memakai PubSubClient, yang hanya bisa publish QoS 0; karena itu `event` QoS 0.
- `vision/iris_mqtt.py` = modul koneksi Python bersama; `vision/sim_publisher.py` = simulator server vision.

**Keterbatasan yang diketahui:** saat (re)connect TLS, `loop()` tertahan beberapa detik (handshake dibatasi 30 s karena
simulator browser wokwi.com lambat). Pada mode LIVE, ESP32 masuk `FAULT` sebelum menyambung ulang, jadi palang selalu
tertutup selama itu; pada mode TEST aktuator mempertahankan state terakhir dan timer lokal ikut berjalan. Pada mode
LIVE durasi pelanggaran dihitung server, jadi timer zona tidak terpengaruh.

**Perilaku simulasi Wokwi (uji 2026-10-30):** saat halaman tersembunyi, kecepatan simulasi turun ke ±3%, sehingga ESP32
terlambat mengirim status dan broker menganggapnya putus (Last Will `OFFLINE`). Saat halaman terlihat, kecepatan 93–102%
dan status terkirim tiap 5 s. Client ID diturunkan dari MAC yang sama, jadi dua simulasi node yang sama akan saling
memutus koneksi; jalankan satu simulasi saja.

## 6. Dashboard (`dashboard/`)

**Streamlit** (`python -m streamlit run dashboard/app.py`, http://localhost:8501). Di Stage 4 layarnya dibuat ulang:
Streamlit tetap jadi server dan entry point-nya, sedangkan tampilannya digambar modul JavaScript kecil di `dashboard/ui/`
tanpa library tambahan. Data di-push ke browser (server-sent events) begitu ada pesan baru, jadi halaman tidak digambar
ulang dan tidak berkedip. Font dan gambarnya lokal, jadi semua tetap tampil tanpa internet.

| Halaman | Isi | Sumber data |
|---|---|---|
| Gerbang, Zona | Gambar kamera, lalu satu panel putusan: keadaan, helm dan rompi tiap orang, dan tindakan petugas. Di bawahnya palang (rebah atau berdiri sesuai laporan ESP32) atau timeline menuju alarm. Tombol **Rincian** membuka angka kamera, probabilitas tiap kelas, benda yang paling menentukan, dan output kotak ESP32 | `status`, `detection`, `explain`, `event`, `heartbeat` |
| Rekap K3 | Satu temuan yang perlu dicek dan jamnya, rak per lokasi (satu gambar = satu APD yang tidak dipakai, satu papan = satu jam), perbandingan dengan rentang sebelumnya, grafik per hari 14 hari, catatan kejadian, download CSV | `dashboard/data/events.csv`; pilihan "30 menit" dari memori |
| Model | Berapa dari 100 gambar pelanggaran yang terlewat, dan tiga batas model yang diketahui. **Rincian uji** berisi confusion matrix dan perbandingan dengan cara lain | `docs/assets/classifier/metrics.json` |

Aturan tampilannya:

- Titik yang alatnya sedang dipakai di tempat lain menulis `Tidak dipakai` dan menawarkan **Pindahkan alat ke sini**. Kamera yang
  dinyalakan dari dashboard ikut pindah, kecuali titik tujuannya sudah punya kamera sendiri.
- Di halaman mana pun, tab Gerbang dan Zona menyebut keadaannya. Alarm, peringatan, dan gangguan mengisi tabnya penuh.
- **Panel putusan mengikuti `status` dari ESP32, bukan prediksi model.** LED, buzzer, dan teks status di Rincian diturunkan
  dari `state` itu dengan aturan yang sama seperti firmware. Teksnya (`oled_lines` di `view.py`) sama dengan OLED simulasi, jadi
  harus ikut diubah kalau teks firmware berubah. Di rakitan Stage 4 teks itu hanya ada di dashboard, tidak di alatnya.
- Semua kalimat dibuat di `view.py`, bukan di JavaScript, supaya bisa diuji tanpa browser.
- Data kamera dianggap stale setelah 3 s, status ESP32 setelah 15 s. Kalau gambarnya berhenti atau alatnya putus, papannya
  bilang begitu dan tidak menampilkan hasil lama. Kalau browser terputus dari server, seluruh layar ditutup peringatan.
  Broker yang terputus diperlakukan sama: status terakhir langsung dianggap tidak diketahui.
- Broker publik bisa ditulisi siapa pun, jadi isi pesan yang jenisnya salah dibuang dan tidak menghentikan layar.
- Kalau brightness gambar di bawah 0,15, papan memberi peringatan dan minta petugas memeriksa langsung, tetapi palang
  masih mengikuti hasil kamera. Di bawah 0,08 palang ditahan oleh server vision dan ESP32 (`dark`, bagian 5), dan papan
  menulis "Palang ditahan". Dashboard sendiri tidak pernah ikut memutuskan. Dasar angkanya ada di log pengujian.
- Hijau, kuning, dan merah hanya untuk status, selalu bersama kata dan bentuk. Rak dan grafik memakai biru dan hitam.
- Rekap menggambar jam 07 sampai 16 dan jam lain yang ada kejadiannya. Tiga jam kosong berturut-turut di luar itu dilewati.
- Batas 3 s, 8 s, 5 s, dan fail-safe dibaca dari `firmware/src/config.h`, jadi tidak ada dua sumber angka.
- "Lama kejadian" dihitung dari event `warning`/`alarm` sampai `cleared` di zona. Yang terputus gangguan tidak dihitung.
  Gerbang tidak ikut karena ESP32 tidak mencatat kapan orang yang ditolak pergi. Pelanggaran di Rekap berarti satu
  penolakan atau satu alarm, bukan satu orang.
- Izin yang diberikan saat gambar gelap dicatat dengan `level` 1 dan tampil sebagai "Izin masuk, gambar gelap".
- Dashboard juga mencatat sendiri `offline` dan `online` ke `events.csv` saat ESP32 putus dan kembali.
- Perangkat lain di jaringan yang sama cuma bisa melihat: tanpa diamkan bunyi, ganti sumber data, pilih kamera, dan gambar kamera.

| File | Isi |
|---|---|
| `app.py`, `page.py`, `hub.py` | Entry point Streamlit, wrapper page, dan sumber data (MQTT atau simulasi) |
| `inputs.py` | Kamera tiap titik: menyalakan, mengganti, dan mematikan proses vision |
| `api.py` | Endpoint `/iris/...`: data stream, rekap, CSV, dan perintah |
| `view.py` | Mengubah data mentah menjadi isi layar gerbang dan zona |
| `recap.py`, `history.py` | Isi halaman Rekap K3 dan Model, serta hitungannya |
| `store.py` | `Store` = data di memori (30 menit) + log ke `events.csv`; `MqttSource` = subscribe ke broker, menyambung ulang sendiri |
| `rules.py` | Batas waktu, nama state, dan nama event |
| `sim.py` | Simulator di dalam proses untuk mode Simulasi |
| `ui/` | Tampilan: `main.js` (kerangka), `live.js`, `recap.js`, `model.js`, `samples.js` (foto contoh simulasi), `style.css`, `huruf/`, `contoh/` |
| `test_view.py`, `test_recap.py`, `test_api.py`, `test_inputs.py` | Uji tanpa browser dan broker |

**Simulasi** (`-- --sim`, atau lewat tombol **Kamera dan data** di kanan atas) memakai data contoh, tidak menulis `events.csv`, dan
selalu diberi label "Data simulasi". Satu keadaan bisa ditahan untuk latihan demo, misalnya "Tanpa helm" atau "Server
vision mati". Orangnya foto stok (`ui/contoh/SUMBER.md`) dengan label "Contoh, bukan kamera langsung". Putaran otomatisnya tidak
ikut dihitung di Rekap; keadaan yang ditahan orang ikut. Label yang sama muncul di mode Live kalau datanya dari `sim_publisher.py`.

**Mode rekam:** `?rekam=1` di URL menyembunyikan logo di semua halaman, `?rekam=0` mengembalikannya. Untuk video yang
tidak boleh memuat logo.

### 6.1 Memilih kamera

Tombol **Kamera dan data** (atau **Ganti** di atas gambar) memilih kamera untuk tiap titik, misalnya webcam USB untuk gerbang
dan HP untuk zona. Tiap kamera yang menyala adalah satu proses `run_vision.py --supervised` milik dashboard.

- Yang disimpan nama kameranya. Nomor kamera bergeser saat ada yang dicolok, jadi nomornya dicari ulang setiap kamera dibuka.
  Kamera yang dicabut tidak pernah diganti kamera lain; vision menunggu kamera itu kembali.
- Kamera bermerek sama dibedakan dengan akhiran, misalnya "USB Camera (2)". Saat menyambung ulang, vision mencocokkan device path-nya,
  jadi kamera zona tidak bisa menggantikan kamera gerbang. Kalau kamera seperti ini pindah port, pilih lagi
  di dashboard.
- Satu kamera untuk satu titik. Saat diganti, kamera lama dilepas dulu, jadi titik itu kosong sekitar 10 detik. ESP32
  menganggapnya kamera mati: gerbang terkunci dan alarm zona berhenti, sedangkan titik lain jalan terus.
- Kamera tidak menyala sendiri saat dashboard dibuka. Pilihan terakhir diingat di `dashboard/data/cameras.json` supaya
  cukup satu klik.
- Menutup halaman browser tidak mematikan kamera. Program dashboard yang berhenti atau mati ikut mematikan vision-nya. Untuk pemakaian tanpa dashboard, jalankan vision dari terminal.
- Hanya nama yang sedang tercolok yang diterima, dan hanya dari browser di laptop ini.

### 6.2 Preview kamera

Kamera yang dinyalakan dari dashboard otomatis mengirim gambarnya. Untuk vision dari terminal, nyalakan dengan `run_vision.py --preview-port 8765`; untuk node kedua di laptop yang sama pakai 8766.
Dashboard mencoba kedua port itu sendiri (`-- --preview-port 0` untuk mematikan). Tanpa preview, layarnya
menulis "Gambar kamera belum dikirim" dan panel putusannya tetap jalan.

- Hanya di-bind ke `127.0.0.1`, jadi tidak bisa dibuka dari perangkat lain. Request dari situs lain ditolak.
- Gambar hanya ada di memori: tidak ditulis ke disk dan tidak lewat MQTT.
- Encoding JPEG di thread sendiri, paling banyak 24 FPS, hanya frame terbaru, dan hanya kalau ada yang menonton. Loop
  inferensi tidak menunggu.
- Frame yang lebih tua dari 2 s tidak dikirim, supaya gambar yang freeze tidak dikira live stream.

## 7. Classifier APD scikit-learn (stage 3)

YOLO26 tetap detektor utama (person, head, helmet, safety-vest). Keputusan "APD dipakai atau tidak" per orang, yang
di stage 2 dibuat oleh aturan geometri (`compliance.py`), di stage 3 dibuat oleh classifier scikit-learn yang dilatih
dari rekaman webcam tim.

| Bagian | Isi |
|---|---|
| Kelas | `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD` (4 kelas; `KOSONG` hanya dari pipeline) |
| Fitur (23 dicatat, 17 masuk model; `vision/features.py`) | **Masuk model (17, `MODEL_FEATURES`):** helm & rompi terbaik milik orang itu (conf, posisi vertikal relatif badan, offset horizontal, lebar/tinggi relatif, porsi di dalam bounding box orang, jumlah) dan kepala (conf, posisi, IoU kepala-helm). **Hanya dicatat (6):** conf orang, lebar/tinggi relatif frame, rasio tinggi/lebar, posisi kaki, brightness area orang. Keenamnya dikeluarkan dari model 9 Desember karena dengan 2 aktor nilainya menandai segmen rekaman, bukan APD (F1 leave-one-segment-out 0,751 → 0,780) |
| Data | CSV per sesi di `data/ppe-clf/raw/` dari `run_vision.py --log-csv` (label lewat argumen/tombol 1-4, hanya frame berisi satu orang); kolom tambahan: `rule_cls` (hasil aturan stage 2), `frame_brightness` (brightness seluruh frame kamera), dan sejak Stage 4 `person` (kode orang, opsional) |
| Training | `training/train_classifier.py`: bersihkan → split per segmen rekaman (StratifiedGroupKFold) → Decision Tree, Random Forest, Logistic Regression → pilih CV-F1 terbaik di train → evaluasi test (accuracy, precision, recall, F1, confusion matrix) + pembanding aturan stage 2 + akurasi per tingkat cahaya kamera (redup/sedang/terang) |
| Hasil (9 Des) | 3.235 baris bersih dari 28 segmen (2 aktor). Terpilih **Logistic Regression**: F1 macro 0,790 di test, aturan stage 2 0,822 di data yang sama (leave-one-segment-out 0,780 vs 0,785), jadi setara, belum lebih baik. Rincian: `docs/assets/classifier/metrics.md` |
| Evaluasi Stage 4 (23 Des) | 22 calon model dibandingkan dengan nested CV per segmen; tidak ada yang menang meyakinkan, model tidak diganti. Uji per orang, per sesi, dan confidence interval per segmen: `docs/assets/classifier-stage4/README.md` |
| Inferensi | `run_vision.py` memuat `models/ppe-clf.joblib`; probabilitas di-smoothing 1 s per track, lalu voting helm/rompi 1 s seperti stage 2 |

**Cahaya:** IRIS tidak memakai sensor cahaya. Brightness diukur dari gambar kamera dengan dua cara: brightness area
orang (`brightness`) dan brightness seluruh frame (`frame_brightness`) sama-sama hanya dicatat di CSV (yang kedua juga
dikirim ke dashboard). Keduanya sengaja **bukan** input model, supaya model tidak menghafal kondisi ruangan saat rekaman; gunanya untuk analisis "akurasi vs cahaya" di laporan (`accuracy_vs_brightness.png`).


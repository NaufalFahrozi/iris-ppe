# Kontribusi Anggota — IRIS

Sumber untuk bab "Pembagian Peran Anggota" di laporan Stage 2 dan Stage 3.

## Cara kerja tim

- Tim bekerja bersama dalam sesi kerja di satu laptop (laptop ketua, GPU RTX 4050), sehingga sebagian besar pekerjaan
  dilakukan berdampingan, bukan terpisah per orang. Di Stage 3 hal yang sama berlaku untuk perakitan, rekam data, dan uji.
- Implementasi kode, training, dan draf dokumen dibantu **AI coding agent (Claude Code)** yang diorkestrasi oleh ketua.
  Tim menentukan konsep, aturan, dan keputusan teknis; agent menulis kode dan menjalankan pengujian; hasilnya ditinjau
  dan diuji bersama. Hal ini dinyatakan terbuka agar tidak ada klaim yang menyesatkan.
- Setiap anggota memegang satu bidang sebagai **penanggung jawab utama**: memahami dan menjelaskan bagian itu saat
  presentasi, meninjau hasilnya, dan memutuskan perubahan di bidang tersebut.
- Author commit di GitHub mengikuti bidang yang disentuh (kebijakan tim, lihat `CLAUDE.md` bagian 10), bukan jumlah jam
  kerja seseorang.

## Stage 3 — AI: Crafting Thoughts for Machines

Sumber untuk Tabel 14 di laporan Stage 3. Pembagian bidangnya sama dengan Stage 2; yang berubah isi pekerjaannya.

### Muhammad Naufal Fahrozi — Project Lead & System Integrator

- Arah proyek dan arsitektur Stage 3: kamera tetap satu-satunya sensor (sensor kit yang tidak cocok dicabut), dan
  keputusan kepatuhan diserahkan ke classifier per orang dengan empat kelas.
- Integrasi vision → classifier → MQTT → ESP32 → dashboard di rakitan fisik.
- Koordinasi uji gerbang dan fail-safe (5 dan 9 Desember) serta uji mode zona (10 Desember).
- Laporan Stage 3 bersama Delima.
- Bukti: `README.md`, `CLAUDE.md`, `docs/testing-log.md` (bagian Stage 3), `stage3-hardware/uji-zona/`.

### Christian Mahatma Bima Alpindo — Hardware & Embedded Engineer

- Perakitan dan wiring rangkaian di breadboard, termasuk menyolder OLED.
- Firmware penerima prediksi: aktuator mengikuti kelas dari model lewat tabel `CLASS_TABLE`.
- Pengujian perangkat; aktor A saat rekam dataset dan uji.
- Bukti: `stage3-hardware/`, `firmware/src/main.cpp`, `docs/assets/stage3/serial-log-gerbang.txt`.

### Tua Delima Sitompul — AI & Backend Engineer

- Perekaman dan pelabelan dataset classifier (9 Desember, 3.242 baris mentah, 28 segmen).
- Fitur dari hasil YOLO, training dan evaluasi classifier (Decision Tree, Random Forest, Logistic Regression)
  dibandingkan dengan aturan Stage 2, termasuk analisis akurasi per tingkat cahaya.
- Server inferensi live dan dashboard Streamlit.
- Laporan Stage 3 bersama Naufal.
- Bukti: `vision/features.py`, `vision/ppe_classifier.py`, `training/train_classifier.py`, `data/ppe-clf/`,
  `docs/assets/classifier/`, `dashboard/`.

### Kalingga Dwindra Putraka — Product & Visual Designer

- Identitas visual dan logo, desain grafis dan diagram.
- Konsep dan editing video demo Stage 3.
- Aktor B saat rekam dataset dan uji.
- Bukti: `docs/iris-logo.PNG`, `docs/assets/readme/`, video demo Stage 3.

| Anggota | Peran | Yang dikerjakan di Stage 3 |
|---|---|---|
| Muhammad Naufal Fahrozi | Project Lead & System Integrator | Arah proyek, arsitektur, integrasi, koordinasi uji gerbang dan zona, laporan |
| Christian Mahatma Bima Alpindo | Hardware & Embedded Engineer | Perakitan dan wiring, solder OLED, firmware penerima prediksi, uji perangkat, aktor A |
| Tua Delima Sitompul | AI & Backend Engineer | Rekam dan label dataset, fitur, training dan evaluasi classifier, server inferensi, dashboard, laporan |
| Kalingga Dwindra Putraka | Product & Visual Designer | Logo, desain grafis dan diagram, konsep dan editing video demo, aktor B |

## Stage 2 — IoT: Device & Hardware Discovery

### Muhammad Naufal Fahrozi — Project Lead & System Integrator

- Perencanaan proyek, jadwal, dan pembagian irisan kerja; orkestrasi AI agent; maintainer repo GitHub.
- Keputusan teknis utama: arsitektur server vision terpusat + ESP32 per titik, broker HiveMQ publik (TLS 8883),
  pemilihan dataset dan model YOLO26m, kebijakan fail-safe.
- Integrasi end-to-end vision → MQTT → ESP32 → dashboard dan koordinasi pengujian (irisan 2–5).
- Menjalankan benchmark training di Google Colab T4 sebagai pembanding laptop.
- Bagian laporan: latar belakang, problem statement & tujuan, target user, arsitektur, kesimpulan, pengembangan lanjutan.
- Bukti: `CLAUDE.md`, `README.md`, `docs/demo-runbook.md`, `docs/testing-log.md` (irisan 2–5).

### Christian Mahatma Bima Alpindo — Hardware & Embedded Engineer

- Pemilihan komponen dan alasannya (ESP32, servo SG90, LED, buzzer, OLED SSD1306, push button, switch).
- Rangkaian dan wiring Wokwi, pemetaan GPIO yang aman (tanpa strapping pin untuk output).
- Firmware ESP32: state machine gerbang (FAULT/IDLE/GRANTED/DENIED) dan zona (FAULT/NORMAL/WARNING/ALARM), aktuator,
  log Serial terstruktur, MQTT TLS, fail-safe heartbeat.
- Pengujian sisi perangkat di wokwi-cli dan wokwi.com; proyek wokwi.com untuk pengumpulan.
- Bagian laporan: daftar komponen, wiring diagram, Pin/GPIO, logika program ESP32.
- Bukti: `firmware/`, `docs/design.md` bagian 2–4, `docs/assets/irisan1/`, `docs/assets/irisan2/`.

### Tua Delima Sitompul — AI & Backend Engineer

- Dataset: SH17 sebagai utama, ditambah 4 dataset publik; remap kelas, pseudo-label person/head, total 17.313 gambar train.
- Training YOLO26m (3 run) dan evaluasi: AP per kelas, ambang keyakinan F1, FPS.
- Pipeline vision: tracking ByteTrack, aturan kepatuhan berbasis posisi kotak, voting 1 detik, timer pelanggaran per
  orang, ROI gerbang, publisher MQTT dan heartbeat.
- Sisi data dashboard: langganan MQTT, compliance rate, pencatatan event ke CSV.
- Merapikan isi, format, dan versi final laporan .docx.
- Bagian laporan: computer vision, komunikasi MQTT, dashboard (sisi data).
- Bukti: `training/`, `vision/`, `dashboard/app.py`, `docs/assets/model/`, `docs/assets/irisan3/`.

### Kalingga Dwindra Putraka — Product & Visual Designer

- Identitas visual IRIS (logo), block diagram dan diagram arsitektur.
- Desain tampilan dashboard dan tata letak screenshot pengujian.
- Cover dan tata letak laporan .docx; penyusunan draf laporan 16 bab.
- Storyboard dan editing video demo .mp4.
- Bagian laporan: cover, semua diagram/visual, screenshot & tata letak, video demo.
- Bukti: `docs/iris-logo.PNG`, `docs/assets/`, laporan .docx di `docs/`, video demo.

### Pengujian Stage 2

Semua anggota ikut dalam pengujian skenario T1–T6 dan uji langsung di depan webcam dengan helm dan rompi
(`docs/testing-log.md`, `docs/demo-runbook.md`).

### Ringkasan Stage 2 (laporan Stage 2, bab 13)

| Anggota | Peran | Tanggung jawab utama |
|---|---|---|
| Muhammad Naufal Fahrozi | Project Lead & System Integrator | Perencanaan, arsitektur, integrasi end-to-end, koordinasi uji, laporan final |
| Christian Mahatma Bima Alpindo | Hardware & Embedded Engineer | Komponen, wiring & GPIO Wokwi, firmware ESP32, uji perangkat |
| Tua Delima Sitompul | AI & Backend Engineer | Dataset, training & evaluasi YOLO, pipeline vision, MQTT, data dashboard |
| Kalingga Dwindra Putraka | Product & Visual Designer | Logo, diagram, desain dashboard, cover & tata letak laporan, video demo |

Implementasi dibantu AI coding agent (Claude Code) di bawah arahan ketua; seluruh anggota meninjau, menguji, dan mampu
menjelaskan bagiannya.

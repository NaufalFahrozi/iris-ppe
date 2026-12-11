# CLAUDE.md — IRIS · Tim Montblanc · Samsung Innovation Campus Batch 8

Konteks proyek untuk agent. **Baca seluruh file ini sebelum mengerjakan apa pun.** Setiap ada keputusan baru, perbarui bagian "Keputusan teknis", "Hal yang masih terbuka", dan "Status", lalu commit bersama perubahan terkait.

---

## 1. Identitas proyek

| | |
|---|---|
| Produk | **IRIS** (nama merek, bukan singkatan) |
| Judul | **IRIS: Smart PPE Compliance Gate and Monitoring System Using Computer Vision** |
| Program | Samsung Innovation Campus (SIC) Batch 8, jalur IoT |
| Tugas | Tugas akhir *Selection Phase 2 – IoT: Device and Hardware Discovery* |
| Tim | **Montblanc**, Universitas Mulawarman |
| Repo | `github.com/NaufalFahrozi/iris-ppe`, **publik**, owner ketua, anggota lain sebagai collaborator |
| Lisensi repo | **AGPL-3.0** (selaras dengan Ultralytics YOLO) |
| **Deadline stage 2** | **Jumat, 30 Oktober 2026, 24:00 WITA**. Target internal: kumpulkan paling lambat 22:00 WITA |
| Hasil stage 2 | Peringkat 2 dari 88 tim (skor rata-rata 91), lolos ke stage 3 |
| Stage 3 | *Selection Phase 3 – AI: Crafting Thoughts for Machines*. Rakitan fisik + classifier scikit-learn. Pengumpulan: laporan .docx dan video demo .mp4 (link Google Drive). **Deadline Jumat, 11 Desember 2026, 23:59 WIB** |

Anggota:

| Nama | Peran | GitHub |
|---|---|---|
| Muhammad Naufal Fahrozi | Ketua · Project Lead & System Integrator | [NaufalFahrozi](https://github.com/NaufalFahrozi) |
| Christian Mahatma Bima Alpindo | Hardware & Embedded Engineer | [ChristianMahatma](https://github.com/ChristianMahatma) |
| Tua Delima Sitompul | AI & Backend Engineer | [delima-sitompul](https://github.com/delima-sitompul) |
| Kalingga Dwindra Putraka | Product & Visual Designer | [whateverkmeans](https://github.com/whateverkmeans) |

Tim bekerja bersama di semua bagian; peran di bawah menunjukkan **penanggung jawab utama** tiap bidang.

| Peran | Tanggung jawab stage 2 | Bagian laporan yang dipegang |
|---|---|---|
| **Project Lead & System Integrator** (Naufal) | Perencanaan dan orkestrasi pekerjaan (termasuk agent), maintainer repo, integrasi end-to-end vision ↔ MQTT ↔ ESP32 ↔ dashboard, koordinasi pengujian, penyusunan laporan final | Latar belakang, problem statement & tujuan, target user, arsitektur sistem, kesimpulan, pengembangan lanjutan |
| **Hardware & Embedded Engineer** (Christian) | Pemilihan komponen dan alasannya, rangkaian & wiring di Wokwi, pemetaan GPIO, firmware ESP32 (state machine, aktuator, Serial log), pengujian sisi perangkat. Stage 3: perakitan hardware fisik | Daftar komponen, wiring diagram, Pin/GPIO, logika program ESP32 |
| **AI & Backend Engineer** (Delima) | Dataset, training & evaluasi YOLO, pipeline vision (tracking, aturan kepatuhan), publisher MQTT, backend data dashboard | Bagian computer vision, komunikasi MQTT, dashboard (sisi data) |
| **Product & Visual Designer** (Kalingga) | Identitas visual IRIS (logo), block diagram & diagram arsitektur, desain tampilan dashboard, cover & tata letak laporan, storyboard dan editing video demo | Cover, semua diagram/visual, screenshot & tata letak, video demo |

Semua anggota ikut pengujian dan harus bisa menjelaskan bagian yang dipegangnya saat presentasi. Catat pekerjaan yang benar-benar dilakukan tiap anggota di `docs/contributions.md`.

**Sumber kebenaran syarat tugas: `docs/study-case-guideline-stage-2.pdf`.** Kalau isi file ini bertentangan dengan PDF, ikuti PDF dan laporkan perbedaannya ke tim.

Repo ini tidak dipisah per stage. Kalau tim lolos ke stage 3, pekerjaan dilanjutkan di repo yang sama. Saat pengumpulan stage 2, buat tag `stage2-submission`.

---

## 2. Bahasa

- **Laporan .docx: Bahasa Indonesia.** Istilah teknis yang lazim boleh tetap bahasa Inggris (MQTT, GPIO, bounding box, payload). Pada penyebutan pertama tulis "Alat Pelindung Diri (APD) / *Personal Protective Equipment* (PPE)".
- **Judul proyek: bahasa Inggris** (seperti di atas), dipakai juga di cover laporan.
- Percakapan dengan tim: Bahasa Indonesia santai.
- Kode, nama variabel, nama file, dan commit message: bahasa Inggris.
- Komentar kode dan README: Bahasa Indonesia atau Inggris, konsisten per file.

---

## 3. Syarat tugas stage 2 (ringkasan PDF)

### 3.1 Tujuan peserta
Memilih komponen sesuai fungsi; merancang rangkaian ESP32 dengan input dan output; membuat logika program dasar; memahami alur **Input/Sensing → Processing/Logic → Output/Actuation → Communication → Visualization**; memakai Wokwi sebagai media utama simulasi dan pengujian; mendokumentasikan proyek secara sistematis dan bekerja sebagai tim.

### 3.2 Tahapan yang wajib diikuti
Ideasi → device discovery → hardware design → programming → communication → testing → documentation.

### 3.3 Detail proyek dan cara IRIS memenuhinya

| Bagian PDF | Syarat | IRIS |
|---|---|---|
| A. Tema / use case | Masalah, target user, input/proses/output/komunikasi/visualisasi, judul | Kepatuhan APD di area kerja berisiko; lihat bagian 4 |
| B. Device & hardware discovery | ESP32 controller utama; ≥1 input; ≥1 output; identifikasi GPIO; daftar komponen + alasan; dapat disimulasikan di Wokwi | Bagian 5 dan `docs/design.md` |
| C. Arsitektur & wiring | Block diagram Input → ESP32/Logic → Output, ditambah Communication → MQTT/Broker → Application/Dashboard; wiring di Wokwi; jelaskan power, GPIO, ground, koneksi antarperangkat | `docs/design.md`, `firmware/diagram.json` |
| D. Programming & logic | Program ESP32 (Arduino IDE/PlatformIO); baca input → hasilkan output; logic sesuai use case; Serial Monitor untuk debugging; testing & debugging | `firmware/` |
| E. Communication | Serial untuk memahami aliran data; MQTT via **HiveMQ Cloud**; topic & payload konsisten | Bagian 7. Broker: **HiveMQ public broker** (`broker.hivemq.com`, TLS 8883), karena paket gratis HiveMQ Cloud Serverless sudah ditutup untuk pengguna baru (lihat bagian 5, "Broker MQTT") |
| F. Visualization | Python + paho-mqtt; Colab/IDE Python; **Plotly atau Matplotlib**; minimal tampilkan data/status/trend | `dashboard/` |
| G. Testing | ≥3 skenario; kondisi normal dan abnormal; catat Input, Expected, Actual, Status; bukti screenshot/video | `docs/testing-log.md` |

### 3.4 Minimum requirement (semua wajib)
- ESP32 sebagai controller utama
- Minimal 1 input device/sensor
- Minimal 1 output device/aktuator/indikator
- Wokwi sebagai media simulasi
- Program yang menunjukkan fungsi utama
- Serial Monitor sebagai media debugging/data output
- Dokumentasi wiring dan logic

Fitur rekomendasi yang **diambil semua** oleh IRIS: MQTT + broker HiveMQ (public broker, lihat bagian 5), Python + paho-mqtt, dashboard Plotly, serta OLED/servo/buzzer.

### 3.5 Dokumentasi akhir (deliverable)
1. Laporan **.docx** (tanpa slide/presentasi)
2. Link proyek Wokwi
3. Source code/sketch
4. Video demo **.mp4**
5. Screenshot hasil pengujian

### 3.6 Isi laporan .docx (urutan mengikuti PDF)
1. Cover: judul, tim, anggota, universitas
2. Latar belakang masalah
3. Problem statement dan tujuan
4. Target user/use case
5. System architecture/block diagram
6. Daftar komponen dan alasan pemilihan
7. Wokwi circuit/wiring diagram
8. Pin/GPIO yang digunakan
9. Penjelasan logika program
10. Serial/MQTT communication
11. Dashboard/visualization
12. Test scenario dan hasil pengujian
13. Screenshot/output
14. Pembagian peran anggota
15. Kesimpulan
16. Pengembangan lanjutan (opsional, tetapi IRIS mengisinya)

### 3.7 Rubrik penilaian

| Kategori | Rincian | Bobot |
|---|---|---|
| Project Structure | Ide & relevansi 5%, Problem statement & tujuan 5% | 10% |
| Device & Hardware Discovery | Pemilihan komponen 5%, Fungsi/GPIO 5%, Wiring & architecture 10% | 20% |
| Programming & Functionality | Logic/program 15%, Input-output 10%, Debugging/stability 5% | 30% |
| Communication & Visualization | Serial 5%, MQTT/HiveMQ 5%, Dashboard/visualization 5% | 15% |
| Documentation, Testing & Teamwork | Laporan 5%, Testing 5%, Kontribusi 5%, **Video demo 10%** | 25% |

### 3.8 Catatan penting dari PDF
- Pemilihan komponen harus punya **alasan teknis yang jelas**.
- **Wokwi adalah media simulasi utama.**
- MQTT, HiveMQ, dan dashboard dipakai sesuai kebutuhan proyek.
- Kreativitas boleh selama proyek **realistis, dapat diuji, dan dapat didemonstrasikan**.

---

## 4. Konsep sistem

### 4.1 Masalah
Pengawasan kepatuhan APD di area kerja berisiko (konstruksi, pabrik, tambang) umumnya dilakukan manual, sehingga tidak konsisten dan tidak terdokumentasi. Data kecelakaan kerja untuk latar belakang **wajib diambil dari sumber resmi** (mis. Kemnaker, BPJS Ketenagakerjaan) dan dikutip. Jangan mengarang angka.

### 4.2 Target user
- Petugas K3/HSE dan supervisor lapangan (pengguna dashboard dan penerima alarm)
- Pekerja (pengguna langsung gerbang)

### 4.3 Dua mode wajib (MVP)
1. **Gerbang (preventif):** kamera di titik masuk → deteksi APD → ESP32 memutuskan → servo palang buka/tutup, LED, buzzer, OLED.
2. **Monitoring ala CCTV (detektif):** kamera di zona kerja → pantau terus → **eskalasi berdasarkan durasi pelanggaran**:
   - pelanggaran singkat: diabaikan (hindari false alarm)
   - berlanjut: peringatan (LED kuning, OLED)
   - lebih lama: alarm (buzzer, LED merah) dan event ke dashboard
   - patuh kembali: reset otomatis

   Nilai ambang durasi ditentukan saat pengujian, simpan sebagai konstanta konfigurasi.

Kedua mode memakai pipeline yang sama; bedanya hanya di logic.

### 4.4 Batas scope

| Tingkat | Isi |
|---|---|
| Wajib | APD **helm + rompi**, satu aturan (keduanya wajib), mode gerbang, mode monitoring dengan eskalasi, fail-safe, dashboard dasar, ≥3 skenario tes |
| Tambahan jika sempat | Profil aturan APD per zona, satu jenis APD ekstra (mis. kacamata) |
| Pengembangan lanjutan (cukup ditulis di laporan) | Banyak jenis APD, aturan adaptif berdasarkan sensor lingkungan, RFID identitas pekerja, multi-server untuk puluhan kamera |

Jangan menambah fitur di luar tingkat "Wajib" sebelum seluruh tingkat itu berjalan dan teruji.

### 4.5 Arsitektur

```
Kamera gerbang ─┐
Kamera zona ────┼─► Server vision terpusat (laptop, GPU RTX 4050)
                │     YOLO + tracking + aturan kepatuhan
                │              │
                │              ▼  publish
                │   HiveMQ public broker (MQTT, TLS 8883)
                │       │            │             │
                ▼       ▼            ▼             ▼
            ESP32 gerbang      ESP32 zona     Dashboard Python
         (servo, LED, buzzer,  (LED, buzzer,   (paho-mqtt + Plotly)
          OLED, tombol)         OLED)
```

- Hasil deteksi YOLO diperlakukan sebagai **sensor virtual** yang masuk ke ESP32 lewat MQTT. Tombol fisik di ESP32 adalah input fisik (override/reset supervisor dan mode uji).
- Wokwi tidak menjalankan YOLO atau feed kamera sungguhan, jadi server vision berjalan di luar Wokwi. Jelaskan ini apa adanya di laporan.
- **Tidak memakai Raspberry Pi per kamera.** Komputasi dipusatkan di server, ESP32 per titik hanya untuk aktuasi (murah, mudah diperbanyak).
- Untuk simulasi Wokwi, satu ESP32 boleh berperan sebagai controller untuk gerbang dan zona sekaligus. Di laporan, jelaskan bahwa implementasi nyata memakai satu node per titik.

---

## 5. Keputusan teknis

- **Deteksi per orang:** deteksi `person` dan item APD, lalu kaitkan APD ke orang berdasarkan posisi kotak (helm di area kepala, rompi di area badan). Jangan mengandalkan kelas "no-helmet".
- **Aturan gerbang:**
  - definisikan region of interest (ROI) area masuk, termasuk zona antre di belakangnya
  - palang terbuka hanya jika **semua** orang di ROI patuh
  - evaluasi tetap berjalan selama palang terbuka; pelanggar muncul → palang menutup + alarm
  - jendela terbuka dibatasi waktu
- **Monitoring:** tracking ID untuk timer per orang. Jika tracking bermasalah, fallback ke durasi di level frame dan catat sebagai keterbatasan.
- **Fail-safe:** server vision mengirim heartbeat. Kalau heartbeat atau pesan berhenti melewati batas waktu, ESP32 masuk mode aman (gerbang terkunci, indikator gangguan aktif).
- **Mode uji standalone:** tombol/switch di Wokwi mensimulasikan hasil deteksi, sehingga seluruh logic ESP32 bisa diuji tanpa YOLO.
- **Serial Monitor:** firmware mencetak log terstruktur (koneksi WiFi/MQTT, payload diterima, transisi state, aksi aktuator). Ini bukti untuk rubrik Serial dan Debugging.
- **Broker MQTT (diputuskan 2026-10-29):** pakai **HiveMQ public broker** `broker.hivemq.com` port **8883 (TLS)**, tanpa username/password. Alasan: paket gratis HiveMQ Cloud Serverless sudah tidak bisa dibuat pengguna baru (dipensiunkan 31 Des 2026); Starter hanya trial 15 hari dan meminta kartu, sehingga link Wokwi dan bukti laporan bisa mati setelah trial. Konsekuensi yang ditulis di laporan: broker publik tanpa autentikasi (siapa pun yang tahu topic bisa membaca/mengirim pesan), tanpa SLA. Topic memakai prefix unik untuk menghindari tabrakan, bukan sebagai pengaman. Host, port, kredensial, dan prefix dibaca dari konfigurasi (`.env`) agar bisa pindah ke HiveMQ Cloud ber-autentikasi tanpa ubah logika.
- **Privasi:** tanpa face recognition, tanpa menyimpan video. Hanya event dan angka yang dikirim.
- **Stage 3 – classifier scikit-learn (diputuskan agent 2026-12-03, Nopal memberi kendali penuh):** YOLO tetap
  pendeteksi utama; keputusan per orang dibuat classifier sklearn dari 17 fitur deteksi YOLO (posisi/keyakinan
  helm, rompi, kepala relatif badan). Kelas `PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD` (+ `KOSONG` dari
  pipeline). Data = rekaman webcam tim (`docs/panduan-rekam-dataset.md`), split per segmen rekaman, model terpilih dari
  DT/RF/LogReg dengan CV-F1. Kelas AMAN/WASPADA/BAHAYA dari sensor lingkungan ditolak: labelnya akan ditentukan ambang
  buatan sendiri (rule-based terselubung). Hasil dikirim di `detection.prediction`; ESP32 memetakan `cls` ke aktuator. Rincian
  `docs/design.md` bagian 5 & 7.
- **Stage 3 – fitur model 17, bukan 23 (2026-12-09):** 6 fitur konteks orang (`p_conf`, `p_w`, `p_h`, `p_aspect`,
  `p_bottom`, `brightness`) tetap dicatat di CSV tapi tidak masuk model (`MODEL_FEATURES` di `vision/features.py`),
  karena dengan 2 aktor nilai itu menandai segmen rekaman. Leave-one-segment-out: LogReg 0,751 → 0,780 macro F1
  (aturan stage 2: 0,785). Dataset sesi 1–2: 2 aktor, 28 segmen, 3.242 baris (`data/ppe-clf/raw/`).
- **Stage 3 – firmware rakitan fisik (2026-12-03):** aktuator dipicu `cls` lewat tabel `CLASS_TABLE` di
  `firmware/src/main.cpp` (`driver` ml/rule/test tercatat di status). WiFi hotspot dari `firmware/src/secrets.h`
  (gitignore, contoh `secrets.example.h`); tanpa file itu / env `wokwi` → `Wokwi-GUEST` ch 6. Buzzer aktif
  (`digitalWrite`) di hardware, nada PWM di Wokwi. Build: `pio run -e esp32dev` (hardware) / `-e wokwi`.
- **Stage 3 – kamera satu-satunya sensor (diputuskan Nopal 2026-12-04):** IRIS = gerbang APD berbasis computer vision.
  Hanya pakai komponen yang cocok dengan tema/judul dan tetap di dalam guideline; komponen kit yang tidak cocok tidak
  dipaksakan, komponen yang cocok tapi tidak ada di kit boleh dibeli (mis. servo SG90). PIR, LDR, DHT11, IR, relay,
  topic `sensors`, dan kelas cadangan `bahaya` dicabut dari firmware, Python, dashboard, docs, laporan, dan video.
  Hardware final = set stage 2 (pin tidak berubah). Cahaya diukur dari gambar kamera: `frame_brightness` (rata-rata
  kecerahan frame, 0..1) dikirim di `detection` dan dicatat per baris CSV, **bukan** fitur model;
  `training/train_classifier.py` melaporkan akurasi per tingkat cahaya (redup/sedang/terang).
- **Stage 3 – sisa yang melenceng dibersihkan (2026-12-05, disetujui Nopal):** hook asisten LLM di dashboard, mode
  latihan `--ignore-vest` (menu 3/4 launcher), dan topic terpisah `<node>/prediction` dihapus. Prediksi hanya lewat
  `detection.prediction` (`cls`, `conf`). Menu `start-iris.bat` sekarang 1 gerbang, 2 zona, 3 simulator, 4 dashboard,
  5 dashboard simulasi.
- **Keterbatasan yang diakui di laporan:** tailgating tidak 100% tertutup; akurasi bergantung pada cahaya, sudut, oklusi, dan kerumunan; kapasitas satu GPU terbatas; server terpusat adalah titik tunggal kegagalan. Sistem diposisikan sebagai alat bantu pengawasan, bukan pengganti prosedur K3.

### 5.1 Model
- **Ultralytics YOLO26**, generasi terbaru yang tersedia (YOLO27 belum dirilis). Mode tracking didukung untuk model deteksi. Fine-tune dari bobot pretrained COCO.
- **Final: `yolo26m`** (diputuskan 2026-10-29 setelah run 3: 77–80 FPS di 640 sudah jauh di atas kebutuhan real-time, sehingga `yolo26s` tidak dilatih). Rencana awal: kandidat utama `yolo26m`, pembanding `yolo26s`. Pilih final berdasarkan mAP di validation set **dan** FPS inferensi live di laptop (ukur, jangan diasumsikan). Demo butuh inferensi + tracking + MQTT berjalan lancar bersamaan.
- `yolo26l`/`yolo26x` hanya dicoba kalau semua irisan wajib sudah selesai.
- Hardware: laptop tim dengan RTX 4050. Cek VRAM dengan `nvidia-smi`, pakai `batch=-1` (autobatch). Google Colab sebagai cadangan.

### 5.2 Dataset
- **Utama: SH17** (8.099 gambar, 17 kelas termasuk Person, Head, Helmet, Safety-vest; label format YOLO; tersedia di Kaggle).
  - Pakai subset kelas: `person`, `head`, `helmet`, `safety-vest` (tambah `glasses` hanya jika APD ekstra diambil). Remap ID kelas ke skema IRIS.
  - Gunakan split resmi SH17 (`train_files.txt`, `val_files.txt`).
  - Gambar beresolusi tinggi: pertimbangkan resize offline agar loading tidak jadi bottleneck.
  - **Lisensi CC BY-NC-SA 4.0** (non-komersial, share-alike). Cantumkan atribusi dan sitasi di README dan laporan. Jika IRIS kelak dikomersialkan, dataset harus diganti.
- **Pendamping (opsional): Ultralytics Construction-PPE** (1.416 gambar, 11 kelas, AGPL-3.0, unduh otomatis). Skemanya berbeda (punya kelas negatif seperti `no_helmet`, tidak ada `no_vest`), jadi tidak digabung di run pertama.
- **Data rekaman tim: tidak tersedia** (dikonfirmasi ketua 2026-10-29). Sebagai gantinya, test set = split test publik yang tidak dipakai training (CPPE test, CSS test, SHRJ test 600, HHV test 1.000). Uji kondisi nyata dilakukan langsung di depan kamera saat demo; dicatat sebagai keterbatasan di laporan.
- **Dataset tambahan run 3 (diputuskan agent atas mandat ketua):** Construction Site Safety (Roboflow via Kaggle, CC BY 4.0), Safety Helmet & Reflective Jacket (Apache 2.0, subset 4.000), HardHat-Vest v3 (CC0, subset 6.000 dengan prioritas gambar berompi). Kelas person/head yang tidak dilabeli diisi pseudo-label (`training/prepare_extra.py`); gambar pseudo-label yang kemungkinan banyak orang tak berlabel dibuang dari train (`training/build_merged.py`). Catatan: kotak helm di HardHat-Vest membungkus seluruh kepala (SH17 hanya helm), sehingga mAP50-95 helm bisa sedikit terpengaruh. Total train 17.313 gambar (rompi 13,6 ribu instance).
- **Fallback:** bobot pretrained yang dirilis penulis SH17, jika training gagal atau terlambat. Cek format kelas dan lisensinya.

### 5.3 Prosedur training
1. Jalankan 1 epoch singkat untuk mengukur waktu per epoch dan pemakaian VRAM.
2. Tentukan budget training (gunakan argumen batas waktu dan `patience` dari Ultralytics; cek dokumentasi) supaya **training selesai paling lambat Jumat pagi**.
3. Training berjalan di background sementara irisan 0–2 dikerjakan. Sampai model siap, pipeline vision dikembangkan memakai bobot COCO (`person`) atau mode uji.
4. Simpan metrik (mAP50, mAP50-95 per kelas, confusion matrix, FPS) ke `docs/assets/` untuk laporan.

Hasil langkah 0 (2026-10-29):
- Probe `yolo26m`, imgsz 640: AutoBatch memilih batch 3 (VRAM ~2,1 GB dari 6 GB), **1 epoch = 420 detik** termasuk validasi.
- Uji batch 8 membuat laptop **mati mendadak** saat validasi (Kernel-Power 41 tanpa bugcheck; log juga mencatat charger putus-sambung). Penyebab pasti belum diketahui (daya/panas atau charger).
- Keputusan: run penuh memakai **batch 4, workers 4**, `--time 14`, `patience 20`, max 100 epoch, dengan `training/gpu_log.ps1` mencatat suhu/daya GPU dan `--resume` jika terputus. Laptop harus tercolok charger dengan kabel yang kencang.
- Statistik subset SH17-IRIS: `safety-vest` hanya 168 gambar train (433 instance), `helmet` 373 gambar. Run pertama tetap SH17 saja; Construction-PPE dipertimbangkan untuk fine-tune kedua jika AP rompi/helm lemah (keputusan dataset didelegasikan ke agent oleh ketua).

Hasil run 1 `sh17-yolo26m` (SH17 saja): berhenti oleh EarlyStopping di epoch 21 (1,5 jam); `patience=20` terlalu
pendek karena mAP turun setelah warmup lalu naik pelan. Best = epoch 1. AP50 val SH17 (best / epoch 21):
person 0,92/0,89, head 0,92/0,90, helmet 0,62/0,64, **safety-vest 0,35/0,33 (recall ~0,2)**.

Run 2 `merged-yolo26m` (dimulai 2026-10-29 04:13): data **SH17-IRIS + Construction-PPE-IRIS**
(`training/prepare_cppe.py`: Person→person, no_helmet→head, helmet→helmet, vest→safety-vest; kepala berhelm yang tidak
berlabel di Construction-PPE diisi **pseudo-label** dari model run 1, conf ≥ 0,5). Rompi train naik 433 → 1.702 instance,
helm 773 → 2.114. Fine-tune dari `last.pt` run 1, AdamW lr0 0,0005, cos LR, warmup 1, `patience 30`, `--time 6`,
batch 4. Metrik utama yang dilaporkan: val SH17 (bebas pseudo-label) + val gabungan. Dihentikan di epoch 10
(mAP50 val gabungan 0,804) untuk diganti run 3.

Run 3 `all-yolo26m` (mulai 2026-10-29 05:21): `datasets/iris-all.yaml` (5 sumber), dari best run 2, AdamW lr0 0,0005,
cos LR, warmup 1, maks 40 epoch, `patience 25`, `--time 7`, batch 4.
Selesai 2026-10-29 17:42 di epoch 38 (batas `--time`); best = epoch terakhir. Hasil (`training/evaluate.py`,
`docs/assets/model/metrics.md`): val gabungan mAP50 0,868 / mAP50-95 0,614; **val SH17 mAP50 0,748** (person 0,92, head
0,92, helmet 0,64, **rompi 0,51**, naik dari 0,33); test publik mAP50 0,846 (helm 0,85, rompi 0,93). FPS model.track di
RTX 4050: 77–80 (imgsz 640), 27–28 (1280). Bobot terpasang di `models/iris-best.pt`.

---

## 6. Komponen awal (stage 2, Wokwi)

| Komponen | Fungsi | Alasan |
|---|---|---|
| ESP32 DevKit | Controller utama, logic, WiFi/MQTT | Wajib dari tugas; WiFi bawaan |
| Servo (mis. SG90) | Palang gerbang | Aktuasi yang jelas dan terlihat di demo |
| LED merah, kuning, hijau + resistor | Status patuh / peringatan / pelanggaran | Indikator visual murah |
| Buzzer | Alarm | Peringatan audio |
| OLED SSD1306 (I2C) | Menampilkan status dan APD yang kurang | Informasi spesifik bagi pekerja |
| Push button (≥1) | Override/reset supervisor, input fisik | Memenuhi input fisik, mendukung mode uji |
| Kamera (di luar Wokwi) | Sumber citra untuk server vision | Komponen utama deteksi APD |

Pemetaan GPIO ditentukan di `docs/design.md`. Pilih pin yang aman untuk ESP32 (hindari strapping pin dan pin input-only untuk output). **Cek ketersediaan setiap komponen di Wokwi** sebelum dipakai.

---

## 7. Topic dan payload MQTT (final di irisan 2; rincian lengkap di `docs/design.md` bagian 5)

| Topic | Arah | Contoh payload |
|---|---|---|
| `<prefix>/<node>/detection` | server → ESP32, dashboard | `{"ts":..., "person_count":2, "persons":[{"id":1,"helmet":true,"vest":true},{"id":2,"helmet":false,"vest":true}], "violators":[2]}` |
| `<prefix>/<node>/status` | ESP32 → dashboard | `{"ts":..., "mode":"gate", "state":"DENIED", "gate":"closed", "missing":["helmet"]}` |
| `<prefix>/<node>/event` | ESP32 → dashboard | `{"ts":..., "type":"alarm", "level":2, "person_id":2, "duration_s":12}` |
| `<prefix>/<node>/override` | dashboard/supervisor → ESP32 | `{"cmd":"reset"}` |
| `<prefix>/server/heartbeat` | server → ESP32 | `{"ts":...}` |

`<prefix>` default `sic8-montblanc/iris` (env `MQTT_TOPIC_PREFIX`), wajib karena broker publik dipakai bersama. `<node>` contoh: `gate1`, `zoneA`. Semua payload JSON, field konsisten, timestamp selalu ada.

---

## 8. Struktur repo (usulan)

```
iris-ppe/
├── CLAUDE.md
├── README.md                # ringkasan proyek, tim, cara menjalankan, link Wokwi
├── .gitignore
├── .env.example             # nama variabel tanpa nilai rahasia
├── docs/
│   ├── study-case-guideline-stage-2.pdf
│   ├── design.md            # komponen, GPIO, block diagram, state machine
│   ├── testing-log.md       # tabel pengujian
│   ├── contributions.md     # siapa mengerjakan apa (untuk laporan)
│   └── assets/              # diagram, screenshot pengujian
├── firmware/                # PlatformIO: platformio.ini, src/, diagram.json, wokwi.toml
├── vision/                  # inferensi YOLO, tracking, aturan kepatuhan, publisher MQTT
├── training/                # training/evaluasi YOLO + classifier sklearn (tanpa dataset gambar)
├── data/ppe-clf/            # CSV rekaman dataset classifier stage 3 (angka saja, tanpa gambar)
├── stage3-hardware/         # panduan rakit fisik, sketch tes komponen, uji-zona/ (skrip + data uji 10 Des)
└── dashboard/               # Streamlit + paho-mqtt + Plotly (stage 3; stage 2 memakai Plotly Dash)
```

---

## 9. Wokwi

- Simulasi lokal memakai `wokwi-cli` dengan token dari dashboard Wokwi CI di environment variable `WOKWI_CLI_TOKEN`. `wokwi-cli` punya mode MCP (eksperimental) untuk integrasi agent. Cek dokumentasi resmi untuk detail dan kuota sebelum mengandalkannya.
- `firmware/wokwi.toml` menunjuk ke firmware hasil build PlatformIO (`.bin`/`.elf`).
- Manfaatkan `--serial-log-file`, `--screenshot-*`, dan scenario file untuk pengujian otomatis dan bukti laporan.
- ESP32 di Wokwi terhubung internet lewat WiFi virtual `Wokwi-GUEST` (tanpa password). **Uji koneksi TLS ke broker HiveMQ (`broker.hivemq.com:8883`) sedini mungkin.**
- **Link proyek Wokwi untuk pengumpulan harus berupa proyek di wokwi.com.** Jaga agar sketch bisa dikompilasi di sana: siapkan versi `sketch.ino`, `diagram.json`, dan `libraries.txt`, lalu uji di wokwi.com sebelum pengumpulan. Dengan broker publik tidak ada kredensial MQTT; jika kelak pindah ke broker ber-autentikasi, kredensial di proyek publik wokwi.com harus khusus demo dan bisa dicabut.
- Rangkaian buatan agent **wajib diverifikasi visual** di Wokwi sebelum dianggap benar.
- **Kuota menit CI gratis Wokwi (wokwi-cli) habis sejak 2026-10-29 siang** (berlaku per bulan). Uji simulasi berikutnya
  dilakukan di editor wokwi.com (gratis, ada antrean build); handshake TLS di sana butuh 30 s.

---

## 10. Git dan GitHub

- **Commit setiap unit kerja yang sudah berjalan dan teruji, lalu langsung push ke GitHub.** Jangan menumpuk banyak perubahan dalam satu commit.
- Format commit: Conventional Commits berbahasa Inggris, mis. `feat(firmware): add gate state machine`, `fix(vision): correct helmet-to-person matching`, `docs: update testing log`.
- `main` harus selalu dalam kondisi berjalan. Pekerjaan besar atau eksperimen di branch `feat/<topik>`, di-merge setelah teruji.
- Dilarang: force push ke `main`, menulis ulang history yang sudah di-push, commit file rahasia.
- **Jangan commit:** `.env`, token/kredensial, dataset, bobot model besar (`*.pt`, `*.onnx`), video mentah, folder build (`.pio/`, `runs/`, `__pycache__/`). Bobot model final dibagikan lewat GitHub Releases atau tautan Drive yang dicatat di README.
- **Kontribusi (rubrik 5%):** commit dibuat oleh anggota yang benar-benar mengerjakan. Agent tidak memalsukan author atau co-author. Catat pembagian kerja yang sebenarnya di `docs/contributions.md`.
  - Kebijakan atribusi (diputuskan ketua 2026-10-29, semua anggota setuju): tim bekerja bersama di satu laptop (akun git
    Naufal) dan pembagian author commit diserahkan ke agent. Author commit = penanggung jawab bidang yang disentuh
    (firmware/Wokwi → Christian, vision/training/dashboard data → Delima, docs/visual/laporan → Kalingga, integrasi &
    koordinasi → Naufal); anggota lain yang ikut bekerja di sesi itu boleh dicantumkan sebagai `Co-authored-by:`. Porsi
    Naufal dikurangi karena commit awal sudah banyak atas namanya. Tanpa atribusi Claude. History yang sudah di-push tidak
    ditulis ulang.
  - Email: Naufal `naufalfahrozi01@gmail.com`, Delima `delimasitompul514@gmail.com`, Kalingga `kalingga221@gmail.com`,
    Christian `christianmba01@gmail.com` (harus terdaftar di akun GitHub masing-masing agar nama muncul).
- Tag `stage2-submission` pada commit yang dikumpulkan.

---

## 11. Hal yang masih terbuka

- Nilai ambang eskalasi dan timeout fail-safe (`firmware/src/config.h`: warn 3 s, alarm 8 s, jendela buka 5 s; fail-safe dinaikkan 5 → 8 s setelah uji video karena jeda broker publik memicu FAULT palsu). Terbukti di rakitan fisik saat uji zona 10 Des: WARNING 3,0–3,2 s, ALARM 8,0–8,1 s
- Kelemahan mode zona dari uji 10 Des (belum diubah, ide saja): area `KOSONG` sesaat langsung mengakhiri pelanggaran
  (29 dari 43 `cleared`); usul ESP32 menunggu ±2 s. `TANPA_APD` langsung alarm tanpa ambang; usul tahan ±1 s
- Resolusi inferensi: gerbang (kamera dekat) 640, zona/CCTV jauh 1280 (uji V8). Ambang final: person 0,4, helm 0,3, rompi 0,4
  (uji V9); bisa disesuaikan saat uji webcam
- Pemetaan GPIO sudah final dan direview Christian (`docs/design.md` bagian 3: input kiri, output kanan)
- Proyek wokwi.com sudah dibuat dan disimpan (Public, akun naufalfahrozi; Unlisted hanya untuk paket berbayar):
  https://wokwi.com/projects/479194485722835969 — isi = `firmware/export_wokwi_web.py` (sketch, diagram, config.h,
  ca_cert.h, 5 library). Setiap firmware berubah, perbarui juga proyek ini (sketch.ino ditempel manual via Ctrl+V).

---

## 12. Urutan kerja

Kerjakan dalam irisan tipis. Setiap irisan: kerjakan → uji → catat di `docs/testing-log.md` → commit → push.

0. **Setup & uji kelayakan:** struktur repo, `.gitignore`, `.env.example`, README awal. Jalankan sketch ESP32 + LED + tombol lewat `wokwi-cli` dan pastikan log serial terbaca.
1. **Rancangan dasar:** komponen + alasan, GPIO, block diagram, state machine, format MQTT di `docs/design.md`.
2. **Irisan 1 – Gerbang tanpa YOLO:** ESP32 di Wokwi, tombol sebagai hasil deteksi, servo, LED, buzzer, OLED, log Serial.
3. **Irisan 2 – MQTT:** koneksi ESP32 ↔ broker HiveMQ (TLS 8883), topic/payload final, uji dengan publisher Python sederhana.
4. **Irisan 3 – Vision:** inferensi YOLO + aturan kepatuhan, publish ke MQTT.
5. **Irisan 4 – Dashboard:** paho-mqtt + Plotly (status terkini, pelanggaran per waktu, compliance rate).
6. **Irisan 5 – Monitoring:** tracking, eskalasi durasi, fail-safe heartbeat.
7. **Finalisasi:** proyek wokwi.com, laporan .docx (Bahasa Indonesia), video demo .mp4, screenshot, tag `stage2-submission`.

Training model berjalan paralel sejak langkah 0 (lihat 5.3).

### 12.1 Jadwal (deadline Jumat 30 Okt 2026, 24:00 WITA)

| Waktu (WITA) | Target |
|---|---|
| Kamis pagi | Langkah 0: setup repo, uji Wokwi CLI. Unduh SH17, ukur 1 epoch, **mulai training di background** |
| Kamis siang–malam | Langkah 1–3: rancangan dasar, irisan 1 (gerbang tanpa YOLO), irisan 2 (MQTT). Pipeline vision dirintis dengan bobot COCO. Logo dan diagram mulai dibuat |
| Jumat pagi | Model final dipilih. Irisan 3 (vision) dan irisan 4 (dashboard) |
| Jumat siang | Irisan 5 (monitoring, fail-safe). Pengujian T1–T6. Proyek wokwi.com dipublikasikan |
| **Jumat 16:00** | **Code freeze.** Rekam video demo, ambil screenshot |
| Jumat malam | Laporan .docx final, README, tag `stage2-submission`, **kumpulkan paling lambat 22:00** |

### 12.2 Urutan pemangkasan bila tertinggal
Pangkas dari atas ke bawah, jangan sebaliknya:
1. Eksperimen `yolo26l`/`yolo26x`
2. Penggabungan dataset Construction-PPE dan pelabelan data tim
3. Timer per orang → fallback durasi per frame
4. Skenario T5 dan T6

**Tidak boleh dipangkas:** gerbang end-to-end (vision → MQTT → ESP32 → aktuator), Serial log, MQTT/HiveMQ, dashboard dasar, minimal 3 skenario tes terdokumentasi, link Wokwi, video demo, laporan .docx.

---

## 13. Skenario pengujian minimum

| ID | Kondisi | Hasil yang diharapkan |
|---|---|---|
| T1 | Satu orang, APD lengkap, di gerbang | Palang terbuka, LED hijau, status `GRANTED` terkirim |
| T2 | Satu orang, rompi tidak dipakai | Palang tertutup, buzzer, OLED menampilkan item yang kurang |
| T3 | Server vision mati / heartbeat berhenti | Fail-safe: gerbang terkunci, indikator gangguan |
| T4 | Dua orang, satu tidak patuh | Palang tetap tertutup |
| T5 | Pelanggar masuk ROI saat palang terbuka | Palang menutup, alarm |
| T6 | Zona kerja: pekerja melepas helm makin lama | Abaikan → peringatan → alarm + event dashboard, lalu reset saat patuh |

Catat untuk setiap tes: Test Case, Input/Condition, Expected Result, Actual Result, Status, bukti (screenshot/log/video).

---

## 14. Aturan kerja agent

- Jelaskan keputusan desain secara singkat. Tim harus bisa menjelaskan seluruh kode saat presentasi, jadi hindari solusi yang tidak perlu rumit.
- Rahasia hanya di `.env` (masuk `.gitignore`). Akun Wokwi dan HiveMQ dibuat oleh tim sendiri. Jangan menulis rahasia di kode, commit, log, atau chat.
- Jangan mengklaim angka (FPS, akurasi, jumlah kamera, statistik kecelakaan) yang belum diukur atau tidak bersumber.
- Jangan menambah komponen atau fitur tanpa alasan teknis dan tanpa cek ketersediaan di Wokwi.
- Tanyakan ke tim sebelum mengubah keputusan di bagian 4–7.

---

## 15. Status

- [x] 0. Setup & uji kelayakan Wokwi CLI (2026-10-29: repo, tools, uji Wokwi F0 lulus, uji TLS broker lulus, SH17 siap, training run `sh17-yolo26m` dimulai)
- [x] 1. Rancangan dasar (`docs/design.md`; GPIO final, sudah direview Christian)
- [x] 2. Irisan 1 – Gerbang tanpa YOLO (logic gerbang+zona lulus 8 uji wokwi-cli I1-1..I1-8; rangkaian dirapikan dan dicek visual)
- [x] 3. Irisan 2 – MQTT (TLS + verifikasi CA, e2e via simulator Python: T1–T5 + override 9/9, T6 4/4 di Wokwi; T1–T6 dengan vision asli menunggu irisan 3/5)
- [x] 4. Irisan 3 – Vision (pipeline YOLO + ByteTrack + aturan + MQTT; uji video→ESP32 V1–V5 lulus; model final & ambang per kelas menunggu run 3)
- [x] 5. Irisan 4 – Dashboard (Plotly Dash `dashboard/app.py`; uji D1–D5 lulus dengan 2 ESP32 Wokwi + simulator vision)
- [x] 6. Irisan 5 – Monitoring (timer per orang + pewarisan saat ID berganti, eskalasi zona, fail-safe heartbeat 8 s; T6 nyata dengan video lulus V7)
- Dokumen pendukung: `docs/demo-runbook.md` (panduan uji webcam & video demo), `docs/report-draft.md` (draf 16 bab laporan), `docs/report-sources.md` (data resmi terverifikasi)
- Video demo direkam 2026-10-30 (log event: `docs/assets/demo/events-rekaman.csv`). Hasil uji resmi T1-T6 lulus. Laporan final (format akhir oleh Delima): `docs/SIC8_Stage 2_Montblanc_IRIS Smart PPE Compliance Gate and Monitoring System Using Computer Vision.docx`. Video: https://drive.google.com/file/d/1giYchnkk2TzmtZAvprm3sBxQMqTbNg5-/view?usp=drive_link
- [x] 7. Finalisasi & pengumpulan stage 2 (tag `stage2-submission`; peringkat 2 dari 88)
- Stage 3: [x] firmware rakitan fisik (secrets WiFi, aktuator dari kelas ML, hardware = set stage 2 + elko 16 V di
  jalur 5 V servo; biaya tambahan Rp102.000). Diuji di board 5, 9, dan 10 Des
- Stage 3: [x] sensor tambahan dicabut, cahaya dari kamera (`frame_brightness`) + analisis akurasi vs cahaya
- Stage 3: [x] pipeline classifier sklearn (logger CSV, training+evaluasi, inferensi live, MQTT) · [x] rekam dataset
  tim (2026-12-09, 2 aktor) · [x] latih (LogReg F1 0,79 vs aturan 0,82 di test) · [x] masukkan metrik ke laporan
- Stage 3: [x] uji rakitan fisik S1–S11: 7 lulus, 4 sebagian, 0 gagal (`docs/testing-log.md`); uji zona 10 Des
  dengan data MQTT mentah di `stage3-hardware/uji-zona/`; bukti gerbang 9 Des di `docs/assets/stage3/`
- Stage 3: [x] laporan .docx final (dipegang Naufal + Delima, tidak di-commit; agent tidak mengedit .docx) dan video
  demo (Kalingga): https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing

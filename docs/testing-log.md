# Testing Log — IRIS

Setiap slice (potongan kerja end-to-end) dicatat di sini: Test Case, Input/Condition, Expected Result, Actual Result, Status, Bukti.

Skrip wokwi-cli dari Stage 2 (`firmware/test/run_tests.py`, `mqtt_e2e.py`, `vision_e2e.py`, `*.test.yaml`) sudah dihapus
karena tugasnya digantikan `firmware/test/host/run_host.py`. Salinannya ada di commit `07177b7`.

## Uji kelayakan (langkah 0)

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| F0 | ESP32 + LED + tombol di Wokwi CLI (2026-10-29) | Scenario `firmware/test/feasibility.test.yaml`: tekan lalu lepas `btn1` (GPIO27, pull-up) | Log `[BOOT]`, lalu `button=PRESSED led=ON`, lalu `button=RELEASED led=OFF`; LED GPIO26 mengikuti tombol | Ketiga log cocok, wokwi-cli v0.29.1 "Scenario completed successfully", exit 0 | Lulus (verifikasi visual rangkaian di editor Wokwi belum) | `docs/assets/step0/feasibility-serial.log` |

F0 memakai sketch langkah 0 (commit `d5879cc`); sketch itu sudah digantikan firmware slice 1.

## Slice 1 — Gerbang & zona tanpa YOLO (mode TEST, wokwi-cli)

Dijalankan dengan `.venv\Scripts\python firmware/test/run_tests.py` (wokwi-cli v0.29.1, 2026-10-29). Hasil deteksi
disimulasikan tombol `PERSON/HELMET/VEST`. Ini menguji **logic ESP32**, belum pipeline vision/MQTT.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| I1-1 | Gerbang: T2 (logic) | person=1, helmet=0, vest=0 | `IDLE -> DENIED`, missing helmet+vest, palang tertutup, OLED "DITOLAK" | Sesuai; event `denied`; OLED "Kurang: HELM + ROMPI" | Lulus | `docs/assets/irisan1/gate-serial.log`, `oled-gate-denied.png` |
| I1-2 | Gerbang: reset supervisor | `RESET` saat DENIED | Buzzer di-mute, palang tetap tertutup | `reset -> alarm acknowledged`, state tetap DENIED | Lulus | `gate-serial.log` |
| I1-3 | Gerbang: T1 (logic) | helmet=1, vest=1 | `DENIED -> GRANTED`, servo 90°, LED hijau (GPIO25=1) | Sesuai; `expect-pin esp:25 == 1` lulus | Lulus | `gate-serial.log`, `oled-gate-granted.png` |
| I1-4 | Gerbang: T5 (logic) | Rompi dilepas saat palang terbuka | `GRANTED -> DENIED`, servo 0°, LED merah (GPIO27=1) | Sesuai | Lulus | `gate-serial.log` |
| I1-5 | Gerbang: durasi buka terbatas | Tetap patuh setelah izin | Palang menutup setelah `OPEN_WINDOW_MS` (5 s), buka lagi setelah `GATE_REARM_MS` (2 s) | `GRANTED -> IDLE -> GRANTED` | Lulus | `gate-serial.log` |
| I1-6 | Zona: pelanggaran singkat | Helm dilepas ±1,5 s lalu dipakai | Diabaikan, tetap NORMAL | Tidak ada WARNING | Lulus | `zone-serial.log` |
| I1-7 | Zona: T6 (logic) | Helm dilepas terus | NORMAL → WARNING (3 s, LED kuning) → ALARM (8 s, LED merah, event) → NORMAL saat patuh | Sesuai; event `warning` 3,0 s, `alarm` 8,0 s, `cleared` | Lulus | `zone-serial.log`, `oled-zone-warning.png`, `oled-zone-alarm.png` |
| I1-8 | Fail-safe tanpa data (bagian T3) | `SOURCE=LIVE`, belum ada data vision | Tetap FAULT, palang tertutup, OLED "OFFLINE" | Status periodik `"state":"FAULT","gate":"closed"` | Lulus | `failsafe-serial.log`, `oled-gate-fault.png` |

Verifikasi visual (2026-10-29): rangkaian dibuka di editor wokwi.com. Versi pertama terhubung benar tapi semrawut;
layout dirapikan (input kiri, output kanan, label `wokwi-text`, bus GND) dan pin dipetakan ulang (GPIO v2,
`docs/design.md` bagian 3). Bukti: `docs/assets/irisan1/wokwi-circuit-first-look.jpg` (sebelum) dan
`docs/assets/irisan1/wokwi-circuit.png` (sesudah). Setelah pemetaan ulang, I1-1..I1-8 diulang dan **lulus**
(LED dicek di GPIO 18/17/16). T3 penuh diuji di slice 2.

## Slice 2 — End-to-end MQTT (ESP32 LIVE ↔ broker.hivemq.com:8883 TLS ↔ Python)

Dijalankan dengan `.venv\Scripts\python firmware/test/mqtt_e2e.py gate|zone` (2026-10-29). Python berperan sebagai
server vision (heartbeat 1 Hz, detection 2 Hz) **tanpa kamera/YOLO**; ESP32 berjalan di Wokwi mode LIVE dan status
balasannya dibaca kembali dari broker. Latency = publish detection → status ESP32 diterima kembali (dua kali lewat broker).

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Latency | Status |
|---|---|---|---|---|---|---|
| T1 | Satu orang, APD lengkap | detection 1 orang helmet+vest | GRANTED, palang terbuka, status terkirim | `state=GRANTED gate=open` | 0,78 s | Lulus |
| T2 | Rompi tidak dipakai | 1 orang `vest=false` | DENIED, missing `[vest]` | `state=DENIED missing=['vest']` | 0,86 s | Lulus |
| T3 | Server vision mati | heartbeat & detection dihentikan | FAULT, gerbang terkunci | `state=FAULT gate=closed` | 8,35 s* | Lulus |
| T3b | Server pulih | heartbeat & detection kembali | Keluar FAULT, event `recovered` | `state=IDLE` | 1,09 s | Lulus |
| T4 | Dua orang, satu tidak patuh | orang 2 `helmet=false` | Palang tetap tertutup | `state=DENIED persons=2` | 1,12 s | Lulus |
| T5 | Pelanggar masuk saat palang terbuka | GRANTED lalu orang 2 tanpa rompi | Palang menutup + alarm | `GRANTED -> DENIED gate=closed` | 0,84 s | Lulus |
| OV | Override reset dari dashboard | publish `{"cmd":"reset"}` saat DENIED | Buzzer di-mute | log `reset (mqtt) -> alarm acknowledged` | – | Lulus |
| T6a | Zona: helm dilepas | `helmet=false`, `violation_s` dari server | WARNING setelah ≥ 3 s | `state=WARNING` | 4,39 s | Lulus |
| T6b | Zona: helm dilepas lama | `violation_s` terus naik | ALARM setelah ≥ 8 s + event `alarm` | `state=ALARM` | +5,13 s | Lulus |
| T6c | Zona: patuh kembali | `helmet=true` | NORMAL otomatis + event `cleared` | `state=NORMAL` | 1,23 s | Lulus |

\* Batas fail-safe 5 s diukur dalam waktu simulasi; Wokwi berjalan lebih lambat dari real-time saat WiFi/TLS aktif,
sehingga dari sisi Python terukur 8–13 s. Pada hardware nyata belum diukur.

Bukti: `docs/assets/irisan2/e2e-gate.md`, `e2e-zone.md` (tabel + daftar event yang diterima), `e2e-*-serial.log`.

Catatan: satu kali run gate gagal 0/9 karena simulasi Wokwi tidak berjalan (log serial kosong); penyebab tidak terekam
karena output wokwi-cli saat itu tidak disimpan. Harness sekarang menyimpan output wokwi-cli dan berhenti jika simulasi
mati. Run ulang pada firmware yang sama: 9/9 lulus.

Diulang setelah GPIO v2 (rangkaian dirapikan): gate 9/9 dan zone 4/4 tetap lulus (latency 0,9–1,4 s; T3 9,6 s);
`e2e-gate.md`/`e2e-zone.md` berisi hasil run terakhir.

Regresi mode TEST (slice 1) setelah kode jaringan ditambahkan: gate, zone, failsafe **lulus**. Ditemukan bahwa
handshake TLS menahan `loop()` beberapa detik; scenario kini menunggu `[MQTT] connected` sebelum menekan tombol, dan
handshake dibatasi 8 s (lihat `docs/design.md` bagian 5, keterbatasan).

## Slice 4 — Dashboard (Plotly Dash)

Diuji 2026-10-29 dengan dua ESP32 di Wokwi (gate1 & zoneA, mode LIVE) + `vision/sim_publisher.py` sebagai server vision,
lewat broker.hivemq.com. Dashboard: `.venv\Scripts\python dashboard/app.py`.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| D1 | Status node live | 2 node ESP32 publish status | Kartu gate1/zoneA menampilkan state, palang, APD kurang, umur data | gate1 `GRANTED` (palang terbuka), zoneA `NORMAL`, sumber live | Lulus | `docs/assets/irisan4/dashboard-live-top.jpg` |
| D2 | Compliance rate | detection 2 Hz dari simulator | Garis % orang patuh per 30 s + stat tile sesi | Grafik terisi; tile 43–44 % (sesuai skenario demo) | Lulus | `dashboard-compliance-chart.jpg` |
| D3 | Pelanggaran per waktu | event `denied`/`alarm` dari ESP32 | Stacked bar helm/rompi per 30 s | Bar muncul sesuai event | Lulus | `dashboard-live-top.jpg` |
| D4 | Reset alarm dari dashboard | klik **Reset alarm** gate1 | Override `{"cmd":"reset"}` terkirim | Notifikasi "Perintah reset dikirim ke gate1"; penerimaan di ESP32 dibuktikan uji OV slice 2 | Lulus | screenshot sesi, `docs/assets/irisan2/e2e-gate.md` |
| D5 | Server vision berhenti | simulator dihentikan | Indikator "Server vision offline", node zona FAULT, event Gangguan | Sesuai | Lulus | `dashboard-fault-after-sim-stop.jpg` |

Temuan saat uji: (1) tombol di kartu node sempat hilang-muncul tiap refresh sehingga klik bisa terlewat; diperbaiki
dengan merender kerangka kartu sekali dan hanya memperbarui isinya. (2) Satu kali run demo kedua node Wokwi tidak
berjalan (penyebab tidak terekam); run ulang dengan log wokwi-cli disimpan berjalan normal.

## Slice 3 — Pipeline vision (video → YOLO + tracking → aturan → MQTT → ESP32)

Diuji 2026-10-29 dengan bobot sementara (run 2, epoch 10) dan video stok Pexels (lisensi Pexels, tidak di-commit):
`pexels-5423610` (1 pekerja, helm hitam + rompi, tampak belakang) dan `pexels-8965561` (pekerja berhelm tanpa rompi).
ESP32 di Wokwi mode LIVE gate1, lewat broker.hivemq.com. Skrip: `firmware/test/vision_e2e.py`.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| V1 | Aturan kepatuhan (unit) | Bounding box buatan: APD lengkap, rompi hilang, helm di tangan, helm milik orang lain, ROI, kedip 35 FPS | Sesuai aturan; status tidak berkedip | 7/7 lulus | Lulus | `vision/test_compliance.py` |
| V2 | Pekerja patuh (T1 dengan video) | Video 5423610 | Akhirnya GRANTED dan stabil | Sebelum perbaikan: palang **buka-tutup 6×** (confidence helm hitam 0,16–0,36 berkedip di sekitar threshold). Setelah voting berbasis waktu 1 s: DENIED sekali di awal, lalu GRANTED stabil | Lulus setelah perbaikan | `docs/assets/irisan3/vision-e2e-gate-serial.log` |
| V3 | Rompi tidak dipakai (T2 dengan video) | Video 8965561 | DENIED, missing=vest | DENIED stabil, missing=vest | Lulus | idem |
| V4 | Vision berhenti (T3) | Proses vision selesai | FAULT, gerbang terkunci | `DENIED -> FAULT` ±5 s setelah video habis | Lulus | idem |
| V5 | Kecepatan | 1080p, RTX 4050 berbagi GPU dengan training | Real-time | 33–40 FPS (diukur pipeline) | Lulus | `vision-e2e-gate-vision.log` |

| V6 | Zona, mekanisme eskalasi (multi-orang) | Video 5434223 (2 pekerja, dekat) dan 11798561 (pekerja kecil di kejauhan), `--imgsz 1280` | NORMAL → WARNING → ALARM, reset saat patuh | Mekanisme benar (WARNING 3 s, ALARM 8 s, `cleared`). Tetapi "pelanggaran" di video ini adalah **deteksi yang meleset** (helm hitam, objek kecil), dan sempat terjadi FAULT palsu sekali (jeda jaringan > 5 s) | Lulus mekanisme; temuan ditindaklanjuti | `vision-e2e-zone-*.log` (run awal) |
| V7 | **T6 zona dengan pelanggaran nyata** | Video 8965561 (pekerja tanpa rompi) diputar 3× (`--loop 3`) | Abaikan < 3 s → WARNING → ALARM + event, lalu FAULT setelah vision berhenti | `NORMAL -> WARNING` (3,0 s) → `ALARM` (8,1 s) → `FAULT` | Lulus | `docs/assets/irisan3/vision-e2e-zone-serial.log` |
| V8 | Resolusi inferensi untuk kamera jauh | Video 11798561 (orang ±60–100 px), imgsz 640 / 960 / 1280 | Pilih resolusi per mode | Helm terdeteksi 9 / 11 / **20**, rompi 2 / 2 / **11**, FPS 34 / 33 / **15,5** (GPU berbagi training) | Keputusan: gerbang 640, zona/CCTV jauh 1280 | output uji |
| V9 | Model final run 3 + threshold per kelas | Video 5423610 (patuh) dan 8965561 (tanpa rompi), threshold helm/rompi 0,3/0,3, 0,4/0,4, 0,3/0,4 | Patuh: tanpa pelanggar; tanpa rompi: pelanggar | 0,3/0,3 dan **0,3/0,4**: sesuai di kedua video; 0,4/0,4: video patuh sempat dihitung pelanggar (helm gelap). Pipeline ±75 FPS (GPU tidak lagi berbagi training) | Lulus; dipakai helm 0,3, rompi 0,4 | `docs/assets/model/metrics.md` |
| V10 | Helm pada close-up (pekerja dekat kamera) | Video 8965561 (kepala ±75% tinggi frame; bounding box helm model run 3 membungkus seluruh kepala) | helmet=True, vest=False | Sebelum perbaikan: **helmet=False** walau helm terdeteksi (conf 0,87), karena pusat bounding box helm jatuh di luar zona kepala (0–35%). Aturan diubah: tepi atas helm harus di 20% teratas bounding box orang. Sesudah: helmet=True, vest=False | Lulus setelah perbaikan | unit test 10/10 (`test_closeup_whole_head_helmet_counts`, `test_helmet_held_at_chest_does_not_count`) |
| V11 | False positive orang sesaat | Video 5423610: benda merah di tepi frame terdeteksi sebagai person (conf 0,31–0,49, < 1 s) | Tidak memengaruhi keputusan gerbang | Sebelum: muncul sebagai pelanggar (#8) di payload. Orang kini baru dihitung setelah track bertahan ≥ 1 s (`MIN_TRACK_AGE_S`; track yang diwariskan saat ID berganti langsung terhitung). Sesudah: tidak muncul lagi. Sisa: helm hitam tampak belakang melawan cahaya sesaat tidak terdeteksi (±3 s video; sama dengan aturan lama: 32 vs 34 pesan) | Lulus; sisa dicatat sebagai keterbatasan | unit test 12/12 |
| V13 | Dashboard pulih setelah koneksi MQTT putus | Socket MQTT dashboard diputus paksa, heartbeat dikirim terus | Data masuk lagi tanpa restart | Sebelum perbaikan: tidak ada heartbeat selama 45 s setelah putus. Sesudah subscribe ulang saat tersambung: heartbeat masuk 2 s setelah putus | Lulus setelah perbaikan | uji `Store` (`dashboard/store.py`) |
| V12 | Regresi semua video + FPS (GPU, charger tercolok) | 4 video uji, imgsz 640 (gerbang) dan 1280 (zona) | Real-time | 78–85 FPS (640), 27–28 FPS (1280) | Lulus | output uji |

Perbaikan dari V6: (1) `FAILSAFE_TIMEOUT_MS` 5 s → **8 s** (`firmware/src/config.h`) karena jeda broker publik memicu
FAULT palsu; (2) state per orang **diwariskan saat ID tracking berganti** (track baru di posisi dekat dalam ≤ 1,5 s)
agar timer pelanggaran tidak reset; unit test 8/8 lulus.

Regresi setelah fail-safe 8 s (2026-10-29 pagi): uji video gerbang diulang (bukti di atas dibuat ulang: DENIED awal → GRANTED → durasi buka 5 s → GRANTED lagi → FAULT; tanpa rompi → DENIED → FAULT) dan mode TEST gate/zone/failsafe lulus (gate sempat gagal sekali karena koneksi API Wokwi terputus, kode 1006; lulus saat diulang).

Temuan: deteksi helm hitam tampak belakang lemah pada bobot sementara (DENIED awal di V2). Ditindaklanjuti dengan run 3
(data helm ×19) dan threshold per kelas yang akan dihitung dari kurva F1 di validation set.

Regresi setelah handshake TLS 30 s + FAULT selama (re)connect MQTT (2026-10-29 siang): build sukses, mode TEST gate dan
zone lulus di wokwi-cli. Uji failsafe tidak selesai karena **kuota menit CI gratis Wokwi bulan ini habis** ("You have used up
your Free plan monthly CI minute quota"); uji berikutnya dilakukan di editor wokwi.com. Di proyek wokwi.com: MQTT tersambung,
switch SOURCE ke LIVE → FAULT, `sim_publisher.py --scenario demo` → GRANTED, DENIED (rompi), DENIED (2 orang, helm), lalu FAULT
setelah heartbeat berhenti; OLED menampilkan "OFFLINE / Gerbang terkunci". Bukti: `docs/assets/irisan2/wokwi-web-e2e.log`.

## Skenario utama (T1–T6)

Uji resmi 2026-10-30 dengan webcam USB, helm, dan rompi asli saat rekaman video demo (`--ignore-vest` tidak dipakai). Tim memakai 1 rompi dan 2 helm: A = helm + rompi, B = helm saja. Hasil T1–T5 dikonfirmasi ketua setelah mengecek video; T6 juga dari log event.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| T1 | Satu orang, APD lengkap, di gerbang | A: helm + rompi, sendirian di depan webcam | Palang terbuka, LED hijau, status `GRANTED` terkirim | Palang terbuka, LED hijau, `GRANTED` | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |
| T2 | Satu orang, rompi tidak dipakai | A melepas rompi | Palang tertutup, buzzer, OLED menampilkan item yang kurang | Palang tertutup, buzzer, OLED "Kurang: ROMPI" | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |
| T3 | Server vision mati / heartbeat berhenti | Server vision dihentikan | Fail-safe: gerbang terkunci, indikator gangguan | `FAULT`: gerbang terkunci, OLED "OFFLINE" | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |
| T4 | Dua orang, satu tidak patuh | A (lengkap) dan B (helm saja) bersama | Palang tetap tertutup | Palang tetap tertutup, `DENIED`, missing=vest | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |
| T5 | Pelanggar masuk ROI saat palang terbuka | B masuk frame saat palang terbuka | Palang menutup, alarm | `GRANTED -> DENIED`, palang menutup, buzzer | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |
| T6 | Zona kerja: pekerja melepas helm makin lama | Zona: A melepas helm lalu memakainya lagi | Abaikan → peringatan → alarm + event dashboard, reset saat patuh | WARNING 3,1 s, ALARM 8,4 s, `cleared` saat patuh | Lulus | Video demo; log `docs/assets/demo/events-rekaman.csv` |

Pemeriksaan ulang menyeluruh (2026-10-29 malam): unit test 12/12, build firmware sukses (flash 93,4%), vision → broker
diverifikasi dengan subscriber (detection + heartbeat), dashboard berjalan, webcam terbaca (1280×720). Temuan environment:
setelah laptop sleep, GPU RTX 4050 hilang dari sistem (status PHANTOM) dan vision diam-diam berjalan di CPU (±7 FPS) →
restart Windows; saat demo laptop harus tercolok charger dan sleep dimatikan. Proyek wokwi.com ternyata masih memakai batas
handshake TLS 8 s (repo: 30 s) → diperbarui dan disimpan; isi sketch, config, diagram, dan library lalu dicocokkan dengan
`firmware/export_wokwi_web.py` (hanya beda komentar/format).

Latihan webcam (2026-10-29 malam, **bukan uji resmi**): webcam USB (`--source 1`, 640×480, ±30 FPS) → vision → broker →
ESP32 wokwi.com → dashboard berjalan end-to-end. Rompi belum tersedia, jadi dipakai flag latihan `--ignore-vest`; helm
asli (2 buah). Teramati: gerbang GRANTED saat semua orang di frame berhelm dan DENIED saat ada yang tanpa helm (palang
buka/tutup), zona NORMAL → WARNING → ALARM untuk orang tanpa helm, dashboard menampilkan status dan compliance rate.
Uji resmi T1–T6 dengan helm + rompi dijadwalkan Jumat siang bersama rekaman video demo.

## Stage 3 — Rakitan fisik dengan classifier (S1–S11)

Semua skenario memakai rakitan fisik (ESP32 DevKit di breadboard), webcam USB, classifier `logistic_regression` hasil
training 9 Desember, serta helm dan rompi sungguhan. Server vision berjalan dengan webcam, ESP32 di mode LIVE, dan
dashboard Streamlit di mode Live. Aktor A = Christian (patuh), aktor B = Kalingga (sengaja melanggar). Uji gerbang dan
fail-safe dilakukan 5 dan 9 Desember 2026, uji zona 10 Desember 2026 pukul 18.03–18.18 WITA, semuanya di area luar
Perpustakaan Universitas Mulawarman, Samarinda. Lokasi dan kameranya sama dengan sesi rekam dataset, jadi hasil ini
membuktikan sistem bekerja di kondisi kami, belum membuktikan model bekerja untuk orang dan tempat lain.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| S1 | Respons model: area kosong | Tidak ada orang di area | `KOSONG`, palang tertutup, OLED "SIAP" | Sesuai (9 Des). LED tidak tertangkap kamera | Lulus | Video demo |
| S2 | Respons model: patuh | A memakai helm + rompi | `PATUH`, palang buka 5 s, LED hijau | `PATUH` 74%, palang buka lalu menutup sendiri, OLED "MASUK" | Lulus | Video demo; `docs/assets/readme/rakitan-respons.webp` |
| S3 | Respons model: tanpa helm | A tanpa helm; diulang dengan helm ditenteng dan topi biasa | `TANPA_HELM` di semua variasi | Helm dipegang: `TANPA_HELM`, ditolak, OLED "Kurang: HELM". Topi biasa belum diuji | Sebagian | Video demo; `docs/assets/stage3/serial-log-gerbang.txt` |
| S4 | Respons model: tanpa rompi | A tanpa rompi; diulang dengan rompi disampirkan | `TANPA_ROMPI` | Rompi dipegang: `TANPA_ROMPI`, ditolak. Rompi disampirkan belum diuji | Sebagian | Video demo |
| S5 | Respons model: tanpa APD | A tanpa helm dan rompi | `TANPA_APD` | `TANPA_APD`, ditolak, OLED "HELM + ROMPI" | Lulus | Video demo; `serial-log-gerbang.txt` |
| S6 | Respons aktuator: patuh jadi melanggar | `PATUH` berubah ke `TANPA_ROMPI` | Palang menutup, LED merah, buzzer, OLED "Kurang: ROMPI" | `GRANTED -> DENIED` dalam 2 s (22.13.08 → 22.13.10) | Lulus | `docs/assets/stage3/events-rekaman-utama.csv` |
| S7 | Gerbang: satu dan dua orang | A sendirian / A + B (B tanpa rompi) / B masuk saat palang terbuka | Buka / tetap tertutup / menutup + alarm | Ketiganya sesuai. B masuk: `DENIED` dalam 1 s (22.18.37 → 22.18.38, 2 orang) | Lulus | `events-rekaman-utama.csv`; video demo |
| S8 | Zona: helm dilepas makin lama | A melepas helm dengan durasi berbeda, lalu memakainya lagi | < 3 s diabaikan, ≥ 3 s LED kuning, ≥ 8 s LED merah + buzzer, `NORMAL` saat patuh | `WARNING` 3,0–3,2 s, `ALARM` 8,0–8,1 s, 10 pelanggaran < 3 s diabaikan | Lulus | `stage3-hardware/uji-zona/` |
| S9 | Perubahan cahaya | Lampu sebagian dimatikan | Angka cahaya turun, akurasi di kondisi redup tercatat | Sesi rekam 9 Des: cahaya ±0,58 → ±0,10; akurasi redup 0,731 (sedang 0,903). Belum diuji live | Sebagian | `docs/assets/classifier/metrics.md` |
| S10 | Dashboard | Mode Live, lalu internet diputus dan pindah ke Simulasi | Data real-time; Simulasi tetap jalan | Live ±11 menit (9 Des) dan ±15 menit (10 Des); Simulasi jalan. Putus internet belum diuji | Sebagian | Video demo |
| S11 | Fail-safe | Server vision dihentikan (Ctrl+C), lalu dinyalakan lagi | ≤ 8 s `FAULT`, palang terkunci, OLED "OFFLINE", pulih sendiri | `FAULT` ±8 s, OLED "OFFLINE", pulih sendiri; juga pulih saat ESP32 sempat putus ±20 s di uji zona. LED kuning tidak jelas di rekaman | Lulus | `events-rekaman-utama.csv` (`fault`, `recovered`); `rakitan-respons.webp` |

Ringkasnya 7 lulus penuh, 4 sebagian (variasi yang belum sempat diuji), dan tidak ada yang gagal.

**Uji mode zona (S8), angka lengkap.** Skrip, data MQTT mentah (5.107 pesan), dan ringkasannya ada di
`stage3-hardware/uji-zona/`. FPS server vision rata-rata 21,2 (median 19,8) dengan classifier, OBS, dan dashboard di
laptop yang sama. Waktu dari pesan server sampai status ESP32 terbaca lagi median 423 ms (p90 592 ms, terlama 1,27 s),
sudah termasuk bolak-balik lewat broker publik. Pesan `detection` ±4,3 per detik. Dua kelemahan dicatat: 29 dari 43
event `cleared` terjadi karena orang sesaat tidak terdeteksi (`KOSONG`), dan alarm `TANPA_APD` tanpa threshold durasi (16 dari 21
selesai dalam 2 s). Firmware belum diubah untuk keduanya.

**Log event selama syuting (9 Des 22.12–22.23 WITA).** 88 event gerbang: 44 `granted`, 41 `denied`, 1 `fault`, 2
`recovered` (`docs/assets/stage3/`). Event tidak membawa ground truth, jadi angka ini membuktikan pipeline kamera → model
→ MQTT → ESP32 → dashboard berjalan terus, bukan akurasi model. Akurasi classifier: `docs/assets/classifier/metrics.md`
(Logistic Regression F1 macro 0,790, aturan Stage 2 0,822 di test set yang sama).

Temuan saat merakit dan menguji (5–10 Desember):

- ESP32 gagal masuk hotspot HP karena hotspot di 5 GHz dengan WPA3. Setelah dipindah ke 2,4 GHz WPA2, WiFi dan MQTT
  langsung tersambung.
- OLED sama sekali tidak merespons. Penyebabnya satu kabel jumper rusak; setelah diganti, OLED langsung jalan (5 Des).
- Servo SG90 mendapat 5 V dari pin `VIN`, dengan elko 16 V di rail 5 V dekat servo. Selama uji 5 dan 9 Des, servo
  bergerak tanpa membuat ESP32 restart.
- Begitu HP disambungkan sebagai kamera kedua untuk merekam rangkaian, nomor webcam bergeser (webcam USB jadi indeks 2).

## Stage 4 — Uji di laptop, sebelum ke board (23 Des)

Semua hasil di bagian ini didapat **tanpa board**: source firmware yang sama dikompilasi g++ dengan mock Arduino dan
jam simulasi (`firmware/test/host/`). TLS, WiFi, timing real-time, dan perangkat fisik belum terbukti. Pembandingnya
firmware Stage 3 (commit `a82e9d9`).

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| H1 | Pecah `main.cpp` jadi modul | 8 skenario tetap + 300 skenario acak (kelas, tombol, jumper, WiFi/broker/heartbeat putus) | Log Serial, payload MQTT, pin, servo, dan OLED sama persis dengan versi lama | 134.767 baris trace dan 5.942 perpindahan state sama persis; tiga threshold yang sengaja digeser sedikit semuanya ketahuan | Lulus di laptop, **belum diuji di board** | `run_host.py --base a82e9d9` pada commit `5520bc5` |
| H2 | Data invalid, firmware lama | 32 jenis pesan `detection` malformed atau tidak masuk akal, 5 kali per detik selama 10 detik, di gerbang dan zona | Gerbang tidak terbuka, alarm tidak padam, node masuk FAULT | 14 dari 32 lulus. **8 jenis pesan membuka palang**, misalnya `{"person_count":1}` tanpa prediksi | Gagal, ditemukan bug | `run_host.py --rev a82e9d9` |
| H3 | Data invalid, firmware baru | Sama dengan H2 | Sama dengan H2 | 32 dari 32 lulus; jalur pesan valid tetap identik dengan versi lama | Lulus di laptop, **belum diuji di board** | `run_host.py` |
| H4 | Alarm zona berkedip | Replay pesan asli uji zona 10 Desember (`mqtt-20261210-1802.jsonl`), detik 82–857 saat board online | Alarm tidak menyala atau padam karena deteksi berkedip | Lihat tabel di bawah | Lulus di laptop, **belum diuji di board** | `replay_zone.py` |
| H5 | LED saat gerbang terkunci karena broker putus | Gerbang terbuka, lalu broker putus | LED hijau padam begitu gerbang terkunci | Firmware lama: LED hijau tetap menyala selama ESP32 mencoba menyambung lagi. Firmware baru: langsung padam (3 dari 3 pemeriksaan LED) | Lulus di laptop, **belum diuji di board** | `run_host.py` |
| H6 | Pindah broker | Broker lokal ada, tidak ada, atau mati di tengah; internet mati atau putus di tengah; dua-duanya mati | Broker lokal didahulukan, pindah ke publik kalau gagal, terkunci kalau dua-duanya mati | 6 dari 6 | Lulus di laptop, **belum diuji di board** | `run_host.py` |
| H7 | Bridge broker lokal | 10 pesan per topic dari tiap sisi, lewat Mosquitto di laptop dan broker publik sungguhan | Semua topic keluar; dari broker publik hanya `status` dan `event` yang masuk; tidak ada pesan berputar | Keluar 10/10 di lima topic. Masuk: `status` dan `event` 10/10; `detection`, `override`, `explain` 0/10. Tidak ada pesan ganda | Lulus | `broker/local_broker.py` |
| H8 | Akses broker lokal | Tanpa login, password salah, dan client yang tidak mengenal sertifikatnya | Semua ditolak | Semua ditolak | Lulus | `mosquitto_pub`, `curl` |
| H9 | Data invalid lewat broker sungguhan | 8 pesan malformed dikirim ke ESP32 virtual (firmware versi laptop yang tersambung ke broker publik) | Gerbang tetap tertutup | 8 dari 8 | Lulus di laptop, **belum diuji di board** | `invalid_board.py --virtual` |

**Temuan dari review kode ulang (23 Des).** Kode dibaca ulang dari nol oleh reviewer yang tidak ikut menulisnya. Tiap
temuan dibuat tesnya dulu, dipastikan gagal di versi lama, baru diperbaiki.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| H10 | Palang setelah data berhenti | Hotspot mati, server vision mati, broker putus sesaat atau seterusnya, pindah broker. Semua gerakan servo diperiksa, bukan hanya keadaan akhir | Palang tidak terbuka lagi sebelum ada data baru | Firmware Stage 3: 0 dari 5, palang terbuka lagi 1–6 detik setelah data terakhir, tergantung kapan datanya berhenti. Sesudah diperbaiki: 6 dari 6 | Lulus di laptop, **belum diuji di board** | `run_host.py`, bandingkan `--rev a82e9d9` |
| H11 | Sama, 150 skenario acak | Jaringan putus-putus, tombol, dan jumper acak | Tiap palang terbuka, broker tersambung dan datanya paling tua 2 detik | Firmware Stage 3: terbuka 745 kali, salah di 40 skenario. Sesudah: terbuka 691 kali, semuanya dari data fresh | Lulus di laptop, **belum diuji di board** | `run_host.py`, bandingkan `--rev a82e9d9` |
| H12 | Gerbang selama data mengalir | 302 skenario tanpa putus | Sama persis dengan firmware Stage 3 | 92.529 baris trace dan 5.495 perpindahan state sama persis | Lulus di laptop | `run_host.py --base a82e9d9 --gate-only --no-leds --steady` |
| H13 | Alarm yang di-mute lewat `RESET` | Pelanggar baru datang selama alarm lama masih ditahan | Buzzer berbunyi lagi untuk pelanggaran baru, tetap diam untuk yang sudah di-mute | Sebelum: buzzer diam di 3 dari 7 kasus (bug dari penahan alarm Stage 4). Sesudah: 7 dari 7 | Lulus di laptop, **belum diuji di board** | `run_host.py` |
| H14 | Bridge saat internet mati | Broker publik mati dan DNS lookup-nya menggantung 3 detik tiap percobaan | Pesan lokal tidak ikut tertahan | Bridge lama (bawaan Mosquitto): pesan lokal tertahan sampai 2,6 detik saat DNS lookup memakan 2,8 detik. Bridge baru: 100 pesan, tidak ada yang telat lebih dari 1 ms | Lulus di laptop | `broker/test_bridge.py` (9 dari 9) |
| H15 | Bridge baru lewat broker publik sungguhan | 10 pesan per topic dari tiap sisi | Sama dengan H7, dan node yang aktif di lokal tidak bisa ditimpa dari publik | Keluar 10/10 di lima topic. Masuk: `status` dan `event` 10/10; `detection`, `override`, `explain` 0/10; `status` node lokal 0/10. Tidak ada pesan ganda | Lulus | prefix uji acak |

Trace H10 juga ada di log board asli Stage 3 (`docs/assets/stage3/events-2026-12-09.csv`, 9 Desember): `granted` pukul
22:20:47, lalu `fault` pukul 22:20:53. `FAULT` muncul 8 detik setelah data terakhir, jadi datanya berhenti sekitar
22:20:45 dan izin itu keluar kira-kira 2 detik sesudahnya. Catatan waktunya hanya teliti sampai detik, jadi ini cocok
dengan bug-nya, belum bukti mutlak.

Hasil H4. Replay firmware lama menghasilkan angka yang sama dengan yang dikirim board waktu direkam, jadi cara
ujinya bisa dipercaya untuk rekaman ini. Batasnya: orang di rekaman bereaksi terhadap alarm versi lama.

| | Board saat direkam | Replay firmware lama | Replay firmware baru |
|---|---|---|---|
| Event `warning` | 20 | 20 | 13 |
| Event `alarm` | 32 | 32 | 12 |
| Episode peringatan/alarm | 38 | 38 | 15 |
| Episode yang padam dalam 2 detik | 21 | 21 | 2 |
| Menyala lagi dalam 3 detik setelah padam | 21 | 20 | 1 |
| Total detik peringatan/alarm | 183 | 183 | 196 |

**Ukuran firmware** (env `esp32dev`, dari output `pio run`):

| Versi | Flash | Terhadap 1.310.720 byte | RAM statis |
|---|---|---|---|
| Stage 3, satu file | 1.228.825 byte | 93,8% | 50.140 byte |
| Dipecah jadi modul | 1.230.093 byte | 93,8% | 50.164 byte |
| Ditambah opsi hemat | 1.197.021 byte | 91,3% | 50.164 byte |

Yang berkurang berasal dari teks error mbedTLS, dukungan exception C++, angka 64-bit di ArduinoJson, dan logo Adafruit.
Partisi flash tidak berubah di tabel ini.

Dengan partisi `min_spiffs.csv`, ruang firmware naik dari 1.310.720 menjadi 1.966.080 byte. Itu memperbesar wadahnya,
bukan menghemat kode, jadi dicatat terpisah:

| Versi dengan partisi baru | Flash | Terhadap 1.966.080 byte | RAM statis |
|---|---|---|---|
| Ditambah validasi data, alarm zona, dan LED lebih dulu | 1.199.765 byte | 61,0% | 50.164 byte |
| Ditambah broker lokal dan mDNS | 1.236.529 byte | 62,9% | 52.276 byte |
| Ditambah perbaikan H10–H13, versi yang akan di-flash ke board | 1.236.845 byte | 62,9% | 52.284 byte |

Tanpa `local_broker.h`, seperti di CI, hasilnya 1.200.341 byte. Versi platform dan paket Arduino dikunci sejak 23 Desember.
Sebelum itu CI memakai versi yang lebih baru dari laptop, jadi ukurannya berbeda.

**Umur frame kamera** (`vision/bench_camera.py`, webcam virtual 30 FPS, GPU RTX 4050). Umur frame = jarak dari frame
keluar kamera sampai YOLO dan tracking selesai. FPS tidak berubah, sekitar 30.

| | Median | p90 |
|---|---|---|
| Cara baca lama | 38 ms | 51 ms |
| Cara baca baru (`vision/camera.py`) | 19 ms | 21 ms |

**Berapa kamera untuk satu laptop** (RTX 4050 Laptop, YOLO26m dan classifier asli, satu proses `run_vision.py` per
kamera). Kameranya virtual: video 640x480 30 FPS diputar secepat webcam. Tanpa MQTT, window, dan dashboard. Umur gambar
= dari gambar keluar kamera sampai keputusan jadi. Durasi pengukuran 25–30 detik.

| Kamera | FPS tiap kamera | Umur gambar, median | p90 | GPU | Suhu tertinggi | RAM laptop tersisa |
|---|---|---|---|---|---|---|
| 1 | 30,0 | 16 ms | 18 ms | 40% | 51 °C | 4,6 GB |
| 2 | 30,0 dan 30,0 | 24–26 ms | 26–27 ms | 66% | 68 °C | 3,2 GB |
| 3 | 30,0; 28,8; 28,1 | 28–57 ms | 34–67 ms | 90% | 74 °C | 2,2 GB |

Empat kamera tidak diuji, karena GPU sudah 90% dan sisa RAM tinggal cukup untuk satu proses lagi. Jadi satu laptop ini
sanggup melayani tiga titik; yang belum dibuktikan adalah tiga webcam sungguhan sekaligus.

**Latency broker, laptop ke laptop** (60 pesan, satu arah). WiFi ke ESP32 tidak termasuk, jadi angka di board pasti
lebih besar.

| Broker | Median | p90 |
|---|---|---|
| Publik (HiveMQ) | 502,5 ms | 837,9 ms |
| Lokal (Mosquitto) | 0,6 ms | 1,4 ms |

**Alat ukur kamera sampai aktuator** (`vision/latency.py`). Jam laptop dan ESP32 berbeda, jadi alat ini menghitung batas
bawah dan atas selisih jam dari pesan bolak-balik, lalu melaporkan latency sebagai rentang. Pada empat data buatan yang
jawabannya diketahui, rentangnya selalu memuat nilai sebenarnya (`vision/test_latency.py`, 4 dari 4). Percobaan dengan
ESP32 virtual lewat broker publik: frame sampai keputusan 22 ms (median), total 202–739 ms. **Itu uji alatnya, bukan
latency sistem; pengukuran di board belum dilakukan.**

## Stage 4 — Classifier: alasan keputusan dan uji per orang (23 Desember 2026)

Tanpa webcam dan ESP32. Uji MQTT memakai prefix terpisah (`sic8-montblanc/s4clf`) dan video uji `pexels-5434223.mp4`.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status | Bukti |
|---|---|---|---|---|---|---|
| C1 | Kontribusi fitur cocok dengan model | Model Stage 3, 3.235 baris dataset | Jumlah kontribusi + intercept = logit (centered); softmax = `predict_proba` | Cocok di semua baris (toleransi 1e-8) | Lulus | `vision/test_explain.py` |
| C2 | Topic `explain` lewat broker | Video 577 frame, node `gate1`, 2 orang | ≤ 2 pesan/s, kelas sama dengan `prediction`, payload `detection` tidak berubah | 21 pesan, 1,96 Hz, jeda terpendek 0,501 s, kelas cocok 21/21, maks. 600 byte | Lulus | log uji lokal |
| C3 | `explain` tidak mengganggu vision | Broker putus, state rusak, model non-linear, mode aturan | Loop tetap jalan, tidak ada pesan | Sesuai; overhead 0,06 ms per pesan | Lulus | `vision/test_explain.py` |
| C4 | Perilaku default `train_classifier.py` | Versi lama vs baru, output ke folder sementara | Angka sama persis | `metrics.json` (selain jam), CSV bersih, koefisien model, dan semua grafik identik | Lulus | dibandingkan per byte |
| C5 | Uji per orang | `--holdout-person`, `--leave-one-out person` | Menolak kalau orangnya tidak jelas; tidak ada orang yang sama di training set dan test set | Sesuai (data sintetis); data asli jalan dengan 15 dari 28 segmen | Lulus | `training/test_person_split.py` |

Belum diuji: topic `explain` dengan webcam, dua orang asli, dan dashboard yang membacanya; tombol `p` dan `--persons` saat
rekaman sungguhan (baru diuji lewat `vision/test_features.py`).

## Stage 4 — Dashboard baru (B1–B11)

> Bagian ini menguji dashboard 23 Desember. Pada 25 Desember layarnya diganti lagi; ujinya di bagian D1–D10 di bawah.

Diuji 23 Desember 2026 di laptop, **dengan data simulasi**: tanpa ESP32 dan webcam. Hanya B10 yang memakai
model asli, dari file video. MQTT memakai prefix terpisah `sic8-montblanc/s4dash`. Uji dengan rakitan fisik dan kamera asli belum dilakukan.

| ID | Test Case | Input/Condition | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| B1 | Semua keadaan satu layar | Simulasi: gerbang menunggu, terbuka, ditolak, dua orang, server hilang; zona aman, peringatan, alarm; tanpa data; di 1920x1080 dan 1280x720 | Tanpa scroll, tidak ada teks bertabrakan atau terpotong | Sesuai, diperiksa dari screenshot | Lulus (simulasi) |
| B2 | Logika tampilan dan rekap | `dashboard/test_view.py` | Semua lulus | 18/18 | Lulus |
| B3 | Alur lewat broker | ESP32 dan server vision virtual mengirim `status`, `detection`, `explain`, `event`, `heartbeat` | Tampil di mode Live dan ditandai SIMULASI | Sesuai | Lulus (simulasi) |
| B4 | Reset alarm | Tombol ditekan saat zona ALARM | `override` `{"cmd":"reset"}` diterima di broker | Diterima 1 kali | Lulus (simulasi) |
| B5 | Preview kamera | Frame sintetis di port 8765 dan 8766; `vision/test_preview_server.py` | Tampil di kedua halaman, tertutup dari IP lain, port dan thread lepas setelah ditutup | Tampil; 10/10 tes; koneksi ke IP LAN laptop ditolak | Lulus (frame sintetis) |
| B6 | Rekap K3 dari log asli | Salinan `events.csv` Stage 2–3 (1.668 baris), rentang 30 hari | Sama dengan hitungan terpisah langsung dari CSV | 660 pelanggaran, puncak pukul 21 (380); cocok | Lulus |
| B7 | Server Streamlit mati | Proses dihentikan saat halaman terbuka | Halaman tidak tampak seperti data live | Tertutup "Tampilan berhenti diperbarui" | Lulus |
| B8 | Tahan lama | Dua browser terbuka ±4 menit, pindah halaman | Tidak ada exception aplikasi | Tidak ada exception dari aplikasi di log Streamlit maupun halaman. Dua server lain mencatat `ConnectionResetError` dari asyncio Windows saat browser uji ditutup paksa; server tetap jalan | Lulus (simulasi) |
| B9 | Tes vision lama | `test_compliance.py`, `test_features.py` | Tetap lulus | 12/12 dan 9/9 | Lulus |
| B10 | `run_vision.py` dengan dan tanpa `--preview-port` | Video 480 frame, YOLO26m + classifier, tanpa MQTT | Preview berisi frame beranotasi; selesai normal dan port lepas | 40 frame diterima (±52 FPS terbaca di gambar); port bebas setelah selesai | Lulus (video) |
| B11 | Klik tombol halaman (25 Des) | Klik mouse otomatis di Edge, 1920x1080 dan 1366x768, Streamlit 1.68.0 | Setiap tombol halaman dan tombol panel kiri bisa diklik | Awalnya gagal: wrapper header Streamlit yang tidak terlihat menangkap semua klik. Diperbaiki di `app.css`, lalu 5 dari 5 tombol halaman dan panel kiri bisa diklik | Lulus setelah diperbaiki (simulasi) |

Yang ditemukan dan diperbaiki saat menguji: preview di port kedua bisa tidak pernah muncul karena jeda retry lebih
lama dari umur frame; dua dashboard yang terbuka bersamaan menulis event yang sama dua kali ke `events.csv`, jadi rekap
sekarang membuang baris yang persis sama (22 baris di log lama).

## Stage 4 — Pipeline gabungan tanpa internet (23 Desember 2026)

Semua bagian baru dijalankan bersama: `run_vision.py` dengan YOLO dan classifier asli dari file video, broker lokal
tanpa bridge, ESP32 virtual, dan dashboard. Webcam dan board fisik belum ikut.

| ID | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| G1 | Pipeline penuh lewat broker lokal, tanpa broker publik | Prediksi, `explain`, status ESP32, dan preview tampil di satu layar | Sesuai; vision ±50 FPS; ESP32 virtual menolak saat ada orang tanpa helm | Lulus di laptop, **belum diuji di board** |
| G2 | Dashboard memakai broker lokal | Tersambung dengan sertifikat dan login broker lokal | Dari pembacaan kode, dashboard belum memuat sertifikat broker lokal. Sekarang memakai setting yang sama dengan vision | Lulus setelah diperbaiki |
| G3 | Probabilitas model berbalik, keputusan masih ditahan voting 1 detik | Layar tidak tampak bertentangan | Awalnya tertulis "Tanpa helm, yakin 41%" padahal patuh 55%. Sekarang tertulis "Mulai berubah ke patuh 55%" | Lulus setelah diperbaiki |
| G4 | Dashboard dari perangkat lain di WiFi | Tidak bisa dibuka, karena ada tombol Reset alarm tanpa login | Awalnya terbuka ke jaringan. Sekarang hanya listen di 127.0.0.1 | Lulus setelah diperbaiki |
| G5 | Jalan terus 1 jam | Tidak ada bagian yang mati, tersendat, atau makin boros memori | Lihat di bawah | Lulus di laptop, **belum diuji di board** |

**G5, uji 1 jam** (23 Desember 2026, 03.44–04.45 WITA, commit `e91d46c`). Webcam virtual (video 640x480 30 FPS), YOLO dan
classifier asli, broker lokal tanpa bridge, ESP32 virtual mode gerbang, dan satu halaman dashboard terbuka. Mulai menit
ke-48 browser Zen juga dipakai memutar musik.

| Yang diukur | Hasil |
|---|---|
| FPS | rata-rata 30,00; menit terendah 29,83 (108.590 frame) |
| Umur gambar | median 17,6 ms; p90 19,4 ms; p99 27,6 ms; paling lama 294 ms |
| Jeda antar-keputusan di atas 0,1 detik | 2 kali berurutan di menit ke-43, paling lama 0,31 detik; sebabnya belum diketahui |
| Status ESP32 virtual | 0 `FAULT`; palang terbuka 353 kali, ditolak 333 kali; jeda status paling lama 5 detik, sesuai jadwalnya |
| Exception di halaman dashboard | 0 dari 60 pemeriksaan |
| Private memory, menit 22–61 | vision 2.817 → 2.775 MB, dashboard 600 → 604 MB, broker 2 MB, ESP32 virtual 16 MB |
| GPU | median 40%, suhu 51–61 °C |

Private memory baru dicatat sejak menit ke-22, karena angka sebelumnya ikut turun saat Windows memangkas memori. Uji ini
membuktikan sisi laptop saja: ESP32, WiFi, webcam, dan suhu rakitan belum ikut.

## Stage 4 — Bersih-bersih, perbaikan bug, dan layar pekerja (25 Desember 2026)

Semuanya diuji **di laptop saja**: firmware dikompilasi dengan mock Arduino (`run_host.py`), vision lewat tesnya. Layar
MAX7219 belum dibeli, jadi yang diuji adalah bit yang keluar dari tiga pinnya. Belum ada yang diuji di board.

| ID | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| J1 | Antrean pesan lama datang setelah jaringan tersendat | Palang tidak terbuka dari data lama; orang yang masih menunggu tetap dibukakan | 11 dari 11 | Lulus di laptop |
| J2 | Review ulang J1: pelanggaran tetap ditolak selama ditahan, dua pesan lama berjarak 2 detik, pindah `ROLE` | Palang tidak terbuka, `DENIED` tidak ikut tertahan | 4 dari 4; keempatnya ditemukan reviewer di versi pertama perbaikan J1 | Lulus di laptop |
| J3 | Orang yang baru terlihat (`pending`) dan orang yang hilang sekejap | Palang menunggu orang yang belum dinilai, dan tidak menutup karena deteksi hilang 0,8 detik | 7 dari 7 | Lulus di laptop |
| J4 | Firmware rakitan fisik: kata di layar pekerja, pin yang dilepas, tanpa mode tombol | Kata sesuai state; D33 yang lepas tidak berpengaruh | 8 dari 8 | Lulus di laptop |
| J5 | Selama data mengalir, dengan `GATE_EMPTY_HOLD_MS` = 0 | Sama persis dengan firmware Stage 3 | 282 skenario sama persis | Lulus di laptop |
| J6 | 150 skenario acak jaringan putus-putus | Palang hanya terbuka dari data fresh | Terbuka 614 kali, semuanya dari data fresh | Lulus di laptop |
| J7 | Helm dan rompi patuh di waktu berbeda | Baru patuh kalau dua-duanya terpakai bersamaan | Sesuai (`test_compliance.py`, 21 dari 21) | Lulus |
| J8 | Gambar kamera freeze, dan dua vision di satu node | Dianggap kamera putus; vision kedua menolak jalan | Sesuai | Lulus |
| J9 | Review gabungan: orang lain menempati tempat orang patuh yang baru pergi, dua orang tanpa APD setelah `RESET`, kedip 0,2 detik setelah `RESET`, `held` di dashboard | Palang menutup, alarm berbunyi sesuai batasnya, dashboard langsung tahu | Sebelum diperbaiki 1 dari 6, sesudahnya 6 dari 6 | Lulus di laptop |
| J10 | Kecepatan vision sebelum dan sesudah semua perubahan | Tidak lebih lambat | Lihat tabel di bawah | Lulus di laptop |
| J11 | Lama palang mau terbuka lagi setelah data berhenti | Ditahan 2–8 detik sesuai rancangan | Lihat tabel di bawah | Lulus di laptop |
| J12 | Dashboard dibuka lewat alamat WiFi laptop, lebar layar 390 px (browser di laptop, belum HP asli) | Terbaca tanpa scroll ke samping, tidak ada Reset alarm; di `localhost` Reset tetap ada | Sesuai | Lulus di laptop |
| J13 | Layar pekerja dengan konektor DIN di kanan, sesuai posisinya di kotak | Huruf tegak | 8 dari 8 (`run_host.py`) | Lulus di laptop |
| J14 | WiFi, broker, atau kamera putus 4 dan 12 detik, lalu kembali | Pulih sendiri tanpa ada yang dinyalakan ulang | 18 dari 18 pulih. Lihat tabel di bawah | Lulus di laptop |
| J15 | Tanpa kamera: `sim_publisher.py` skenario `demo` dan `zone-escalation`, kabel D33 dilepas | Palang naik untuk orang patuh, ditolak untuk yang tidak; zona 3 dan 8 detik; `FAULT` setelah simulator berhenti | Sesuai di kedua mode | Lulus di laptop |

**J10.** Webcam virtual 640×480 30 FPS, broker lokal, ESP32 virtual, 45 detik per putaran, urutannya lama, baru, baru, lama.
"Lama" = commit `07177b7`, "baru" = `f365445`.

| Ukuran | Lama | Baru |
|---|---|---|
| FPS | sekitar 30, mentok di kamera | sekitar 30, mentok di kamera |
| Gambar diambil sampai keputusan jadi, median | 21 dan 21 ms | 20 dan 21 ms |
| p90 | 33 dan 39 ms | 30 dan 35 ms |

Karena kameranya yang jadi bottleneck, tidak ada bagian program yang perlu dipercepat.

**J11.** Diukur lewat broker lokal, satu kali per jeda.

| Data berhenti | Lama: palang terbuka setelah | Baru: palang terbuka setelah |
|---|---|---|
| tidak berhenti | 0,02 detik | 0,02 detik |
| 3 detik | 0,03 detik | 2,03 detik |
| 12 detik | 0,03 detik | 3,23 detik |
| 40 detik | 0,02 detik | 8,07 detik |

Versi baru memang lebih lambat di sini. Itu harga supaya antrean pesan lama tidak membuka palang (J1).

**J14.** Broker Mosquitto di laptop, ESP32 virtual, jam asli, tiga kali per kasus. Selama putus, orang patuh terus dikirim
atau terus berdiri di depan kamera virtual. Untuk kamera, YOLO dan classifier-nya asli.

| Yang putus | Lama putus | Palang naik lagi setelah tersambung |
|---|---|---|
| WiFi ESP32 | 4 detik | 3,4–5,2 detik |
| WiFi ESP32 | 12 detik | 4,3 detik |
| Broker | 4 detik | 5,2–9,9 detik |
| Broker | 12 detik | 8,3 detik |
| Kamera | 4 detik | 2,3 detik |
| Kamera | 12 detik | 3,7–4,0 detik |

Dashboard juga tersambung lagi sendiri setelah broker kembali (6 dari 6). WiFi dan TLS di sini disimulasikan (1,2 dan 0,9 detik), jadi
angka di board pasti berbeda.

Di tiga putaran kamera putus 12 detik, palang masih sempat naik sekali, 1,0 detik setelah gambar terakhir. Itu sesuai
rancangan: izin boleh memakai data yang umurnya sampai 2 detik (`GRANT_FRESH_MS`). Sesudah itu palang tidak naik lagi.

Ukuran `esp32dev` sekarang 1.240.893 byte (63,1% dari 1.966.080), RAM statis 52.308 byte. `esp32cek` 374.043 byte.

**Batas yang diketahui.** Orang kedua yang masuk setelah palang terbuka baru ketahuan sekitar 1 detik kemudian. Kalau
listriknya putus saat palang terbuka, servo kehilangan tenaga dan palang tidak menutup sendiri.

## Stage 4 — Pengaman supaya palang tidak salah terbuka (25 Desember 2026)

Rekaman layar tim dari 9–10 Des dilabeli manual per orang, lalu dibandingkan dengan keputusan live yang terlihat di layar.
Satu kejadian = satu orang dalam satu kondisi. Totalnya 60 kejadian, sekitar 3 orang, 2 tempat, jadi sampelnya kecil.

| Setelah voting 1 detik | APD kurang tapi dianggap patuh | APD lengkap tapi ditahan |
|---|---|---|
| Sebelum | 6 dari 26 kejadian, 18,1 dari 278 detik | 5% waktu |
| Patuh harus bertahan 1 detik, dan helm harus terang | 1 dari 26 kejadian, 0,1 detik | 10% waktu |

- Tiga dari enam kejadian itu, 14,8 dari 18,1 detik, berasal dari rambut gelap yang terbaca sebagai helm.
- Harganya: waktu tunggu p90 orang patuh naik dari 1,2 ke 1,9 detik. Mediannya tetap 1,0 detik.
- Threshold brightness 0,7 dipilih dari rekaman 9 Des, jadi angka gabungan di atas belum sepenuhnya uji terpisah. Di rekaman 10 Des,
  37 dari 37 bounding box rambut dibuang. Di rekaman 30 Okt, 0 dari 555 helm asli ikut terbuang.
- **Belum diuji:** webcam live, board, helm gelap, topi putih, kerudung putih, dan orang di luar tim.

**Tambahan malam 25 Desember: pelanggar yang hilang sekejap.** Di sebuah video stok, satu orang tanpa helm kadang lenyap
dari deteksi selama beberapa frame. Temannya yang patuh lalu dianggap sendirian, sehingga event `granted` muncul dan
disusul `denied` di detik yang sama, 1–3 kali tiap putaran video. Setelah pelanggar ditahan 1 detik (`LOST_HOLD_S`),
video yang sama diputar ±25 detik dan hanya mencatat satu `denied`, tanpa `granted`. Baru diuji dengan satu video dan
ESP32 virtual.

## Stage 4 — Dashboard yang dipakai sekarang (E1–E9, 26 Desember 2026)

Layarnya dirancang ulang setelah versi 25 Desember terasa terlalu penuh. Alur data, perintah, dan hitungannya sama. Diuji di
laptop dengan simulasi dan video stok. **Webcam, board, HP asli, dan layar di luar ruangan belum diuji.**

| ID | Test Case | Hasil | Status |
|---|---|---|---|
| E1 | `dashboard/test_view.py`, `test_recap.py`, `test_api.py` | 45/45, 21/21, 9/9 | Lulus |
| E2 | Tes vision (`compliance`, `features`, `explain`, `latency`, `ppe_models`, `preview_server`) | 24/24, 13/13, 10/10, 9/9, 4/4, 11/11 | Lulus |
| E3 | Semua keadaan di 1900x910, 1366x640, dan lebar 390 dan 360 px, dicek dari screenshot | Awalnya bertabrakan saat empat orang kurang APD, dan font fallback ke Segoe UI. Sekarang tidak ada yang bertabrakan atau overflow ke samping | Lulus setelah diperbaiki (simulasi) |
| E4 | Mode Live: YOLO dan classifier membaca video stok, 6 sampai 8 orang di gambar, broker lokal | Bounding box, nomor, dan daftar orang tampil. Daftar dibatasi dua orang, sisanya dihitung | Lulus setelah diperbaiki (video) |
| E5 | Rekap di mode simulasi | Awalnya putaran otomatis menambah puluhan pelanggaran ke jam sekarang dan ada kejadian "hari ini" yang jamnya belum lewat (salah zona waktu). Data live tidak terpengaruh | Lulus setelah diperbaiki |
| E6 | Jeda status ESP32 virtual dikirim sampai tulisan putusan di browser berubah, 30 kali, tiga kali uji | Median 30 ms, paling lama 47 ms | Lulus (video) |
| E7 | Kecepatan deteksi tanpa dan dengan dashboard terbuka, bergantian, stream 30 FPS, laptop kosong, 30 detik per uji | Tanpa: 28,8, 28,4, 28,1, 28,9 FPS. Dengan: 27,3, 28,5, 28,4 FPS. Frame sampai keputusan median 22 ms tanpa dan 22 sampai 23 ms dengan dashboard. Status ESP32 virtual sampai tampil di layar: median 17 sampai 29 ms, paling lama 45 ms. Satu uji dengan dashboard dibuang karena ada perhitungan lain yang ikut berjalan, lalu pasangannya diulang | Lulus (video, ESP32 virtual) |
| E8 | Penilai yang belum pernah melihat layar ini diminta mencari alasan menolak (model AI, bukan petugas K3) | Lima penilai. Dua yang pertama menolak, terutama karena angka pembanding yang tampak tidak cocok. Setelah diperbaiki, yang ketiga menerima dengan syarat dan yang keempat menolak; keduanya melihat gambar dari sebelum perbaikan berikutnya. Setelah diperbaiki lagi, yang kelima menerima tanpa cacat berat. Sisa temuannya yang berdasar dikerjakan, dan perbaikan terakhir ini tidak dinilai ulang | Perlu diulang dengan orang |
| E9 | Pencarian bug khusus: broker diputus, pesan MQTT malformed, CSV rusak, pindah halaman cepat, dibuka dari perangkat lain | Ditemukan 18 bug, 4 di antaranya berat: broker putus masih tampil hijau sampai 15 detik, satu pesan malformed bisa mematikan layar (dua jalur), dan perangkat lain bisa mengganti sumber data. Semuanya diperbaiki; yang di sisi server diberi tes, yang di sisi browser sebagian dicek langsung | Lulus setelah diperbaiki (simulasi) |

## Stage 4 — Gambar terlalu gelap dan webcam asli (L1–L8, 26 Desember 2026)

Palang sekarang ditahan kalau gambar kamera terlalu gelap, karena kamera bisa tidak melihat orang kedua di samping orang yang
patuh. Batasnya 0,08 (brightness rata-rata gambar, 0 sampai 1) dan bisa dimatikan dengan `--min-light 0`. **Belum diuji di board.**

| ID | Test Case | Hasil | Status |
|---|---|---|---|
| L1 | Dataset Stage 3 (rekaman sendiri) dipilah menurut brightness | Sampai 0,15: 782 baris dari 8 segmen, pelanggar yang terbaca patuh 10,2%, orang patuh yang ditolak 5,0%. Di atas 0,15: 5,1% dan 18,5%. Baris paling gelap 0,093, jadi di bawah itu tim belum punya rekaman sama sekali | Dasar batas |
| L2 | 268 foto publik digelapkan dengan software, lalu dibaca YOLO | Orang yang terbaca: 88,9% di 0,55, 85,2% di 0,15, 77,3% di 0,10, 65,5% di 0,08, 41,1% di 0,06, 24,3% di 0,05. Helm: 81,2%, 61,3%, 44,7%, 29,4% di empat brightness pertama. Gelap buatan tidak sama dengan gelap asli di kamera | Dasar batas |
| L3 | Memilih batas | 0,15 tidak dipakai untuk menahan palang: sesi rekaman 9 Desember berada di 0,09 sampai 0,11 dan sistem masih bekerja di sana, jadi gerbang akan terkunci tanpa perlu. 0,08 dipakai karena di sana orang yang terlewat sudah naik dari 11% ke sekitar 35% dan tidak ada rekaman yang membuktikan sistem aman | Keputusan |
| L4 | `test_features.py`, `test_view.py`, dan `test_behavior.py` untuk kondisi gelap | 14/14, 46/46, dan 9/9 di firmware rakitan fisik | Lulus di laptop |
| L5 | Selama gambar tidak gelap, perilaku firmware dibanding sebelum perubahan ini, dan gerbangnya dibanding Stage 3 | 308 dan 282 skenario sama persis | Lulus di laptop |
| L6 | Video stok digelapkan 5 detik di tengah, dibaca `run_vision.py` | Tanda gelap menyala lalu padam lagi setelah gambar terang | Lulus (video) |
| L7 | Webcam JETE W7 asli, ruangan dalam rumah, tanpa menyimpan gambar | Auto exposure: 15 gambar baru per detik di 640x480, 1280x720, dan 1920x1080. OpenCV lewat MSMF melaporkan 30 karena setiap gambar diberikan dua kali; pembaca kamera IRIS sudah membuang gandanya. Angka 28 FPS di E7 dan D7 berasal dari stream video 30 FPS, jadi **bukan** hasil webcam ini | Perlu lampu lebih terang |
| L8 | Exposure webcam dikunci (`--exposure -5`) di ruangan yang sama | 27 gambar baru per detik, tetapi brightness turun dari 0,42 ke 0,08, tepat di batas gelap. Setting ini menempel di webcam setelah program ditutup, jadi mode otomatis sekarang dipasang ulang setiap kali kamera dibuka | Default tetap otomatis |

Ukuran firmware setelah perubahan ini: `esp32dev` flash 63,2% (1.241.865 B) dan RAM 16,0% (52.316 B); `wokwi` flash 91,9%
(1.205.113 B) dan RAM 15,3% (50.220 B).

## Stage 4 — Memilih kamera dari dashboard (K1–K9, 30 Desember 2026)

Webcam JETE-W7 dan kamera HP (Smart Connect) tercolok bersamaan di laptop RTX 4050. ESP32-nya **virtual** (`virtual_board.py`) dan
brokernya lokal, jadi bagian ini belum menguji rakitan.

| ID | Test Case | Hasil | Status |
|---|---|---|---|
| K1 | Dua kamera dinyalakan dari dashboard: gerbang JETE-W7, zona HP | Siap dalam 6,5–10,8 s. Gerbang 15 FPS, zona 23–26 FPS. GPU 932–946 MiB, 35–37%, 60–69 °C | Lulus |
| K2 | Orang tanpa helm dan rompi di depan kedua kamera | Gerbang terkunci, zona alarm | Lulus |
| K3 | Kamera zona dimatikan selama gerbang jalan | Gerbang tetap 15 FPS. Zona menulis "Kamera mati" | Lulus |
| K4 | Kamera kedua titik ditukar | Kamera lama dilepas dulu, lalu keduanya menyala lagi | Lulus |
| K5 | Memilih kamera yang sedang dipakai titik lain | Ditolak dengan kalimat sebabnya | Lulus |
| K6 | Memilih kamera laptop yang rusak | "Gambarnya terputus" dan tombol Coba lagi. Pindah ke kamera lain setelahnya berhasil | Lulus |
| K7 | Program dashboard dimatikan paksa | Semua proses vision berhenti dalam 5 s | Lulus |
| K8 | Kamera kembar, nama mirip, pindah port, dan nomor bergeser (`vision/test_cameras.py`) | 7/7. Kamera titik lain tidak pernah dibuka | Lulus (kamera virtual) |
| K9 | Proses macet, gagal, dan ganti kamera beruntun (`dashboard/test_inputs.py`) | 7/7 | Lulus (vision virtual) |
| K10 | Tampilan dengan dua kamera menyala: 13 judul papan di layar 1280, 1536, dan 1920; label orang yang bounding box-nya keluar frame; header halaman di lebar HP 390 | Semua judul muat, label selalu di dalam frame, header satu baris. Sebelumnya "Alarm 6 menit 23 detik" dan "Peringatan" terpotong | Lulus setelah diperbaiki |
| K11 | Perintah kamera yang datang hampir bersamaan (review kode, 30 Des) | Tiga tes baru di `dashboard/test_inputs.py` gagal di kode lama dan lulus di kode baru: perintah lama tidak lagi mematikan kamera pilihan terakhir, kamera yang pindah titik selalu dilepas dulu, dan titik yang gagal melepas kameranya. Dengan webcam asli, ganti cepat JETE-W7 → PC Camera → JETE-W7 berakhir di JETE-W7. "Menyala" baru dilaporkan setelah gambar pertama selesai dinilai. Belum ditangani: kamera kembar yang dicolok belakangan lalu kamera pertamanya dicabut | Lulus |
| K12 | Highlight di daftar kamera meloncat sendiri (rekaman layar 30 Des) | Penyebabnya dropdown bawaan browser yang digambar ulang. Diganti daftar di dalam halaman: highlight diam 11 detik selama data terus masuk, dan memilih lewat klik mematikan lalu menyalakan kamera zona. Diuji di Chrome 152 | Lulus |

Belum diuji: kabel kamera dicabut sungguhan selama jalan, dua kamera kembar yang asli, dan rakitan asli.

## Stage 4 — Dashboard 25 Desember (D1–D10)

> Layarnya sudah diganti; lihat E1–E9 di atas. Bagian ini disimpan sebagai pembanding.

Diuji di laptop dengan ESP32 virtual. "Simulasi" berarti datanya buatan; "video" berarti YOLO dan classifier asli membaca
video stok. **Webcam, board, dan rakitan fisik belum diuji.**

| ID | Test Case | Hasil | Status |
|---|---|---|---|
| D1 | Kalimat, status, dan hitungan layar (`dashboard/test_view.py`) | 37/37 | Lulus |
| D2 | Rekap dan CSV (`dashboard/test_recap.py`) | 11/11 | Lulus |
| D3 | Endpoint `/iris/...`, izin read-only, data stream (`dashboard/test_api.py`) | 8/8 | Lulus |
| D4 | Tes vision (`test_compliance.py`, `test_features.py`, `test_explain.py`) | 24/24, 13/13, 10/10 | Lulus |
| D5 | Semua keadaan di 1920x1080, 1366x768, dan HP: terbuka, terkunci, gelap, kamera mati, kotak putus, bunyi didiamkan, peringatan, alarm, tanpa data | Tidak ada teks terpotong atau bertabrakan, dicek dari screenshot | Lulus (simulasi, video) |
| D6 | Jeda status ESP32 virtual dikirim sampai tulisan putusan di browser berubah, broker lokal | Median 17–30 ms, paling lama 45 ms. Dashboard lama 192–383 ms, paling lama 553 ms | Lulus (video) |
| D7 | Pengaruh ke kecepatan deteksi | Tabel di bawah | Lulus (video) |
| D8 | Tanpa internet | Font, gambar, dan kode disajikan dari laptop | Lulus |
| D9 | Alasan model cocok dengan pelanggarannya, 3.235 baris dataset | Baris `TANPA_HELM` yang alasan terbesarnya helm: 785 dari 806 (cara lama 73). `TANPA_ROMPI` dengan alasan rompi: 536 dari 584 (cara lama 93) | Lulus |
| D10 | Uji 3 detik: penilai yang belum pernah melihat dashboard ini diberi satu gambar, lalu ditanya apa yang terjadi dan apa yang harus dilakukan | Tindakannya terbaca di 9 dari 10 layar. Penilainya model AI, bukan petugas K3 | Perlu diulang dengan orang |

**Kecepatan deteksi (D7).** Yang paling mirip pemakaian: video yang sama dikirim sebagai stream 30 FPS seperti kamera,
30 detik per uji, bergantian tiga kali. Selisihnya lebih kecil daripada selisih antar-uji, jadi tidak ada penurunan yang
terukur.

| Stream 30 FPS | FPS, tiga kali uji | Frame masuk sampai keputusan, median |
|---|---|---|
| Dashboard tidak dibuka | 28,7; 27,4; 28,1 | 24,2; 24,0; 22,7 ms |
| Dashboard dibuka | 28,2; 28,1; 27,1 | 24,1; 24,7; 23,5 ms |

Untuk melihat headroom-nya, video yang sama juga diproses secepat mungkin selama 45 detik per uji, RTX 4050, 71–74 °C.

| Dashboard | FPS, dua kali uji | Waktu proses per frame, median / p90 |
|---|---|---|
| Tidak dibuka | 52,5 dan 58,8 | 3,0 / 4,0 ms dan 2,8 / 3,5 ms |
| Lama | 52,5 dan 58,8 | 2,9 / 4,0 ms dan 2,8 / 3,5 ms |
| Sekarang | 50,8 dan 53,7 | 3,0 / 4,0 ms dan 2,9 / 3,8 ms |

Tanpa batas, FPS turun sekitar 2–5. Kamera mengirim 30 FPS, jadi masih ada sisa.

**Batas gelap 0,15.** Di dataset, 182 baris dengan brightness sampai 0,15 diprediksi benar 72,5%, sedangkan 527 baris di atas
0,55 sekitar 83,5%. Karena itu papan memberi peringatan di bawah 0,15. Data gelapnya sedikit dan berasal dari dua orang.

## Stage 4 — Palang bergerak bertahap (2 Januari 2027)

Di rakitan Stage 3, palang bergetar sedikit selama bergerak dan tenang saat diam (pengamatan mata, penyebab belum dipastikan).
Firmware `stage4` sekarang menggerakkan servo 3,6° tiap 20 ms, bukan satu loncatan 90°. Diuji dengan ESP32 virtual
(`firmware/test/host/run_host.py`):

| Yang dicek | Hasil |
|---|---|
| Menyala | Langsung di posisi tutup |
| Buka penuh | ±0,5 detik, tanpa loncatan |
| Perintah tutup di tengah gerakan | Berbalik dalam ≤ 40 ms |
| `loop()` tertahan koneksi TLS | Palang tetap menutup |
| Log, MQTT, LED, OLED, dan layar dibanding versi loncat | Sama di 60 skenario acak |
| Aturan gerbang dibanding firmware Stage 3 | 282 skenario, semua perpindahan state sama |

**Belum diuji:** servo asli, termasuk apakah getarnya memang berkurang.

## Stage 4 — OLED dilepas dari alat (2 Januari 2027)

OLED tidak punya tugas di alat jadi: pekerja membaca LED matrix, petugas membaca dashboard. Kodenya sekarang hanya ikut di build
Wokwi. Diuji dengan ESP32 virtual:

| Yang dicek | Hasil |
|---|---|
| Firmware alat dengan dan tanpa OLED | Sama di 60 skenario acak: log, MQTT, LED, palang, LED matrix |
| Simulasi dibanding commit sebelumnya (`644f2c9`) | 208 skenario, sama persis |
| Aturan gerbang dibanding firmware Stage 3 | 282 skenario, semua perpindahan state sama |
| Cek kabel: RESET ditahan | Tiga LED di gerbang, cuma kuning di zona |
| Build | `esp32dev`, `esp32cek`, `esp32uji`, `wokwi` berhasil; flash `esp32dev` 63,3% → 60,0% |

Yang ketahuan waktu diuji: setelah WiFi putus sebentar, cuma bagian OLED yang sempat menyadari sesi MQTT sudah mati (4 dari 60
skenario berbeda). Sekarang sesi lama ditutup begitu WiFi hilang.

**Belum diuji:** semuanya di ESP32 asli.

## Stage 4 — Palang menunggu orangnya lewat (2 Januari 2027)

Di tes kamera dengan rakitan asli, palang menutup setelah 5 detik lalu membuka lagi selama orang yang lengkap masih berdiri
di depan kamera. Aturannya diganti: palang terbuka selama orangnya patuh dan masih ada, lalu menutup 1 detik setelah kosong.

| ID | Test Case | Actual Result | Status |
|---|---|---|---|
| N1 | Orang lengkap diam 30 detik, lalu pergi | Palang membuka sekali dan menutup 1 detik setelah area kosong | Lulus di laptop. Di board palang terbuka terus sampai 17,3 detik (U3c-1) |
| N2 | Palang terbuka, lalu gambar gelap atau orang kedua tidak kunjung dinilai | Menutup setelah 3 detik dan tidak membuka lagi | Lulus di laptop, **belum diuji di board** |
| N3 | Semua uji perilaku `run_host.py`, dan pembanding Stage 3 dengan batas 5 detik dinyalakan | Semua lulus; 282 skenario sama persis dengan `a82e9d9` | Lulus di laptop |
| N4 | ESP32 restart sendiri sekali saat menyambung (17.44, `assert failed: udp_new_ip_type`) | Backtrace: pencarian nama server NTP yang belum selesai bertabrakan dengan pencarian nama broker. Server NTP kini ditulis sebagai alamat IP | Diperbaiki, **belum terbukti di board** |

## Stage 4 — Kode bunyi dan sumber daya (2 Januari 2027)

| ID | Test Case | Actual Result | Status |
|---|---|---|---|
| N5 | Kode bunyi: 2 bip tanpa helm, 3 bip tanpa rompi, bip panjang tanpa keduanya, satu bip masuk, bip cepat untuk alarm zona | 7 dari 7 pemeriksaan di `run_host.py` | Lulus di laptop. Di board baru didengar untuk tanpa rompi; bunyi lainnya belum dicek satu per satu |
| N6 | Rakitan asli, daya dari USB laptop, 18.02–18.08 | 25 gerakan palang, sambungan putus 8 kali, semuanya paling lama 2 detik setelah palang bergerak. Serial sempat mencatat `Brownout detector was triggered` | Gagal: daya kurang |
| N7 | Rakitan asli, daya dari power bank, kabel USB sama | Masih putus | Gagal |
| N8 | Rakitan asli, daya dari kepala charger HP, kabel USB sama, 18.12–18.16 | 40 gerakan palang, tidak pernah putus | Lulus |

## Stage 4 — Uji di rakitan asli (mulai 2 Januari 2027)

Firmware Stage 4 dan LED matrix MAX7219 pertama kali jalan di ESP32 sungguhan pada 2 Januari 2027. Yang dari log MQTT ditulis
dengan angkanya; yang dilihat atau didengar orang ditulis begitu. Baris `Belum diuji` memang belum dikerjakan.

Cara mengisi: tulis yang terlihat, termasuk yang gagal. Status cuma `Lulus`, `Sebagian`, `Gagal`, atau `Belum diuji`. Yang tidak
sempat diukur tetap `Belum diuji`, jangan diisi perkiraan. Foto dan potongan log ditaruh di `docs/assets/uji-board/`.

Firmware lama = `main` commit `a82e9d9` (Stage 3). Firmware baru = branch `stage4`: `2388ae2` untuk uji
pertama, `d9dcb8e` sejak 18.02 (palang menunggu orangnya lewat), dan `58ecaf3` sejak 20.27 (kode bunyi).

| Catatan sesi | Isi |
|---|---|
| Tanggal, jam mulai dan selesai (WITA) | 2 Januari 2027, 14.43–21.03 dengan jeda 18.37–20.27 |
| Tempat dan lampu | Dalam ruangan. Uji malam (sejak 20.30) redup: `frame_brightness` median 0,22, sedangkan data latih 0,43 |
| Yang hadir, dan perannya | Naufal (operator dan orang di depan kamera), Christian (rakitan dan orang di depan kamera) |
| Sumber listrik ESP32 | USB laptop, power bank, lalu kepala charger HP sejak 18.12. Alasannya di N6–N8 |
| Jaringan ESP32 dan laptop (tanpa nama WiFi) | Hotspot HP yang sama, broker publik |

Wajib 2 Januari:

| ID | Test Case | Expected Result | Actual Result | Jam | Status | Bukti |
|---|---|---|---|---|---|---|
| U1 | Firmware lama menyala di rakitan lama | OLED `IRIS gate1 [LIVE]`, OFFLINE sebelum kamera nyala | Menyala, mode gerbang, dan tersambung | 14.43 | Lulus | log MQTT |
| U2 | Firmware lama: lengkap, lalu tanpa helm | Palang naik lalu turun; tanpa helm ditolak; LED, buzzer, OLED cocok | Satu orang diam: lengkap terbaca `PATUH` 326 dari 340 pesan, tanpa helm `TANPA_HELM` 275 dari 275. Palang cocok. Tidak pernah salah buka | 14.50 | Lulus | log MQTT |
| U3 | Firmware lama: hotspot mati saat palang terbuka | Bug lama: palang bisa naik sekali lagi setelah turun | Dilewati; rakitan lama sudah dibongkar | | Belum diuji | |
| U3b | Cek kabel setelah dirangkai ulang dari breadboard kosong, satu blok lalu dites | 5 V dan GND hidup; LED, buzzer, palang bergiliran; RESET dan ROLE terbaca di LED saat RESET ditahan (tiga menyala = gerbang) | Keenam blok lulus satu per satu, tiga putaran penuh tanpa restart. LED merah dan buzzer sempat mati bergantian karena kabel GND-nya di separuh rail yang tidak tersambung | 16.44–17.31 | Lulus | foto lokal |
| U3b-L | LED matrix MAX7219 terpasang, sinyal 3,3 V | HELM lalu ROMPI, tegak, tidak berkedip kacau | HELM dan ROMPI terbaca tegak | 17.31 | Lulus | foto lokal |
| U3b2 | Firmware baru dengan kamera simulasi | Diam, naik, turun, ditolak dua kali; ±8 detik setelah simulasi berhenti LED matrix TUTUP dan kuning berkedip | Urutan state di Serial sesuai dan tanpa restart. Tulisan, palang, LED, dan buzzer dinyatakan cocok oleh yang melihat | 17.35 | Lulus | log Serial |
| U3c-1 | Firmware baru: lengkap, lalu tanpa helm | Sama seperti U2, layar menulis MASUK lalu PAKAI dan HELM | Lengkap membuka palang, tanpa helm ditolak. Sesudah memakai charger HP: 42 gerakan palang, tidak pernah putus, dan palang terbuka terus paling lama 17,3 detik selama orangnya lengkap. Saat orang bergerak, kelasnya kadang salah sekejap | 17.42 dan 20.30 | Lulus | log MQTT |
| U3c-2 | Firmware baru: hotspot mati saat palang terbuka | Palang turun dan tidak naik lagi, LED hijau padam | Palang turun, tidak naik lagi, layar TUTUP. Sesudah hotspot nyala semuanya pulih sendiri dan palang membuka lagi 20.38.12 | 20.37 | Lulus | log MQTT, dilihat operator |
| U9-s | Zona versi singkat: helm dilepas, lalu RESET | 3 detik kuning, 8 detik merah dan buzzer, RESET mendiamkan | Kuning di 3,1–3,2 detik (8 kali), alarm di 8,0–8,3 detik (5 kali). `tanpa_apd` langsung alarm setelah 1,3–1,6 detik. RESET mendiamkan bunyi | 20.39 | Lulus | log MQTT |

| Angka dari sesi ini | Nilai | Cara mengukur |
|---|---|---|
| U3c-2: hotspot nyala sampai kuning berhenti berkedip | Tidak diukur. ESP32 kembali tersambung 40 detik setelah data berhenti, termasuk lama hotspot dimatikan | log MQTT |
| Salah buka: palang terbuka padahal orangnya tidak lengkap / jumlah percobaan tidak lengkap | Belum dihitung per percobaan. Kasus yang pasti salah ada di N9 dan U6 | dihitung orang, dicocokkan dengan log MQTT |
| Sambungan ESP32 putus saat palang bergerak | USB laptop 8 dari 25 gerakan; charger HP 0 dari 64 gerakan, lalu 0 dari 42 | log MQTT |

Temuan di luar daftar:

| ID | Yang terjadi | Jam | Status | Tindak lanjut |
|---|---|---|---|---|
| N9 | Helm motor half-face hitam dan rompi: 159 dari 174 pesan dinilai `PATUH`. Confidence-nya (median 0,75) malah lebih tinggi dari helm proyek (0,54), jadi menaikkan threshold tidak menolong | 20.44 | Diperbaiki, **belum diuji ulang di depan kamera** | Model tidak pernah diajari jenis helm. Sekarang ada pembeda tersendiri, hasilnya di bagian berikutnya |
| N10 | Zona, dua orang di kamera. Yang melanggar hilang dari deteksi 0,3–1,6 detik sementara yang patuh tetap terlihat: alarm selesai lalu menyala lagi, 5 kali dalam 10 detik | 20.40 | Diperbaiki, **belum diuji di board** | Penahan 2 detik dulu cuma berlaku kalau kamera kosong. Urutan aslinya sekarang jadi uji tetap di `run_host.py`: alarm menyala sekali dan selesai sekali |

Menyusul:

| ID | Test Case | Expected Result | Actual Result | Jam | Status | Bukti |
|---|---|---|---|---|---|---|
| U5 | Latency kamera sampai aktuator, 20 kali | Ada median dan p90, dibandingkan dengan hitungan frame video | | | Belum diuji | |
| U4 | 32 jenis pesan malformed, gerbang dan zona | Palang tidak pernah terbuka | | | Belum diuji | |
| U3d | Orang kedua masuk setelah palang menutup | Palang menunggu orang kedua dinilai | | | Belum diuji | |
| U3e | Badan tertutup map di bawah 1 detik | Palang tetap terbuka | | | Belum diuji | |
| U6 | Topi biasa, rompi disampirkan | `TANPA_HELM`, `TANPA_ROMPI` | Rompi di bahu menghadap kamera: 98 dari 98 `TANPA_ROMPI`. Sambil berputar 50 detik: 110 benar, **89 salah terbaca `PATUH`** dari samping dan belakang. Topi biasa belum diuji | 20.59 dan 21.02 | Sebagian | log MQTT, foto lokal |
| U7 | Lampu dikurangi sampai di bawah 0,08, lalu dinyalakan | Palang ditahan saat gelap, naik lagi setelah terang | | | Belum diuji | |
| U9 | Zona: 2, 5, 10 detik tanpa helm, lalu keluar sebentar | Alarm tidak padam karena hilang sesaat | | | Belum diuji | |
| U9b | Zona: RESET, lalu orang kedua langsung melanggar | Buzzer bunyi lagi ±8 detik kemudian | | | Belum diuji | |
| U2b | Gambar baru per detik webcam, lampu terang dan redup | Dicatat, tidak ada lulus atau gagal | | | Belum diuji | |
| U8 | Internet putus, dashboard pindah ke Simulasi | Dashboard memberi tahu broker putus | | | Belum diuji | |
| U10 | Gerbang lewat broker lokal tanpa internet | Gerbang tetap bekerja | | | Belum diuji | |
| U11 | Nyala 1 jam dari power bank | Tidak mati sendiri, tidak ada `FAULT` yang tidak bisa dijelaskan | | | Belum diuji | |

## Stage 4 — Pindah gerbang dan zona dari dashboard (2 Januari 2027)

Dulu modenya ditentukan kabel `ROLE`, jadi harus mencabut kabel di breadboard. Sekarang lewat tombol **Pindahkan alat ke sini**.

| ID | Test Case | Actual Result | Status |
|---|---|---|---|
| M1 | Perintah pindah saat palang terbuka | Palang langsung turun, titik lama berpamitan, lalu aturan zona berlaku (peringatan, alarm) | Lulus di laptop, **belum diuji di board** |
| M2 | Kembali ke gerbang dengan orang lengkap di depan kamera | Palang tidak terbuka dari data pertama | Lulus di laptop, **belum diuji di board** |
| M3 | Listrik mati lalu menyala | Mode terakhir dibaca dari NVS | Lulus dengan NVS tiruan, **belum diuji di board** |
| M4 | Perintah yang sama berulang, dan enam isi pesan yang salah | Tidak memutus sambungan dan tidak menulis flash | Lulus di laptop |
| M5 | ESP32 virtual, broker publik, dan dashboard di browser | Titik baru melapor 2,5 detik setelah diklik ke zona, 4,2 detik saat kembali | Lulus di laptop |
| M6 | Kamera yang dinyalakan dari dashboard ikut pindah | Kamera lama dilepas dulu, lalu dibuka di titik baru | Lulus dengan proses kamera tiruan |

## Stage 4 — Membedakan helm proyek dan helm motor (2 Januari 2027)

Temuan N9: helm motor diterima sebagai APD. Cara kerja pembedanya ada di `docs/design.md` bagian 4.1. Semua angka di bawah
dari rekaman malam itu (satu orang, ruangan redup), dijalankan lewat `run_vision.py` utuh dengan jam mengikuti rekaman.

| ID | Rekaman | Tanpa pembeda | Dengan pembeda | Status |
|---|---|---|---|---|
| J1h | Helm motor half-face hitam dan rompi, 349 gambar (70 detik) | `PATUH` 298, palang boleh terbuka di 287 gambar | `PATUH` 0, `TANPA_HELM` 332, palang tidak pernah boleh terbuka | Lulus di rekaman |
| J2h | Helm proyek putih dan rompi, 348 gambar (70 detik), termasuk menoleh dan berputar | `PATUH` 216, `TANPA_HELM` 100, `TANPA_APD` 20, `TANPA_ROMPI` 6, `KOSONG` 6 | Sama persis | Pembeda tidak menambah kesalahan. Kesalahan yang 126 itu sudah ada sebelumnya |

| Per gambar, sebelum dirata-rata | Nilai |
|---|---|
| Helm motor yang ditolak | 328 dari 352 potongan |
| Helm proyek kami yang salah ditolak | 1 dari 348 potongan |
| Helm di empat dataset publik yang ditolak | ±5% dari 1.773, karena batasnya memang diambil di situ. Sebagian memang helm motor, sepeda, atau pemadam yang dilabeli helm |
| Waktu | ±11 ms per helm di RTX 4050, paling sering 7 kali per detik per orang |

**Yang belum terbukti:** baru satu helm motor (hitam) dan satu orang. Helm motor putih atau berwarna, helm sepeda, dan topi
belum diuji. Helm proyek berwarna gelap di dataset publik paling sering salah ditolak (21 dari 77 di batas 0,5).
Pengaruhnya ke FPS dengan kamera langsung juga belum diukur.

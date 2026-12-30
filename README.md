<div align="center">

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/hero-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.svg">
  <img src="docs/assets/readme/hero-light.svg" width="100%" alt="Animasi gerbang IRIS. Pekerja datang menenteng helm, layar menulis PAKAI HELM dan palang tetap turun. Setelah helmnya dipakai, layar menulis MASUK dan palang naik.">
</picture>

<sub>Ilustrasi, tetapi kata di layarnya sama dengan yang ditulis firmware. Coba buka halaman ini di tema gelap:
IRIS memang menahan palang kalau gambarnya terlalu gelap.</sub>

<br>

**[Coba antre](#coba-antre)** &nbsp;·&nbsp; **[Flowchart](#cara-kerjanya)** &nbsp;·&nbsp;
**[Video demo](https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing)** &nbsp;·&nbsp;
**[Simulasi Wokwi](https://wokwi.com/projects/479194485722835969)** &nbsp;·&nbsp;
**[Jalankan sendiri](#coba-sendiri)** &nbsp;·&nbsp; **[Dokumen](docs/)**

<a href="https://github.com/NaufalFahrozi/iris-ppe/actions/workflows/ci.yml"><img src="https://github.com/NaufalFahrozi/iris-ppe/actions/workflows/ci.yml/badge.svg" alt="Status CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/lisensi-AGPL--3.0-13242c" alt="Lisensi AGPL-3.0"></a>

</div>

<details>
<summary><b>In English</b></summary>

<br>

IRIS is a PPE compliance gate we built for Samsung Innovation Campus Batch 8. A webcam feeds a fine-tuned YOLO26m
detector, a small scikit-learn classifier decides whether each person is actually *wearing* their helmet and vest (not
just carrying them), and an ESP32 moves the barrier, lights, buzzer and displays over MQTT. The classifier comes close to
our old hand-written rule (macro F1 0.79 vs 0.82) but does not beat it, and we say so. The rest of this page is in
Indonesian; the flowcharts below move through real cases, so they are a good place to start.

</details>

## Alat yang sebenarnya

<img src="docs/assets/readme/rakitan-respons.jpg" alt="Rakitan fisik IRIS: palang servo naik dan OLED menulis MASUK, palang turun dan OLED menulis DITOLAK kurang helm, lalu OLED menulis OFFLINE saat server mati" width="100%">

<sub>Rakitan Stage 3, 9 Desember 2026. Kiri: helm dan rompi dipakai, palang naik. Tengah: helmnya cuma dipegang, palang
tetap turun. Kanan: laptopnya dimatikan, gerbang mengunci diri.</sub>

Aturan memakai helm dan rompi di proyek sudah jelas. Yang susah itu memastikannya setiap hari, dan hasilnya tergantung
siapa yang jaga dan lagi sesibuk apa. IRIS membantu petugas K3 mengecek dan mencatat. Satu alat bisa dipasang dengan dua
cara:

- **Gerbang.** Palang cuma naik kalau semua orang di depannya memakai helm dan rompi. Kalau ada yang menyelip masuk tanpa
  APD, palang turun lagi.
- **Zona.** Kamera mengawasi area kerja. Melepas helm sebentar dimaklumi, 3 detik diperingatkan, 8 detik alarm. Tanpa helm
  sekaligus rompi, alarmnya berbunyi setelah 1 detik.

IRIS tidak mengenali wajah dan tidak menyimpan video. Yang lewat jaringan cuma angka dan status.

## Coba antre

Kamu mau masuk area proyek. Pilih datang dengan cara apa, lalu lihat jawaban gerbangnya.

<details open>
<summary><b>Helmnya kutenteng. Kan sudah dibawa.</b></summary>
<br>
<img src="docs/assets/readme/antre-ditenteng.svg" width="100%" alt="Layar bergantian menulis PAKAI dan HELM, lampu merah, palang tetap turun">

Dibawa belum tentu dipakai. Classifier menilai letak helm terhadap kepala, bukan cuma ada atau tidaknya helm di gambar.
Di rakitan Stage 3, helm yang dipegang memang ditolak.
</details>

<details>
<summary><b>Rompinya kupegang dulu, gerah.</b></summary>
<br>
<img src="docs/assets/readme/antre-dipegang.svg" width="100%" alt="Layar bergantian menulis PAKAI dan ROMPI, lampu merah, palang tetap turun">

Sama saja. Rompi yang dipegang ditolak waktu diuji. Rompi yang disampirkan di bahu ada di data latih, tapi belum sempat
kami uji di rakitan.
</details>

<details>
<summary><b>Aku lengkap, tapi temanku tidak pakai apa-apa.</b></summary>
<br>
<img src="docs/assets/readme/antre-berdua.svg" width="100%" alt="Dua orang, layar bergantian menulis PAKAI, HELM, dan ROMPI, lampu merah, palang tetap turun">

Kalian berdua menunggu. Dari semua orang di depan gerbang, yang dikirim ke ESP32 adalah kondisi yang paling parah.
</details>

<details>
<summary><b>Aku datang malam-malam, lampunya mati.</b></summary>
<br>
<img src="docs/assets/readme/antre-gelap.svg" width="100%" alt="Ruangan gelap, layar menulis LAMPU, palang tetap turun">

IRIS tidak mau menebak dalam gelap. Kalau kecerahan gambar di bawah 0,08 (skala 0 sampai 1), izin baru ditahan sampai
lampunya menyala. Orang yang terlihat kurang APD tetap ditolak.
</details>

<details>
<summary><b>Kucabut saja laptopnya.</b></summary>
<br>
<img src="docs/assets/readme/antre-laptop-mati.svg" width="100%" alt="Layar menulis TUTUP, lampu kuning berkedip, palang tetap turun">

Malah terkunci. Setelah 8 detik tanpa kabar dari laptop, ESP32 menutup gerbang sendiri. Sebelum itu pun izin baru sudah
ditahan, karena datanya harus berumur paling lama 2 detik.
</details>

<details>
<summary><b>Ya sudah, helm dan rompi kupakai.</b></summary>
<br>
<img src="docs/assets/readme/antre-lengkap.svg" width="100%" alt="Layar menulis MASUK, lampu hijau, palang naik">

Silakan masuk. Palang terbuka paling lama 5 detik, lalu menutup lagi.
</details>

<sub>Jawabannya mengikuti firmware Stage 4, yang baru lulus di simulasi. Layar LED besarnya juga belum terpasang di
rakitan; di Stage 3 jawabannya tampil di OLED kecil.</sub>

## Cara kerjanya

Rute yang menyala mengikuti satu contoh kejadian, lalu berganti ke contoh berikutnya. Layar LED di ujung rute menulis
kata yang sama dengan yang dilihat pekerja.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/alur-utama-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/alur-utama-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/alur-utama-dark.svg">
  <img src="docs/assets/readme/alur-utama-light.svg" width="100%" alt="Flowchart 1, alur utama. Laptop: ambil gambar, YOLO26m dan ByteTrack, kalau ada orang hitung 17 angka lalu classifier, ambil yang paling parah, kirim lewat MQTT. ESP32: cek pesan, kalau 8 detik tanpa pesan OFFLINE, selain itu jalankan aturan gerbang atau zona, gerakkan alat, lalu lapor ke dashboard.">
</picture>

<details open>
<summary><b>Aturan gerbang: kapan palang naik</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/aturan-gerbang-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/aturan-gerbang-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/aturan-gerbang-dark.svg">
  <img src="docs/assets/readme/aturan-gerbang-light.svg" width="100%" alt="Flowchart 2, aturan gerbang. Ada yang kurang APD: ditolak. Palang terbuka: tetap terbuka paling lama 5 detik selama orangnya tidak hilang lebih dari 1 detik. Data lama, gambar gelap, atau ada orang yang belum dinilai: tunggu. Tidak ada orang: siap. Semua patuh dan jeda 2 detik lewat: masuk.">
</picture>
</details>

<details open>
<summary><b>Aturan zona: kapan alarm berbunyi</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/aturan-zona-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/aturan-zona-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/aturan-zona-dark.svg">
  <img src="docs/assets/readme/aturan-zona-light.svg" width="100%" alt="Flowchart 3, aturan zona. Tanpa helm dan rompi 1 detik: alarm. Kurang APD 8 detik: alarm. Kurang APD 3 detik: peringatan. Di bawah itu: aman. Status alarm atau peringatan bertahan sampai semua patuh atau area kosong 2 detik.">
</picture>
</details>

<details>
<summary><b>Tabel kelas ke aksi, dan kenapa ada classifier</b></summary>
<br>

Di firmware tidak ada tumpukan `if-else` soal APD. ESP32 mencari kelas yang diterimanya di `CLASS_TABLE`
([`ppe_class.cpp`](firmware/src/ppe_class.cpp)), lalu menjalankan baris yang cocok:

| Kelas dari model | Gerbang | Zona |
|---|---|---|
| `KOSONG` | palang tertutup | aman |
| `PATUH` | palang naik, LED hijau, satu bip | aman, LED hijau |
| `TANPA_HELM`, `TANPA_ROMPI` | ditolak, LED merah, buzzer | peringatan di detik ke-3, alarm di detik ke-8 |
| `TANPA_APD` | ditolak, LED merah, buzzer | alarm setelah 1 detik |
| kelas yang tidak dikenal | ditolak | diperlakukan seperti `TANPA_APD` |

Di Stage 2, "helm dipakai" ditentukan aturan buatan tangan: tepi atas helm harus berada di 20% teratas kotak orang. Sejak
Stage 3 batasnya dipelajari dari rekaman nyata, termasuk orang yang menenteng helm atau menyampirkan rompi. Kalau file
modelnya tidak ada, sistem kembali ke aturan lama.

</details>

Alasan di balik tiap ambang, format pesan MQTT, dan pin ada di [dokumen desain](docs/design.md).

## Papan angka

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/readme/papan-angka-tall.svg">
  <img src="docs/assets/readme/papan-angka.svg" width="100%" alt="Papan angka IRIS. Peringkat 2 dari 88 tim di Stage 2. 7 dari 11 skenario rakitan lulus penuh, 4 sebagian, 0 gagal. 0,42 detik median dari laptop sampai ESP32 bereaksi. mAP50 0,846 di gambar uji publik. 21 FPS saat semuanya menyala. F1 classifier 0,79, aturan buatan tangan 0,82. Firmware Stage 4 belum diuji di alat asli.">
</picture>

<sub>Sumber: <a href="docs/hasil-stage3.md">hasil Stage 3</a>, <a href="stage3-hardware/uji-zona/">data uji zona</a> (0,42 detik
dan 21 FPS), <a href="docs/assets/model/metrics.md">metrik YOLO</a>, dan <a href="docs/assets/classifier/metrics.md">metrik
classifier</a>. YOLO dan ByteTrack saja, tanpa bagian lain, mencapai sekitar 78 FPS di RTX 4050.</sub>

### Seberapa bagus modelnya?

Setara dengan aturan buatan tangan untuk orang baru, tetapi kalah di sesi rekaman yang baru. Data classifier-nya kami rekam
sendiri: 3.235 baris dari 28 segmen, dua orang, satu lokasi.

| Cara menguji (F1 macro) | Aturan buatan tangan | Classifier |
|---|---|---|
| Data uji yang disisihkan, 7 segmen | **0,822** | 0,790 |
| Tiap segmen bergiliran jadi data uji | 0,785 | 0,780 |
| Orang yang belum pernah dilihat model | 0,789 | 0,781 |
| Sesi rekaman yang belum pernah dilihat model | **0,785** | 0,682 |

Di Stage 4 kami mencoba 22 calon model lain dan tidak ada yang menang meyakinkan, jadi modelnya tidak diganti. Sekitar 90%
kesalahannya terjadi saat YOLO sendiri salah melihat helm atau rompi. Yang dibutuhkan data yang lebih beragam, bukan model
yang lebih rumit. Lengkapnya di [evaluasi Stage 4](docs/assets/classifier-stage4/README.md).

## Yang dilihat petugas

<img src="docs/assets/readme/dashboard-gerbang.png" alt="Halaman gerbang di dashboard IRIS, mode simulasi: gambar kamera di kiri, panel merah Gerbang terkunci dengan helm yang hilang di kanan, dan palang tertutup di bawah" width="100%">

Panelnya menyebut apa yang terjadi dan apa yang harus dilakukan. APD yang tidak dipakai jadi bayangan gelap, dan palang di
layar mengikuti posisi yang dilaporkan ESP32.

<details>
<summary><b>Halaman zona dan rekap untuk pengawas</b></summary>
<br>
<img src="docs/assets/readme/dashboard-zona.png" width="100%" alt="Halaman zona kerja: panel kuning Peringatan 4 detik, rompi tidak dipakai, dan garis waktu menuju alarm di detik 8">
<br><br>
<img src="docs/assets/readme/dashboard-rekap.png" width="100%" alt="Halaman Rekap K3: rak per jam berisi gambar helm dan rompi yang tidak dipakai selama 7 hari, di zona kerja dan gerbang">
</details>

<sub>Data contoh dari mode simulasi, bukan hasil lapangan. Orangnya foto stok (<a href="dashboard/ui/contoh/SUMBER.md">sumber</a>).</sub>

## Yang berubah di Stage 4

Kami mengejar hal yang bikin sistem ini goyah waktu diuji di Stage 3.

| Yang diperbaiki | Sebelum | Sesudah |
|---|---|---|
| Jenis pesan rusak yang bisa membuka palang | 8 dari 32 | **0 dari 32** |
| Palang terbuka lagi setelah data kamera berhenti | 5 dari 5 cara putus | **0 dari 6** |
| Peringatan atau alarm zona yang padam dalam 2 detik | 21 kali | **2 kali** |
| Laptop sampai pesan diterima (median) | 502 ms, broker publik | **0,6 ms**, broker lokal |
| Umur gambar saat deteksi selesai (median) | 38 ms | **19 ms** |

<sub>Baris 1 dan 2: firmware dijalankan di laptop. Baris 3: memutar ulang rekaman uji 10 Desember. Baris 4: laptop ke laptop,
tanpa WiFi. Baris 5: webcam tiruan 30 FPS.</sub>

Dashboard-nya juga dibuat ulang, laptop bisa jadi broker sendiri saat internet putus (baru diuji di laptop), dan ada layar
LED besar supaya pekerja bisa membaca dari jauh.

> [!IMPORTANT]
> Firmware Stage 4 **belum diuji di board asli**. Angka di atas dari simulasi di laptop. Cara mengulanginya ada di
> [log pengujian](docs/testing-log.md).

## Yang kami pelajari dengan cara susah

- **Palang buka-tutup enam kali untuk satu orang yang patuh.** Keyakinan model untuk helm hitam naik-turun tepat di
  sekitar ambang. Sekarang keputusannya dirata-rata selama 1 detik.
- **Modelnya menghafal orang, bukan APD.** Dengan 23 fitur, ukuran badan dan posisi berdiri sudah cukup untuk menebak
  segmennya. Setelah enam fitur itu dibuang, F1 di data uji naik dari 0,649 ke 0,790.
- **Pesan setengah jadi bisa membuka gerbang.** Satu pesan berisi `{"person_count":1}` tanpa hasil model dianggap
  patuh. Ketemunya baru di Stage 4, saat kami sengaja mengirimi firmware pesan rusak.
- **OLED diam total.** Ternyata cuma satu kabel jumper yang putus.

Cerita lainnya, termasuk laptop yang mati di tengah training, ada di [docs/pelajaran.md](docs/pelajaran.md).

## Coba sendiri

Mode simulasi tidak butuh internet, ESP32, kamera, atau model. Siapkan [Git](https://git-scm.com/) dan
[uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`), lalu di PowerShell:

```powershell
git clone https://github.com/NaufalFahrozi/iris-ppe.git
cd iris-ppe
uv venv --python 3.12 .venv
uv pip install --python .venv torch torchvision --torch-backend=auto
uv pip install --python .venv -r requirements.txt
copy .env.example .env
.venv\Scripts\streamlit run dashboard/app.py -- --sim    # lalu buka http://localhost:8501
```

<details>
<summary><b>Pakai webcam: unduh model, lalu jalankan launcher</b></summary>
<br>

```powershell
mkdir models
curl.exe -L -o models/iris-best.pt https://github.com/NaufalFahrozi/iris-ppe/releases/download/model-v1/iris-best.pt
```

Klik dua kali **`start-iris.bat`**, lalu pilih nomornya. Launcher mengecek venv, model, dan GPU, menyalakan dashboard, lalu
menjalankan vision di jendela terpisah. GPU NVIDIA sangat membantu; tanpa itu tetap jalan di CPU, hanya jauh lebih lambat.

| No | Mode |
|---|---|
| 1 / 2 | Gerbang / zona dengan webcam (helm + rompi) |
| 3 | Simulator tanpa kamera (data contoh) |
| 4 | Dashboard saja (data live dari MQTT) |
| 5 | Dashboard mode simulasi |

Launcher juga menanyakan ESP32-nya rakitan fisik atau Wokwi. Di rakitan: kabel `ROLE` (D32) ke GND untuk gerbang, dilepas
untuk zona. Di Wokwi: tekan ▶, geser `SOURCE` ke kiri untuk LIVE, lalu `ROLE` ke kiri untuk gerbang atau ke kanan untuk zona.

Satu per satu, broker lokal, merekam data, dan melatih classifier: [docs/menjalankan.md](docs/menjalankan.md).

</details>

## Hardware

Satu-satunya sensor IRIS adalah kamera. PIR, LDR, DHT11, dan relay dari kit sempat masuk rancangan, lalu kami cabut: tidak
ada yang membantu menjawab "APD-nya dipakai atau tidak?". Cahaya diukur langsung dari gambar kamera. Biaya di luar kit
sampai akhir Stage 3 Rp102.000: servo, kabel jumper, dua rompi, dan elko.

<details>
<summary><b>Foto rakitan, komponen, dan pin</b></summary>
<br>

<img src="docs/assets/readme/rakitan.jpg" alt="Rakitan IRIS di breadboard dengan label: OLED, buzzer, LED merah hijau kuning, tombol RESET PERSON HELMET VEST, servo SG90, dan kabel ke ESP32" width="100%">

<sub>Rakitan Stage 3. Tiga tombol uji (PERSON, HELMET, VEST) dicabut di Stage 4 dan pinnya dipakai layar LED.</sub>

| Komponen | Fungsi | Pin ESP32 |
|---|---|---|
| Servo SG90 | palang gerbang | GPIO 19 |
| LED hijau, kuning, merah + resistor | patuh, peringatan, pelanggaran | GPIO 18, 17, 16 |
| Buzzer aktif | alarm (di Wokwi diganti piezo pasif) | GPIO 23 |
| Layar MAX7219 32×8 | satu kata besar untuk pekerja (Stage 4, belum dipasang) | DIN 25, CS 26, CLK 27 |
| OLED SSD1306 128×64 (I2C) | rincian untuk petugas | SDA 22, SCL 21 |
| Push button | `RESET`, membungkam alarm | GPIO 14 |
| Kabel `ROLE` | ke GND = gerbang, lepas = zona | GPIO 32 |
| Elko 16 V | menahan lonjakan arus saat servo bergerak | VIN dan GND, dekat servo |

Nomor pinnya sama dengan [`firmware/src/config.h`](firmware/src/config.h). Panduan dan sketch untuk mengetes komponen satu per
satu ada di [`stage3-hardware/`](stage3-hardware/).

</details>

## Isi repo

| Folder | Isinya |
|---|---|
| [`vision/`](vision/) | kamera, YOLO, fitur, classifier, dan pengirim MQTT |
| [`firmware/`](firmware/) | firmware ESP32, rangkaian Wokwi, dan uji di ESP32 tiruan |
| [`dashboard/`](dashboard/) | layar petugas dan rekap K3, mode live dan simulasi |
| [`broker/`](broker/) | broker MQTT lokal, supaya gerbang jalan tanpa internet |
| [`training/`](training/) | training dan evaluasi YOLO dan classifier |
| [`stage3-hardware/`](stage3-hardware/) | tes komponen dan data mentah uji zona |
| [`data/ppe-clf/`](data/ppe-clf/) | dataset classifier: angka saja, tanpa gambar atau wajah |
| [`docs/`](docs/) | desain, log uji, dan panduan |

Setiap *push* menjalankan tes vision, classifier, dan dashboard, membangun firmware untuk empat target, lalu mengirimi
firmware pesan rusak di ESP32 tiruan. Yang butuh kamera, WiFi, dan alat asli diuji dengan tangan. Semua hasilnya, termasuk
yang sempat gagal, ada di [log pengujian](docs/testing-log.md).

## Yang belum bisa IRIS lakukan

- IRIS alat bantu pengawasan. Prosedur K3 dan petugasnya tetap yang utama.
- Classifier baru belajar dari dua orang di satu lokasi. Topi biasa dan baju oranye belum pernah direkam.
- Akurasi masih dipengaruhi cahaya, sudut kamera, dan orang yang saling menutupi. Orang yang menempel di belakang orang
  lain (*tailgating*) belum sepenuhnya tertangkap.
- Satu laptop melayani semua titik. Kalau laptopnya mati, gerbang terkunci, bukan terbuka.
- Broker publik tidak punya login. Selama ESP32 memakainya, orang yang tahu topic-nya bisa mengirim pesan palsu. Broker
  lokal menutup celah itu, tapi baru teruji di laptop.

## Tim Montblanc

<table>
<tr>
<td align="center" width="25%" valign="top"><a href="https://github.com/NaufalFahrozi"><img src="https://github.com/NaufalFahrozi.png?size=200" width="110" alt="Foto profil GitHub Naufal Fahrozi"><br><b>Naufal Fahrozi</b></a><br><sub>Project Lead &amp; System Integrator</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/ChristianMahatma"><img src="https://github.com/ChristianMahatma.png?size=200" width="110" alt="Foto profil GitHub Christian Mahatma Bima Alpindo"><br><b>Christian Mahatma Bima Alpindo</b></a><br><sub>Hardware &amp; Embedded Engineer</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/delima-sitompul"><img src="https://github.com/delima-sitompul.png?size=200" width="110" alt="Foto profil GitHub Tua Delima Sitompul"><br><b>Tua Delima Sitompul</b></a><br><sub>AI &amp; Backend Engineer</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/whateverkmeans"><img src="https://github.com/whateverkmeans.png?size=200" width="110" alt="Foto profil GitHub Kalingga Dwindra Putraka"><br><b>Kalingga Dwindra Putraka</b></a><br><sub>Product &amp; Visual Designer</sub></td>
</tr>
</table>

Dari Universitas Mulawarman, Samarinda, untuk **Samsung Innovation Campus Batch 8**. Siapa mengerjakan apa ada di
[docs/contributions.md](docs/contributions.md). Video demo: [Stage 3](https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing),
[Stage 2](https://drive.google.com/file/d/1giYchnkk2TzmtZAvprm3sBxQMqTbNg5-/view?usp=drive_link).

## Atribusi dataset

Model kami dilatih memakai **SH17 Dataset** (lisensi CC BY-NC-SA 4.0, non-komersial):

> H. M. Ahmad and A. Rahimi, "SH17: A dataset for human safety and personal protective equipment detection in
> manufacturing industry," arXiv:2407.04590, 2024. Sumber: https://github.com/ahmadmughees/SH17dataset

Untuk memperkuat deteksi helm dan rompi, kami menambahkan **Ultralytics Construction-PPE** (AGPL-3.0,
https://docs.ultralytics.com/datasets/detect/construction-ppe/),
[Construction Site Safety Image Dataset (Roboflow)](https://www.kaggle.com/datasets/snehilsanyal/construction-site-safety-image-dataset-roboflow)
(CC BY 4.0), [Safety Helmet and Reflective Jacket](https://www.kaggle.com/datasets/niravnaik/safety-helmet-and-reflective-jacket)
(Apache 2.0), dan [HardHat-Vest Dataset v3](https://www.kaggle.com/datasets/muhammetzahitaydn/hardhat-vest-dataset-v3)
(CC0). Dataset-dataset itu tidak kami sertakan di repo ini. Karena dilatih dengan SH17, **bobot model mengikuti
lisensi CC BY-NC-SA 4.0 (non-komersial)**.

## Lisensi

Kode di repo ini dirilis di bawah [GNU AGPL-3.0](LICENSE), mengikuti Ultralytics YOLO. Huruf di gambar README adalah
[Instrument Sans](dashboard/ui/huruf/instrument-sans-OFL.txt) (OFL 1.1).

<div align="center">
<br>
<sub>Dikerjakan dengan banyak kopi, rompi yang dulu cuma satu, dan laptop yang pernah mati mendadak di tengah training.</sub>
</div>

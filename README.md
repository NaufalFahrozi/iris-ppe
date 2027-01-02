<div align="center">

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/hero-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.svg">
  <img src="docs/assets/readme/hero-light.svg" width="100%" alt="Animasi gerbang IRIS. Pekerja datang menenteng helm, layar menulis PAKAI HELM dan palang tetap turun. Setelah helmnya dipakai, layar menulis MASUK dan palang naik.">
</picture>

IRIS adalah gerbang proyek yang mengecek helm dan rompi lewat kamera. Kami membuatnya untuk lomba Samsung Innovation
Campus: Stage 2 simulasi, Stage 3 rakitan fisik, dan sekarang Stage 4, tahap akhirnya.

<sub>Gambar di atas ilustrasi, tapi kata di layarnya sama dengan yang ditulis firmware.</sub>

<br>

**[Coba antre](#coba-antre)** &nbsp;·&nbsp; **[Flowchart](#cara-kerjanya)** &nbsp;·&nbsp;
**[Video demo](https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing)** &nbsp;·&nbsp;
**[Simulasi Wokwi](https://wokwi.com/projects/479194485722835969)** &nbsp;·&nbsp;
**[Jalankan sendiri](#coba-sendiri)** &nbsp;·&nbsp; **[Dokumen](docs/)**

<a href="https://github.com/naufalfahrozi/iris-ppe/actions/workflows/ci.yml"><img src="https://github.com/naufalfahrozi/iris-ppe/actions/workflows/ci.yml/badge.svg" alt="Status CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/lisensi-AGPL--3.0-13242c" alt="Lisensi AGPL-3.0"></a>

</div>

<details>
<summary><b>In English</b></summary>

<br>

IRIS is a PPE compliance gate we built for Samsung Innovation Campus Batch 8. A webcam feeds a fine-tuned YOLO26m
detector, a small scikit-learn classifier decides whether each person is actually *wearing* their helmet and vest (not
just carrying them), and an ESP32 moves the barrier, lights, buzzer and displays over MQTT. The classifier comes close to
our old hand-written rule (macro F1 0.79 vs 0.82) and still trails it slightly. The rest of this page is in
Indonesian; the flowcharts below move through real cases, so they are a good place to start.

</details>

## Alat yang sebenarnya

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/readme/rakitan-respons-tall.webp">
  <img src="docs/assets/readme/rakitan-respons.webp" alt="Tiga foto rakitan fisik IRIS: palang servo naik dan OLED menulis MASUK, palang turun dan OLED menulis DITOLAK kurang helm, lalu OLED menulis OFFLINE setelah program kameranya dihentikan" width="100%">
</picture>

<sub>Rakitan Stage 3, 9 Desember 2026. Pertama: helm dan rompi dipakai, palang naik. Kedua: helmnya cuma dipegang,
palang tetap turun. Ketiga: program kameranya dihentikan, dan sekitar 8 detik kemudian gerbang mengunci diri.</sub>

Aturan memakai helm dan rompi di proyek sudah jelas. Yang susah itu memastikannya setiap hari, dan hasilnya tergantung
siapa yang jaga dan lagi sesibuk apa. IRIS membantu petugas K3 mengecek dan mencatat. Satu alat bisa dipasang dengan dua
cara:

- **Gerbang.** Palang cuma naik kalau semua orang di depannya memakai helm dan rompi. Kalau ada yang ikut masuk
  tanpa APD dan terlihat kamera, palang turun lagi dalam 1 sampai 2 detik.
- **Zona.** Kamera mengawasi area kerja. Melepas helm sebentar dimaklumi, 3 detik diperingatkan, 8 detik alarm. Tanpa helm
  sekaligus rompi, alarmnya langsung berbunyi (firmware Stage 4 menunggu 1 detik dulu, belum diuji di alat).

IRIS tidak mengenali wajah dan tidak menyimpan video. Yang lewat jaringan cuma angka dan status.

## Papan angka

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/readme/papan-angka-tall.svg">
  <img src="docs/assets/readme/papan-angka.svg" width="100%" alt="Papan angka IRIS. Peringkat 2 dari 88 tim di Stage 2. 7 dari 11 skenario rakitan lulus penuh, 4 sebagian, 0 gagal. 0,42 detik median dari laptop sampai ESP32 bereaksi. Mengenali orang, kepala, helm, dan rompi: mAP50 0,846 di test set publik. 21 FPS saat semuanya menyala. F1 classifier 0,79, aturan manual 0,82. Firmware Stage 4 belum diuji di alat asli.">
</picture>

<sub>Sumber: <a href="docs/hasil-stage3.md">hasil Stage 3</a>, <a href="stage3-hardware/uji-zona/">data uji zona</a> (0,42 detik
dan 21 FPS), <a href="docs/assets/model/metrics.md">metrik YOLO</a>, dan <a href="docs/assets/classifier/metrics.md">metrik
classifier</a>. YOLO dan ByteTrack saja, tanpa bagian lain, mencapai sekitar 78 FPS di RTX 4050.
Peringkat dari pengumuman panitia. Di validation set SH17 yang lebih sulit, mAP50-nya 0,748 dan rompi yang paling lemah, 0,51.
Sebagian label orang dan kepala di test set publik dibuat otomatis.</sub>

## Coba antre

Kamu mau masuk area proyek. Pilih datang dengan cara apa, lalu lihat jawaban gerbangnya.

<details open>
<summary><b>Helmnya kutenteng. Kan sudah dibawa.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-ditenteng-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-ditenteng-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-ditenteng-dark.svg">
  <img src="docs/assets/readme/antre-ditenteng-light.svg" width="100%" alt="Layar bergantian menulis PAKAI dan HELM, LED merah, palang tetap turun">
</picture>

Dibawa belum tentu dipakai. Classifier mengecek posisi helm terhadap kepala, jadi helm di tangan tetap ditolak. Ini sudah
diuji di rakitan Stage 3.
</details>

<details>
<summary><b>Rompinya kupegang dulu, gerah.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-dipegang-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-dipegang-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-dipegang-dark.svg">
  <img src="docs/assets/readme/antre-dipegang-light.svg" width="100%" alt="Layar bergantian menulis PAKAI dan ROMPI, LED merah, palang tetap turun">
</picture>

Sama saja. Rompi yang dipegang ditolak waktu diuji. Rompi yang disampirkan di bahu ada di training set, tapi belum sempat
kami uji di rakitan.
</details>

<details>
<summary><b>Aku lengkap, tapi temanku tidak pakai apa-apa.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-berdua-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-berdua-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-berdua-dark.svg">
  <img src="docs/assets/readme/antre-berdua-light.svg" width="100%" alt="Dua orang, layar bergantian menulis PAKAI, HELM, dan ROMPI, LED merah, palang tetap turun">
</picture>

Kalian berdua menunggu. Dari semua orang di depan gerbang, yang dikirim ke ESP32 adalah kondisi yang paling parah.
</details>

<details>
<summary><b>Aku datang malam-malam, lampunya mati.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-gelap-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-gelap-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-gelap-dark.svg">
  <img src="docs/assets/readme/antre-gelap-light.svg" width="100%" alt="Ruangan gelap, layar menulis LAMPU, palang tetap turun">
</picture>

IRIS tidak mau menebak dalam gelap. Kalau brightness gambar di bawah 0,08 (skala 0 sampai 1), izin baru ditahan sampai
lampunya menyala. Orang yang terlihat kurang APD tetap ditolak.
</details>

<details>
<summary><b>Kucabut saja laptopnya.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-laptop-mati-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-laptop-mati-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-laptop-mati-dark.svg">
  <img src="docs/assets/readme/antre-laptop-mati-light.svg" width="100%" alt="Layar menulis TUTUP, LED kuning berkedip, palang tetap turun">
</picture>

Malah terkunci. Setelah 8 detik tanpa kabar dari laptop, ESP32 menutup gerbang sendiri. Sebelum itu pun izin baru sudah
ditahan, karena datanya harus berumur paling lama 2 detik.
</details>

<details>
<summary><b>Ya sudah, helm dan rompi kupakai.</b></summary>
<br>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-lengkap-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/antre-lengkap-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/antre-lengkap-dark.svg">
  <img src="docs/assets/readme/antre-lengkap-light.svg" width="100%" alt="Layar menulis MASUK, LED hijau, palang naik">
</picture>

Silakan masuk. Palang tetap terbuka selama kamu di situ, lalu menutup setelah kamu lewat.
</details>

<sub>Jawabannya mengikuti firmware Stage 4, yang baru lulus di simulasi. LED matrix besarnya juga belum dipasang; di
rakitan Stage 3 jawabannya tampil di OLED kecil.</sub>

## Cara kerjanya

Rute yang menyala mengikuti satu contoh kejadian, lalu berganti ke contoh berikutnya. LED matrix di ujung rute menulis
kata yang sama dengan yang dilihat pekerja.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/readme/alur-utama-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/readme/alur-utama-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/alur-utama-dark.svg">
  <img src="docs/assets/readme/alur-utama-light.svg" width="100%" alt="Flowchart 1, alur utama. Laptop: ambil gambar, YOLO26m dan ByteTrack, kalau ada orang hitung 17 fitur lalu classifier, ambil yang paling parah, kirim lewat MQTT. ESP32: cek pesan, kalau 8 detik tanpa pesan OFFLINE, selain itu jalankan aturan gerbang atau zona, gerakkan alat, lalu lapor ke dashboard.">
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

<details>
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
| `TANPA_HELM`, `TANPA_ROMPI` | ditolak, LED merah, 2 bip untuk helm, 3 bip untuk rompi | peringatan di detik ke-3, alarm di detik ke-8 |
| `TANPA_APD` | ditolak, LED merah, bip panjang | alarm setelah 1 detik |
| kelas yang tidak dikenal | ditolak | diperlakukan seperti `TANPA_APD` |

Di Stage 2, "helm dipakai" ditentukan aturan manual: tepi atas helm harus berada di 20% teratas bounding box orang. Sejak Stage 3
batasnya dipelajari dari rekaman kami sendiri, termasuk orang yang menenteng helm atau menyampirkan rompi. Kalau file
modelnya tidak ada, sistem kembali ke aturan lama.

</details>

Versi statis untuk dicetak ada di [`docs/assets/flowchart/`](docs/assets/flowchart/). Alasan di balik tiap threshold, format
pesan MQTT, dan pin ada di [dokumen desain](docs/design.md).

## Yang dilihat petugas

<img src="docs/assets/readme/dashboard-gerbang.webp" alt="Halaman gerbang di dashboard IRIS, mode simulasi: gambar kamera di kiri, panel merah Gerbang terkunci dengan helm yang hilang di kanan, dan palang tertutup di bawah" width="100%">

Panelnya menyebut apa yang terjadi dan apa yang harus dilakukan. APD yang tidak dipakai jadi bayangan gelap, dan palang di
layar mengikuti posisi yang dilaporkan ESP32.

<img src="docs/assets/readme/dashboard-rekap.webp" width="100%" alt="Halaman Rekap K3: rak per jam berisi gambar helm dan rompi yang tidak dipakai selama 7 hari, di zona kerja dan gerbang">

Rekap untuk pengawas: jam berapa dan di mana APD paling sering tidak dipakai. Tiap gambar di rak adalah satu
APD yang tidak dipakai.

<details>
<summary><b>Halaman zona</b></summary>
<br>
<img src="docs/assets/readme/dashboard-zona.webp" width="100%" alt="Halaman zona kerja: panel kuning Peringatan 4 detik, rompi tidak dipakai, dan timeline menuju alarm di detik 8">
</details>

<sub>Data contoh dari mode simulasi, bukan hasil lapangan. Orangnya foto stok (<a href="dashboard/ui/contoh/SUMBER.md">sumber</a>).</sub>

## Seberapa bagus modelnya

Hampir setara dengan aturan manual, tapi kalah di sesi rekaman yang baru. Datanya kami rekam sendiri: 3.235 baris dari 28
segmen, dua orang, satu lokasi. Baris "orang yang belum pernah dilihat" cuma bergantian antara dua aktor kami (15 segmen);
orang lain belum pernah diuji.

| Cara menguji (F1 macro) | Aturan manual | Classifier |
|---|---|---|
| Test set yang disisihkan, 7 segmen | **0,822** | 0,790 |
| Tiap segmen bergiliran jadi test set | 0,785 | 0,780 |
| Orang yang belum pernah dilihat model | 0,789 | 0,781 |
| Sesi rekaman yang belum pernah dilihat model | **0,785** | 0,682 |

Angka di tabel dihitung per gambar. Di alat, keputusannya dirata-rata selama 1 detik. Dengan cara itu, saat tiap segmen
bergiliran diuji, classifier mendapat 0,806 dan aturan manual 0,794, tapi selisihnya belum meyakinkan. Di sesi rekaman baru
classifier tetap kalah, 0,727 lawan 0,794.

Di Stage 4 kami membandingkan 22 calon, termasuk model yang sekarang. Tidak ada yang menang meyakinkan, jadi modelnya tidak
diganti. Sekitar 90% kesalahannya terjadi saat hasil YOLO tidak cocok dengan APD yang dipakai: helmnya tidak terdeteksi,
atau rompi yang cuma dipegang terbaca di badan. Jadi yang perlu dibenahi dulu deteksi YOLO-nya, lewat rekaman
yang lebih beragam. Lengkapnya di [evaluasi Stage 4](docs/assets/classifier-stage4/README.md).

## Yang berubah di Stage 4

Di Stage 4 kami membereskan bug dan titik rawan dari uji Stage 3.

| Yang diperbaiki | Sebelum | Sesudah |
|---|---|---|
| Pesan malformed yang bisa membuka palang | 8 dari 32 jenis | **0 dari 32** |
| Palang terbuka dari data lama setelah sambungan putus | 5 dari 5 cara putus | **0 dari 6** |
| Alarm zona yang padam dalam 2 detik | 21 kali | **2 kali** |
| Latency kirim laptop ke laptop, tanpa WiFi (median) | 502 ms, broker publik | **0,6 ms**, broker lokal |
| Umur gambar saat deteksi selesai (median) | 38 ms | **19 ms** |

<sub>Baris 1 dan 2: firmware dijalankan di laptop; palang masih boleh naik dari data yang umurnya paling lama 2 detik.
Baris 3: memutar ulang rekaman uji 10 Desember, termasuk status peringatan. Baris 4: diukur di hari lain
dan dengan cara lain dari 0,42 detik di papan angka, jadi jangan dibandingkan langsung. Baris 5: webcam virtual 30 FPS.</sub>

Dashboard-nya juga dibuat ulang, laptop bisa jadi broker sendiri saat internet putus (baru diuji di laptop), dan firmware-nya
sudah siap untuk LED matrix besar yang bisa dibaca pekerja dari jauh. Layarnya sendiri belum dipasang.

> [!IMPORTANT]
> Firmware Stage 4 **belum diuji di board asli**. Angka di atas dari uji di laptop; cara mengulanginya ada di
> [log pengujian](docs/testing-log.md). Versi yang sudah diuji di rakitan ada di
> [branch `main`](https://github.com/naufalfahrozi/iris-ppe/tree/main).

## Yang sempat bikin repot

- **Palang buka-tutup enam kali untuk satu orang yang patuh.** Confidence model untuk helm hitam naik-turun tepat di
  sekitar threshold. Sekarang keputusannya dirata-rata selama 1 detik.
- **Modelnya menghafal orang, bukan APD.** Dengan 23 fitur, ukuran badan dan posisi berdiri sudah cukup untuk menebak
  segmennya. Setelah enam fitur itu dibuang, F1 di test set naik dari 0,649 ke 0,790.
- **Pesan setengah jadi bisa membuka gerbang.** Satu pesan berisi `{"person_count":1}` tanpa hasil model dianggap
  patuh. Ketemunya baru di Stage 4, saat kami sengaja mengirimi firmware pesan malformed.
- **OLED diam total.** Ternyata cuma satu kabel jumper yang putus.

Cerita lainnya, termasuk laptop yang mati di tengah training, ada di [docs/pelajaran.md](docs/pelajaran.md).

## Yang belum bisa IRIS lakukan

- IRIS alat bantu pengawasan. Prosedur K3 dan petugasnya tetap yang utama.
- Classifier baru belajar dari dua orang di satu lokasi.
- Helm gelap bisa ditolak. Rambut gelap pernah terbaca sebagai helm, jadi IRIS sekarang cuma menerima helm yang terang.
  Pengaman ini bisa dimatikan dengan `--helmet-bright 0`, dan helm gelap sendiri belum diuji.
- Helm motor sekarang ditolak, tapi baru diuji dengan satu helm motor hitam dan satu orang. Warna dan bentuk lain belum.
- Akurasi masih dipengaruhi cahaya, sudut kamera, dan orang yang saling menutupi. Orang yang menempel di belakang orang
  lain (*tailgating*) belum sepenuhnya tertangkap.
- Satu laptop melayani semua titik. Kalau laptopnya mati, gerbang mengunci diri. Tapi kalau listrik alatnya yang
  putus saat palang terbuka, palang tidak bisa menutup sendiri.
- Broker publik tidak punya login. Selama ESP32 memakainya, orang yang tahu topic-nya bisa mengirim pesan palsu. Broker
  lokal menutup celah itu selama menyala; kalau mati, ESP32 kembali ke broker publik. Ini pun baru teruji di laptop.

## Coba sendiri

Mode simulasi cukup satu perintah: tanpa ESP32, kamera, model, atau internet setelah paketnya ter-download (sekitar 60 MB).
Siapkan [Git](https://git-scm.com/) dan [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`), lalu:

```powershell
git clone https://github.com/naufalfahrozi/iris-ppe.git
cd iris-ppe
uv run --python 3.12 --with-requirements requirements-sim.txt streamlit run dashboard/app.py -- --sim
```

Dashboard terbuka di http://localhost:8501 dan memainkan contoh kejadian sendiri.

<details>
<summary><b>Pakai webcam (Windows)</b></summary>
<br>

```powershell
# 1. environment Python, PyTorch menyesuaikan GPU-nya
uv venv --python 3.12 .venv
uv pip install --python .venv torch torchvision --torch-backend=auto
uv pip install --python .venv -r requirements.txt
copy .env.example .env

# 2. bobot YOLO
mkdir models
curl.exe -L -o models/iris-best.pt https://github.com/naufalfahrozi/iris-ppe/releases/download/model-v1/iris-best.pt

# 3. classifier, dilatih dari data di repo ini (sekitar setengah menit)
.venv\Scripts\python training/train_classifier.py

# 4. pembeda helm proyek dan helm motor, mengunduh bobot CLIP dari OpenAI (354 MB)
.venv\Scripts\python training/build_helmet_type.py
```

Langkah 3 menghasilkan `models/ppe-clf.joblib`, model yang sama dengan F1 0,790 di atas. Tanpa file itu sistem kembali ke
aturan manual. Tanpa langkah 4 helm motor ikut dihitung sebagai APD.

Klik dua kali **`start-iris.bat`**, pilih nomor 4, lalu tekan **Kamera dan data** di kanan atas dashboard. Di situ tiap titik
dipilihkan kameranya sendiri, misalnya webcam untuk gerbang dan HP untuk zona. GPU NVIDIA sangat membantu; tanpa itu tetap
jalan di CPU, hanya jauh lebih lambat.

| No | Mode |
|---|---|
| 1 / 2 | Gerbang / zona dengan satu kamera, vision di window sendiri (nama kameranya ditanyakan) |
| 3 | Simulator tanpa kamera (data contoh) |
| 4 | Dashboard, kameranya dipilih di sana |
| 5 | Dashboard mode simulasi |

Launcher juga menanyakan ESP32-nya rakitan fisik atau Wokwi. Di rakitan: pindahkan alat antara
gerbang dan zona dengan tombol **Pindahkan alat ke sini** di dashboard. Di Wokwi: tekan ▶, geser `SOURCE` ke kiri untuk LIVE, lalu `ROLE` ke kiri untuk gerbang atau ke kanan untuk zona.

Menjalankan satu per satu, memakai broker lokal, dan merekam data: [docs/menjalankan.md](docs/menjalankan.md).

</details>

Mau memasang ke ESP32? Mulai dari [`firmware/README.md`](firmware/README.md).

## Hardware

<img src="docs/assets/readme/rakitan.webp" alt="Rakitan IRIS di breadboard dengan label: OLED, buzzer, LED merah hijau kuning, tombol RESET PERSON HELMET VEST, servo SG90, dan kabel ke ESP32" width="100%">

<sub>Rakitan Stage 3. Tiga tombol uji (PERSON, HELMET, VEST) akan dicabut sebelum firmware Stage 4
dipasang, karena pinnya dipakai LED matrix.</sub>

Satu-satunya sensor IRIS adalah kamera. PIR, LDR, DHT11, dan relay dari kit sempat masuk rancangan, lalu kami cabut: tidak
ada yang membantu menjawab "APD-nya dipakai atau tidak?". Cahaya diukur langsung dari gambar kamera. Biaya di luar kit
sampai akhir Stage 3 Rp102.000: servo, kabel jumper, dua rompi, dan elko.

<details>
<summary><b>Komponen dan pin</b></summary>
<br>

| Komponen | Fungsi | Pin ESP32 |
|---|---|---|
| Servo SG90 | palang gerbang | GPIO 19 |
| LED hijau, kuning, merah + resistor | patuh, peringatan, pelanggaran | GPIO 18, 17, 16 |
| Buzzer aktif | alarm (di Wokwi diganti piezo pasif) | GPIO 23 |
| LED matrix MAX7219 32×8 | satu kata besar untuk pekerja (Stage 4, belum dipasang) | DIN 25, CS 26, CLK 27 |
| OLED SSD1306 128×64 (I2C) | rincian untuk petugas | SDA 22, SCL 21 |
| Push button | `RESET`, mute alarm | GPIO 14 |
| Kabel `ROLE` (Stage 3) | ke GND = gerbang, lepas = zona. Di Stage 4 diganti tombol di dashboard | GPIO 32 |
| Elko 16 V | menahan lonjakan arus saat servo bergerak | VIN dan GND, dekat servo |

Nomor pinnya sama dengan [`firmware/src/config.h`](firmware/src/config.h). Panduan dan sketch untuk mengetes komponen satu per
satu ada di [`stage3-hardware/`](stage3-hardware/).

</details>

## Isi repo

| Folder | Isinya |
|---|---|
| [`vision/`](vision/) | kamera, YOLO, fitur, classifier, dan pengirim MQTT |
| [`firmware/`](firmware/) | firmware ESP32, rangkaian Wokwi, dan uji di ESP32 virtual |
| [`dashboard/`](dashboard/) | layar petugas dan rekap K3, mode live dan simulasi |
| [`broker/`](broker/) | broker MQTT lokal, supaya gerbang jalan tanpa internet |
| [`training/`](training/) | training dan evaluasi YOLO dan classifier |
| [`stage3-hardware/`](stage3-hardware/) | tes komponen dan data mentah uji zona |
| [`data/ppe-clf/`](data/ppe-clf/) | dataset classifier: angka saja, tanpa gambar atau wajah |
| [`docs/`](docs/) | desain, log uji, dan panduan |
| [`extras/matrix-art/`](extras/matrix-art/) | Easter egg: isi LED matrix waktu kami istirahat |

Setiap *push* menjalankan tes vision, classifier, dan dashboard, mem-build firmware untuk empat target, lalu mengirimi
firmware pesan malformed di ESP32 virtual. Yang butuh kamera, WiFi, dan alat asli diuji manual. Semua hasilnya, termasuk
yang sempat gagal, ada di [log pengujian](docs/testing-log.md).

## Tim Montblanc

<table>
<tr>
<td align="center" width="50%" valign="top"><a href="https://github.com/naufalfahrozi"><img src="https://github.com/naufalfahrozi.png?size=200" width="110" alt="Foto profil GitHub Naufal Fahrozi"><br><b>Naufal Fahrozi</b></a><br><sub>Project Lead &amp; System Integrator</sub></td>
<td align="center" width="50%" valign="top"><a href="https://github.com/ChristianMahatma"><img src="https://github.com/ChristianMahatma.png?size=200" width="110" alt="Foto profil GitHub Christian Mahatma Bima Alpindo"><br><b>Christian Mahatma Bima Alpindo</b></a><br><sub>Hardware &amp; Embedded Engineer</sub></td>
</tr>
<tr>
<td align="center" width="50%" valign="top"><a href="https://github.com/delima-sitompul"><img src="https://github.com/delima-sitompul.png?size=200" width="110" alt="Foto profil GitHub Tua Delima Sitompul"><br><b>Tua Delima Sitompul</b></a><br><sub>AI &amp; Backend Engineer</sub></td>
<td align="center" width="50%" valign="top"><a href="https://github.com/whateverkmeans"><img src="https://github.com/whateverkmeans.png?size=200" width="110" alt="Foto profil GitHub Kalingga Dwindra Putraka"><br><b>Kalingga Dwindra Putraka</b></a><br><sub>Product &amp; Visual Designer</sub></td>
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

Kode di repo ini dirilis di bawah [GNU AGPL-3.0](LICENSE), mengikuti Ultralytics YOLO. Font di gambar README adalah
[Instrument Sans](dashboard/ui/huruf/instrument-sans-OFL.txt) (OFL 1.1).

<div align="center">
<br>
<sub>Dikerjakan dengan banyak kopi, rompi yang dulu cuma satu, dan laptop yang pernah mati mendadak di tengah training.</sub>
</div>

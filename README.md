<div align="center">

<img src="docs/assets/readme/banner.svg" alt="IRIS: kamera mengecek helm dan rompi pekerja, palang gerbang naik kalau lengkap dan turun lagi saat helm dilepas" width="100%">

<h3>Helm dan rompi dicek kamera. Lengkap, palang naik. Belum lengkap, ditahan dulu.</h3>

<p>
<img src="https://img.shields.io/badge/SIC%20Batch%208-Stage%202%20%C2%B7%20%232%20dari%2088%20tim-f59e0b?style=for-the-badge" alt="SIC Batch 8 Stage 2: peringkat 2 dari 88 tim">
<img src="https://img.shields.io/badge/Stage%204-integrasi%20akhir-38bdf8?style=for-the-badge" alt="Stage 4: integrasi akhir">
</p>

<p>
<a href="https://github.com/NaufalFahrozi/iris-ppe/actions/workflows/ci.yml"><img src="https://github.com/NaufalFahrozi/iris-ppe/actions/workflows/ci.yml/badge.svg" alt="Status CI"></a>
<img src="https://img.shields.io/badge/ESP32-PlatformIO-E7352C?logo=espressif&logoColor=white" alt="ESP32">
<img src="https://img.shields.io/badge/YOLO26m-Ultralytics-111F68" alt="YOLO26m">
<img src="https://img.shields.io/badge/scikit--learn-classifier-F7931E?logo=scikitlearn&logoColor=white" alt="scikit-learn">
<img src="https://img.shields.io/badge/MQTT-TLS-660066?logo=mqtt&logoColor=white" alt="MQTT lewat TLS">
<img src="https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
<img src="https://img.shields.io/badge/Wokwi-simulasi-2D9C6F" alt="Wokwi">
<img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
<img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="Lisensi AGPL-3.0">
</p>

<b>
<a href="https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing">Tonton demo Stage 3</a> ·
<a href="https://drive.google.com/file/d/1giYchnkk2TzmtZAvprm3sBxQMqTbNg5-/view?usp=drive_link">Demo Stage 2</a> ·
<a href="https://wokwi.com/projects/479194485722835969">Jalankan di Wokwi</a> ·
<a href="https://github.com/NaufalFahrozi/iris-ppe/releases/tag/model-v1">Unduh model</a> ·
<a href="#coba-sendiri">Coba sendiri</a> ·
<a href="docs/design.md">Dokumen desain</a>
</b>

</div>

<br>

> **For English readers.** IRIS is a PPE compliance gate we built for Samsung Innovation Campus Batch 8. A webcam
> feeds a fine-tuned YOLO26m detector, a small scikit-learn classifier decides whether each person is actually
> *wearing* their helmet and vest (not just carrying them), and an ESP32 moves the barrier, lights, buzzer and OLED
> over MQTT. The classifier matches our old hand-written rule (macro F1 0.79 vs 0.82) but does not beat it, and we say
> so. The rest of this page is in Indonesian.

## Ceritanya

Di proyek konstruksi, pabrik, atau tambang, aturan memakai Alat Pelindung Diri (APD) seperti helm dan rompi sudah
jelas. Yang susah itu memastikannya setiap hari. Biasanya ada petugas yang mengecek di pintu masuk, dan hasilnya
tergantung siapa yang jaga dan lagi sesibuk apa. Catatannya pun jarang ada.

Kami penasaran: bagaimana kalau yang mengecek itu kamera, lalu sebuah ESP32 kecil yang memutuskan palang boleh naik
atau tidak? Dari situ lahir IRIS. Kami tidak berniat menggantikan petugas K3. IRIS lebih seperti teman jaga yang
tidak capek dan selalu mencatat.

<table>
<tr>
<td width="50%" valign="top">

### Mode gerbang

Kamera dipasang di pintu masuk. Palang cuma naik kalau semua orang yang sedang antre memakai helm dan rompi. Selama
palang terbuka, kamera tetap mengawasi. Kalau ada yang ikut menyelip masuk tanpa APD, palang langsung turun dan
buzzer berbunyi.

</td>
<td width="50%" valign="top">

### Mode zona

Kamera dipasang seperti CCTV di area kerja. Lepas helm sebentar untuk menyeka keringat masih kami maklumi. Lewat
3 detik, LED kuning menyala. Lewat 8 detik, buzzer berbunyi dan kejadiannya tercatat di dashboard. Begitu helmnya
dipakai lagi, semuanya kembali normal dengan sendirinya.

</td>
</tr>
<tr>
<td valign="top">

### Kalau server mati

Server mengirim *heartbeat* setiap detik. Kalau 8 detik tidak ada kabar, ESP32 menganggap ada yang tidak beres:
gerbang dikunci dan OLED menulis `OFFLINE`. Menurut kami, gerbang yang terkunci lebih aman daripada gerbang yang
terbuka tanpa ada yang mengawasi.

</td>
<td valign="top">

### Tanpa rekam wajah

IRIS tidak mengenali wajah dan tidak menyimpan video. Yang lewat jaringan cuma angka dan status: ada berapa orang,
kelasnya apa, dan sudah berapa lama seseorang melanggar.

</td>
</tr>
</table>

## Angka-angkanya

Kami hanya menulis angka yang sudah kami ukur sendiri, lengkap dengan sumbernya. Yang belum ada, kami tulis belum ada.

<table>
<tr>
<td align="center"><h3>#2 dari 88</h3>peringkat tim kami di Stage 2<br><sub>skor rata-rata 91</sub></td>
<td align="center"><h3>0,846</h3>mAP50 di test set publik<br><sub>gambar yang tidak pernah dilihat saat training</sub></td>
<td align="center"><h3>~78 FPS</h3>YOLO26m + ByteTrack di 640 px<br><sub>laptop tim, RTX 4050</sub></td>
</tr>
<tr>
<td align="center"><h3>7 + 4 dari 11</h3>skenario Stage 3 lulus penuh + sebagian<br><sub>rakitan fisik, webcam, helm dan rompi asli; tidak ada yang gagal</sub></td>
<td align="center"><h3>0,42 s</h3>median dari pesan server sampai ESP32 berganti state<br><sub>uji zona 10 Des, sudah termasuk bolak-balik broker publik</sub></td>
<td align="center"><h3>0,79 vs 0,82</h3>F1 classifier Stage 3 vs aturan Stage 2<br><sub>segmen rekaman yang tidak pernah dilihat model</sub></td>
</tr>
</table>

<sub>Sumber: <a href="docs/assets/model/metrics.md">metrik YOLO</a>, <a href="docs/assets/classifier/metrics.md">metrik
classifier</a>, <a href="docs/testing-log.md">log pengujian</a>, dan <a href="stage3-hardware/uji-zona/">data uji
zona</a>. Angka FPS di atas khusus untuk <code>model.track</code>, tanpa tampilan dan MQTT. Pipeline Stage 2 lengkap
sekitar 75 FPS (uji V9). Saat uji zona Stage 3, dengan classifier, jendela anotasi, OBS, dan dashboard di laptop yang
sama, server vision jalan rata-rata 21 FPS. Itu masih cukup, karena keputusan dirata-rata per 1 detik.</sub>

## Wujudnya

<div align="center">

<img src="docs/assets/readme/rakitan-respons.jpg" alt="Rakitan fisik IRIS: palang servo naik dan OLED menulis MASUK, palang turun dan OLED menulis DITOLAK kurang helm, lalu OLED menulis OFFLINE saat server mati" width="100%">

<sub><b>Rakitan fisiknya, 9 Desember 2026.</b> Dari kiri: helm dan rompi lengkap, palang naik dan OLED menulis
<code>MASUK</code>. Helm cuma dipegang, palang tetap turun dan OLED menulis <code>DITOLAK, Kurang: HELM</code>. Server
vision dimatikan, gerbang terkunci dan OLED menulis <code>OFFLINE</code>. Baris kedua OLED selalu menunjukkan kelas dan
keyakinan dari model.</sub>

<img src="docs/assets/readme/rakitan.jpg" alt="Rakitan IRIS di breadboard dengan label: OLED, buzzer, LED merah hijau kuning, tombol RESET PERSON HELMET VEST, servo SG90, dan kabel ke ESP32" width="80%">

<sub><b>Isi breadboard-nya.</b> ESP32 ada di luar bingkai, disambung kabel jumper. Pinnya sama persis dengan simulasi
Wokwi Stage 2, jadi firmware yang sudah teruji langsung bisa dipakai.</sub>

<br><br>

<img src="docs/assets/readme/dashboard-gerbang.png" alt="Halaman gerbang di dashboard IRIS, mode simulasi: gambar kamera di kiri, panel merah Gerbang terkunci dengan helm yang hilang di kanan, dan palang tertutup di bawah" width="100%">

<sub><b>Dashboard untuk petugas, mode simulasi.</b> Panelnya menyebut apa yang terjadi, siapa yang kurang apa, dan apa yang
harus dilakukan. APD yang tidak dipakai jadi bayangan gelap, dan palang di layar mengikuti palang yang asli.</sub>

<img src="docs/assets/readme/dashboard-zona.png" width="49%" alt="Halaman zona kerja: panel kuning Peringatan 4 detik, rompi tidak dipakai, dan garis waktu menuju alarm di detik 8">
<img src="docs/assets/readme/dashboard-rekap.png" width="49%" alt="Halaman Rekap K3: rak per jam berisi gambar helm dan rompi yang tidak dipakai selama 7 hari, di zona kerja dan gerbang">

<sub>Halaman <b>Zona</b> menghitung lama pelanggaran sampai alarm. Halaman <b>Rekap K3</b> menyebut apa yang perlu dicek
pengawas, lengkap dengan catatan dan unduhan CSV, dan halaman <b>Model</b> menunjukkan seberapa sering model salah. Angkanya
data contoh dari mode simulasi, bukan hasil lapangan. Foto orangnya foto stok
(<a href="dashboard/ui/contoh/SUMBER.md">sumber</a>).</sub>

</div>

## Di balik layar

<div align="center">
<img src="docs/assets/readme/architecture.svg" alt="Arsitektur IRIS: webcam ke server vision (YOLO26m, ByteTrack, 17 fitur, classifier scikit-learn), lewat broker MQTT HiveMQ TLS ke ESP32 gerbang, ESP32 zona, dan dashboard Streamlit" width="100%">
</div>

Dari kamera menangkap gambar sampai palang bergerak, kira-kira begini urutannya
([flowchart lengkapnya](docs/design.md#flowchart)):

1. **Kamera melihat.** YOLO26m mencari empat hal di setiap frame: orang, kepala, helm, dan rompi. Modelnya kami
   *fine-tune* dari bobot COCO memakai lima dataset publik. ByteTrack lalu memberi nomor ke setiap orang, supaya kami
   tahu sudah berapa lama orang itu melanggar.
2. **Classifier menimbang.** Posisi dan keyakinan kotak-kotak tadi diringkas menjadi 17 angka per orang. Dari situ,
   classifier scikit-learn menjawab satu pertanyaan: helm dan rompinya benar-benar *dipakai*, atau cuma dibawa? Ada
   tiga kandidat (Decision Tree, Random Forest, dan Logistic Regression), dan yang menang di *cross-validation* yang
   kami pakai. Saat ini yang menang Logistic Regression.
3. **Hasilnya dikirim** lewat MQTT dengan TLS, ke broker di laptop itu sendiri kalau ada, atau ke broker publik,
    sebagai `detection.prediction`, bersama *heartbeat* setiap detik.
4. **ESP32 bertindak.** Di firmware tidak ada tumpukan `if-else` soal APD. ESP32 cukup mencari kelas yang diterima
   di tabel `CLASS_TABLE`, lalu menjalankan baris yang cocok:

| Kelas dari model | Gerbang | Zona | Yang terjadi |
|---|---|---|---|
| `KOSONG` | `IDLE` | `NORMAL` | palang tertutup, LED mati |
| `PATUH` | `GRANTED` | `NORMAL` | servo terbuka 5 detik, LED hijau, bip singkat |
| `TANPA_HELM` | `DENIED` | `WARNING` di detik ke-3, `ALARM` di detik ke-8 | LED merah atau kuning, buzzer, OLED "Kurang: HELM" |
| `TANPA_ROMPI` | `DENIED` | `WARNING` di detik ke-3, `ALARM` di detik ke-8 | LED merah atau kuning, buzzer, OLED "Kurang: ROMPI" |
| `TANPA_APD` | `DENIED` | `ALARM` setelah bertahan 1 detik | LED merah, buzzer, OLED "HELM + ROMPI" |
| *(kelas tak dikenal)* | `DENIED` | `ALARM` | respons paling ketat, untuk berjaga-jaga |

5. **ESP32 melapor balik.** Status dan kejadian dikirim ke broker. Dashboard menampilkannya, dan dari dashboard kamu
   bisa mengirim perintah *reset*.

> **Kenapa repot-repot pakai classifier?** Di Stage 2, "helm dipakai" ditentukan aturan buatan sendiri: tepi atas helm
> harus berada di 20% teratas kotak orang. Di Stage 3, batasnya dipelajari dari rekaman nyata, termasuk orang yang
> menenteng helm atau menyampirkan rompi di bahu. Hasilnya setara dengan aturan lama, belum lebih baik. Selama file
> modelnya belum ada, sistem kembali ke aturan lama.

State machine, format pesan, dan alasan di balik tiap ambang ada di [dokumen desain](docs/design.md).

## Yang baru di Stage 4

Komponen yang bertambah di Stage 4 cuma satu, layar besar untuk pekerja. Selebihnya kami mengejar hal yang bikin sistem ini goyah waktu diuji di Stage 3.

| Yang diperbaiki | Sebelum | Sesudah | Diuji di mana |
|---|---|---|---|
| Pesan rusak yang bisa membuka palang | 8 dari 32 jenis | 0 dari 32 | firmware di laptop |
| Palang terbuka lagi setelah data kamera berhenti | 5 dari 5 cara putus | 0 dari 6 | firmware di laptop |
| Peringatan atau alarm zona yang padam dalam 2 detik | 21 kali | 2 kali | putar ulang rekaman uji 10 Desember |
| Pesan dari laptop sampai diterima (median) | 502 ms, broker publik | 0,6 ms, broker lokal | laptop ke laptop, belum termasuk WiFi |
| Umur gambar saat deteksi YOLO selesai (median) | 38 ms | 19 ms | webcam tiruan 30 FPS |
| Flash firmware, fitur sama | 1.228.825 byte | 1.197.021 byte | hasil build |

Selain itu, dashboard dibuat ulang supaya petugas langsung tahu apa yang terjadi dan apa yang harus dilakukan, dan
gerbang tetap bekerja saat internet putus karena laptop bisa jadi broker sendiri.

> [!IMPORTANT]
> Firmware Stage 4 **belum diuji di board asli**. Angka di atas dari simulasi firmware di laptop, bukan dari rakitan.
> Rincian dan cara mengulanginya ada di [log pengujian](docs/testing-log.md).

## Seberapa bagus modelnya?

Datanya kami rekam sendiri: 3.235 baris dari 28 segmen, dua aktor, satu lokasi. Helm yang tidak dipakai sengaja
ditenteng dan rompinya disampirkan, karena kasus seperti itulah yang menipu aturan lama.

| Cara menguji (F1 macro) | Aturan buatan tangan | Classifier |
|---|---|---|
| Data uji yang disisihkan, 7 segmen | **0,822** | 0,790 |
| Tiap segmen bergiliran jadi data uji | 0,785 | 0,780 |
| Orang yang belum pernah dilihat model | 0,789 | 0,781 |
| Sesi rekaman yang belum pernah dilihat model | **0,785** | 0,682 |

Jadi model setara dengan aturan tangan untuk orang baru, tapi jatuh saat sesi rekamannya baru. Di Stage 4 kami mencoba
22 calon model lain dan tidak ada yang menang meyakinkan, jadi modelnya tidak kami ganti. Sekitar 90% kesalahannya
terjadi saat YOLO sendiri salah melihat helm atau rompi, jadi yang dibutuhkan data yang lebih beragam, bukan model
yang lebih rumit.

Lengkapnya: [evaluasi Stage 4](docs/assets/classifier-stage4/README.md), [hasil Stage 3](docs/hasil-stage3.md),
[metrik YOLO](docs/assets/model/metrics.md), dan [datanya](data/ppe-clf/) (angka saja, tanpa gambar atau wajah).

## Yang kami pelajari dengan cara susah

- **Palang buka-tutup enam kali untuk satu orang yang patuh.** Keyakinan model untuk helm hitam naik-turun tepat di
  sekitar ambang. Sekarang keputusan diambil lewat *voting* selama 1 detik.
- **Modelnya menghafal orang, bukan APD.** Dengan 23 fitur, ukuran badan dan posisi berdiri sudah cukup untuk menebak
  segmennya. Setelah enam fitur itu dibuang, F1 di data uji naik dari 0,649 ke 0,790.
- **Pesan setengah jadi bisa membuka gerbang.** Satu pesan berisi `{"person_count":1}` tanpa hasil model dianggap
  patuh. Ketemunya baru di Stage 4, saat kami sengaja mengirimi firmware pesan rusak.
- **OLED diam total, ternyata cuma satu kabel jumper yang putus.**

Cerita lainnya, termasuk laptop yang mati di tengah training, ada di [docs/pelajaran.md](docs/pelajaran.md).

## Hardware

Satu-satunya sensor IRIS adalah kamera, dan ESP32 cukup mengurus apa yang dilihat dan didengar orang di gerbang. Di
Stage 4 tiga tombol uji dicabut dan pinnya dipakai layar besar untuk pekerja; tombol itu tinggal ada di simulasi Wokwi.
Nomor pin di bawah sama persis dengan [`firmware/src/config.h`](firmware/src/config.h).

| Komponen | Fungsi | Pin ESP32 |
|---|---|---|
| ESP32 DevKit | otak setiap titik: logika, WiFi, MQTT (TLS) | – |
| Servo SG90 | palang gerbang | GPIO 19 |
| LED hijau, kuning, merah + resistor | patuh, peringatan, pelanggaran | GPIO 18, 17, 16 |
| Buzzer aktif | alarm (di Wokwi diganti piezo pasif dengan nada PWM) | GPIO 23 |
| Layar MAX7219 32×8 | satu kata besar untuk pekerja: `SIAP`, `MASUK`, `HELM`, `ROMPI` (Stage 4, belum dipasang) | DIN 25, CS 26, CLK 27 |
| OLED SSD1306 128×64 (I2C) | rincian untuk petugas | SDA 22, SCL 21 |
| Push button | `RESET`, membungkam alarm | GPIO 14 |
| Kabel `ROLE` | ke GND = gerbang, lepas = zona | GPIO 32 |
| Elko 16 V | menahan lonjakan arus saat servo bergerak (rakitan fisik saja) | jalur 5 V (VIN) dekat servo |
| Webcam USB | mata IRIS: sumber gambar untuk server vision | – |

Kit dari Samsung sebenarnya punya PIR, LDR, DHT11, dan relay. Sempat masuk rancangan, lalu kami cabut lagi. Tidak ada satu
pun yang membantu menjawab pertanyaan "APD-nya dipakai atau tidak?", dan memasang komponen cuma karena ada di kit
bukan alasan yang bagus. Cahaya, yang memang memengaruhi akurasi, kami ukur langsung dari gambar kamera
(`frame_brightness`), jadi pengaruhnya tetap bisa dianalisis tanpa sensor tambahan. Servo SG90 justru tidak ada di
kit, jadi kami beli sendiri. Total biaya di luar kit Rp102.000: servo, kabel jumper, dua rompi, dan elko. Panduan
merakitnya, lengkap dengan sketch untuk mengetes komponen satu per satu, ada di [`stage3-hardware/`](stage3-hardware/).

Di rakitan fisik Stage 3, 11 skenario kami uji dengan webcam, helm, dan rompi asli: 7 lulus penuh, 4 sebagian, tidak
ada yang gagal. Daftarnya ada di [docs/hasil-stage3.md](docs/hasil-stage3.md).

<div align="center">
<img src="docs/assets/readme/uji-zona.jpg" alt="Uji mode zona 10 Desember 2026: kartu zona di dashboard dan LED di rakitan berubah dari NORMAL (hijau) ke WARNING di 3,0 detik (kuning) lalu ALARM di 8,0 detik (merah)" width="90%">

<sub><b>Uji mode zona, 10 Desember 2026,</b> dengan dashboard versi Stage 3. Semua 5.107 pesan MQTT-nya kami simpan di
<a href="stage3-hardware/uji-zona/">stage3-hardware/uji-zona/</a>.</sub>
</div>

## Coba sendiri

### Cara paling gampang: launcher (Windows)

Klik dua kali **`start-iris.bat`**, lalu pilih nomornya:

| No | Mode |
|---|---|
| 1 / 2 | Gerbang / zona dengan webcam (helm + rompi) |
| 3 | Simulator tanpa kamera (data contoh) |
| 4 | Dashboard saja (data live dari MQTT) |
| 5 | Dashboard mode simulasi (tanpa internet, ESP32, maupun kamera) |

Launcher akan mengecek venv, model, dan GPU, menyalakan dashboard, lalu menjalankan vision di jendela terpisah. Ia juga
menanyakan ESP32-nya rakitan fisik atau simulasi Wokwi, lalu menampilkan langkahnya. Di rakitan fisik: kabel `ROLE`
(D32) ke GND untuk gerbang atau dilepas untuk zona. Di Wokwi, tekan ▶ lalu geser switch `SOURCE` ke kiri untuk LIVE dan
`ROLE` ke kiri untuk gerbang atau ke kanan untuk zona.

### Pasang dari nol

Yang perlu disiapkan: Windows 10/11, [Git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/)
(`winget install astral-sh.uv`), dan webcam. Kalau ada GPU NVIDIA, jauh lebih enak. Tanpa GPU tetap bisa jalan di
CPU, hanya saja jauh lebih lambat.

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

### Mau lihat dashboard-nya dulu?

```powershell
.venv\Scripts\streamlit run dashboard/app.py -- --sim    # lalu buka http://localhost:8501
```

Mode simulasi membuat data contohnya sendiri, jadi tidak butuh internet, ESP32, kamera, atau model.

Menjalankan bagian satu per satu, memakai broker lokal, merekam data, dan melatih classifier:
[docs/menjalankan.md](docs/menjalankan.md).

## Pengujian

Setiap *push* menjalankan tes otomatis di GitHub: logika vision, classifier, dan dashboard, build firmware untuk empat
target, serta firmware yang dijalankan di ESP32 tiruan dan dikirimi pesan rusak. Yang butuh kamera, WiFi, dan alat asli
tetap kami uji dengan tangan. Semua hasilnya, termasuk yang gagal dulu, ada di [log pengujian](docs/testing-log.md).

## Isi repo

```
iris-ppe/
├── vision/          # YOLO, ByteTrack, fitur, classifier, dan pengirim MQTT (run_vision.py)
├── training/        # training dan evaluasi YOLO, serta training classifier sklearn
├── firmware/        # firmware ESP32 (PlatformIO), rangkaian Wokwi, dan uji otomatis
├── broker/          # broker MQTT lokal di laptop, supaya gerbang jalan tanpa internet
├── dashboard/       # dashboard Streamlit dengan layar buatan sendiri, mode live dan simulasi
├── stage3-hardware/ # panduan rakit fisik, sketch tes komponen, dan uji mode zona (skrip + data)
├── data/ppe-clf/    # tempat CSV rekaman dataset classifier (tanpa gambar atau wajah)
├── docs/            # desain, log uji, kontribusi, dan aset laporan
└── start-iris.bat   # launcher menu untuk Windows
```

## Orang-orang di balik IRIS

<table>
<tr>
<td align="center" width="25%" valign="top"><a href="https://github.com/NaufalFahrozi"><img src="https://github.com/NaufalFahrozi.png?size=200" width="96" alt="Foto profil GitHub Naufal Fahrozi"><br><b>Naufal Fahrozi</b></a><br><sub>Project Lead &amp; System Integrator</sub><br><br><sub>Merancang arsitektur dan menyambungkan semuanya, dari kamera sampai palang.</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/ChristianMahatma"><img src="https://github.com/ChristianMahatma.png?size=200" width="96" alt="Foto profil GitHub Christian Mahatma Bima Alpindo"><br><b>Christian Mahatma Bima Alpindo</b></a><br><sub>Hardware &amp; Embedded Engineer</sub><br><br><sub>Rangkaian, pemetaan GPIO, dan firmware ESP32. Di Stage 3 merakit dan menyolder hardware fisiknya, sekaligus jadi aktor A.</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/delima-sitompul"><img src="https://github.com/delima-sitompul.png?size=200" width="96" alt="Foto profil GitHub Tua Delima Sitompul"><br><b>Tua Delima Sitompul</b></a><br><sub>AI &amp; Backend Engineer</sub><br><br><sub>Dataset, training YOLO, pipeline vision, dan dashboard. Di Stage 3 merekam dataset dan melatih classifier-nya.</sub></td>
<td align="center" width="25%" valign="top"><a href="https://github.com/whateverkmeans"><img src="https://github.com/whateverkmeans.png?size=200" width="96" alt="Foto profil GitHub Kalingga Dwindra Putraka"><br><b>Kalingga Dwindra Putraka</b></a><br><sub>Product &amp; Visual Designer</sub><br><br><sub>Logo IRIS, diagram, tata letak laporan, dan video demo. Di Stage 3 juga jadi aktor B.</sub></td>
</tr>
</table>

Kami tim Montblanc dari Universitas Mulawarman, Samarinda, dan IRIS kami kerjakan untuk **Samsung Innovation Campus
Batch 8**. Hampir semuanya dikerjakan bareng di satu laptop. Rincian siapa mengerjakan apa ada di
[docs/contributions.md](docs/contributions.md).

## Yang belum bisa IRIS lakukan

- IRIS alat bantu pengawasan. Prosedur K3 dan petugasnya tetap yang utama.
- Classifier baru belajar dari dua orang di satu lokasi. Topi biasa dan baju oranye belum pernah direkam.
- Akurasi masih dipengaruhi cahaya, sudut kamera, dan orang yang saling menutupi. Orang yang menempel di belakang orang
  lain (*tailgating*) belum sepenuhnya tertangkap.
- Satu laptop melayani semua titik. Kalau laptopnya mati, gerbang terkunci, bukan terbuka.
- Broker publik tidak punya login. Selama ESP32 memakainya, orang yang tahu topic-nya bisa mengirim pesan palsu. Broker
  lokal menutup celah itu, tapi baru teruji di laptop.
- Firmware Stage 4 belum diuji di board asli.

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

Kode di repo ini dirilis di bawah [GNU AGPL-3.0](LICENSE), mengikuti Ultralytics YOLO.

<div align="center">
<br>
<sub>Dikerjakan dengan banyak kopi, rompi yang dulu cuma satu, dan laptop yang pernah mati mendadak di tengah training. 🦺</sub>
</div>

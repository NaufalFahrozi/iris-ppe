<div align="center">

<img src="docs/assets/readme/banner.svg" alt="IRIS: kamera mengecek helm dan rompi pekerja, palang gerbang naik kalau lengkap dan turun lagi saat helm dilepas" width="100%">

<h3>Helm dan rompi dicek kamera. Lengkap, palang naik. Belum lengkap, ditahan dulu.</h3>

<p>
<img src="https://img.shields.io/badge/SIC%20Batch%208-Stage%202%20%C2%B7%20%232%20dari%2088%20tim-f59e0b?style=for-the-badge" alt="SIC Batch 8 Stage 2: peringkat 2 dari 88 tim">
<img src="https://img.shields.io/badge/Stage%203-classifier%20%2B%20rakitan%20fisik-38bdf8?style=for-the-badge" alt="Stage 3: classifier dan rakitan fisik">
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
> *wearing* their helmet and vest (not just carrying them), and the verdict travels over MQTT (TLS) to an ESP32 that
> moves a servo barrier, LEDs, a buzzer and an OLED screen. Our Stage 2 (IoT) entry placed #2 of 88 teams. In Stage 3
> (AI) we built it on a real breadboard and trained the classifier on 3,235 rows we recorded ourselves: it scores a
> macro F1 of 0.79, while our old hand-written Stage 2 rule scores 0.82 on the same test set. So it matches the rule,
> it doesn't beat it yet, and we say so. The rest of this page is in Indonesian, but the pictures should carry you
> through.

---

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

<img src="docs/assets/readme/dashboard-sim.png" alt="Halaman gerbang di dashboard IRIS, mode simulasi: papan merah Gerbang terkunci, Helm tidak dipakai, lalu empat langkah dari kamera sampai ESP32" width="100%">

<sub><b>Dashboard Streamlit, mode simulasi.</b> Papan di atas menjawab apa yang terjadi dan kenapa. Di bawahnya jalan
ceritanya: apa yang dilihat kamera, ciri yang mendorong keputusan, tebakan model, lalu apa yang dijalankan ESP32.</sub>

<img src="docs/assets/readme/dashboard-zona.png" width="49%" alt="Halaman zona kerja: papan kuning Peringatan, Rompi tidak dipakai, dengan hitungan detik menuju alarm">
<img src="docs/assets/readme/dashboard-riwayat.png" width="49%" alt="Halaman Riwayat: grafik kepatuhan, pelanggaran, kelas dari model, dan cahaya kamera">

<sub>Halaman <b>Zona kerja</b> menghitung detik menuju alarm. Halaman <b>Riwayat</b> dan <b>Rekap K3</b> merangkum
pelanggaran untuk pengawas, lengkap dengan unduhan CSV. Angka di gambar ini data contoh dari mode simulasi, bukan hasil
lapangan.</sub>

<br><br>

<img src="docs/assets/readme/oled-gate-granted.png" width="19%" alt="OLED: MASUK, APD lengkap">
<img src="docs/assets/readme/oled-gate-denied.png" width="19%" alt="OLED: DITOLAK, kurang helm dan rompi">
<img src="docs/assets/readme/oled-zone-warning.png" width="19%" alt="OLED: AWAS, kurang helm, durasi 3 detik">
<img src="docs/assets/readme/oled-zone-alarm.png" width="19%" alt="OLED: ALARM, kurang helm, durasi 8 detik">
<img src="docs/assets/readme/oled-gate-fault.png" width="19%" alt="OLED: OFFLINE, gerbang terkunci">

<sub><b>Layar OLED di simulasi Wokwi Stage 2</b>, tampilan yang sama dengan rakitan fisik. Dari kiri: boleh masuk, ditolak, peringatan
di detik ke-3, alarm di detik ke-8, dan server mati.</sub>

<br><br>

<img src="docs/assets/irisan1/wokwi-circuit.png" alt="Rangkaian ESP32 di Wokwi: input di kiri (switch, tombol), output di kanan (buzzer, OLED, LED, servo)" width="60%">

<sub><b>Rangkaian di Wokwi.</b> Input di kiri, output di kanan. Satu ESP32 bisa jadi gerbang atau zona, tergantung
switch <code>ROLE</code>. Switch <code>SOURCE</code> memilih data dari kamera (lewat MQTT) atau dari tombol uji.
<a href="https://wokwi.com/projects/479194485722835969">Bisa kamu jalankan langsung di browser.</a></sub>

</div>

## Di balik layar

<div align="center">
<img src="docs/assets/readme/architecture.svg" alt="Arsitektur IRIS: webcam ke server vision (YOLO26m, ByteTrack, 17 fitur, classifier scikit-learn), lewat broker MQTT HiveMQ TLS ke ESP32 gerbang, ESP32 zona, dan dashboard Streamlit" width="100%">
</div>

Dari kamera menangkap gambar sampai palang bergerak, kira-kira begini urutannya:

1. **Kamera melihat.** YOLO26m mencari empat hal di setiap frame: orang, kepala, helm, dan rompi. Modelnya kami
   *fine-tune* dari bobot COCO memakai lima dataset publik. ByteTrack lalu memberi nomor ke setiap orang, supaya kami
   tahu sudah berapa lama orang itu melanggar.
2. **Classifier menimbang.** Posisi dan keyakinan kotak-kotak tadi diringkas menjadi 17 angka per orang. Dari situ,
   classifier scikit-learn menjawab satu pertanyaan: helm dan rompinya benar-benar *dipakai*, atau cuma dibawa? Ada
   tiga kandidat (Decision Tree, Random Forest, dan Logistic Regression), dan yang menang di *cross-validation* yang
   kami pakai. Saat ini yang menang Logistic Regression.
3. **Hasilnya dikirim** lewat MQTT dengan TLS sebagai `detection.prediction`, bersama *heartbeat* setiap detik.
4. **ESP32 bertindak.** Di firmware tidak ada tumpukan `if-else` soal APD. ESP32 cukup mencari kelas yang diterima
   di tabel `CLASS_TABLE`, lalu menjalankan baris yang cocok:

| Kelas dari model | Gerbang | Zona | Yang terjadi |
|---|---|---|---|
| `KOSONG` | `IDLE` | `NORMAL` | palang tertutup, LED mati |
| `PATUH` | `GRANTED` | `NORMAL` | servo terbuka 5 detik, LED hijau, bip singkat |
| `TANPA_HELM` | `DENIED` | `WARNING` di detik ke-3, `ALARM` di detik ke-8 | LED merah atau kuning, buzzer, OLED "Kurang: HELM" |
| `TANPA_ROMPI` | `DENIED` | `WARNING` di detik ke-3, `ALARM` di detik ke-8 | LED merah atau kuning, buzzer, OLED "Kurang: ROMPI" |
| `TANPA_APD` | `DENIED` | langsung `ALARM` | LED merah, buzzer, OLED "HELM + ROMPI" |
| *(kelas tak dikenal)* | `DENIED` | `ALARM` | respons paling ketat, untuk berjaga-jaga |

5. **ESP32 melapor balik.** Status dan kejadian dikirim ke broker. Dashboard menampilkannya, dan dari dashboard kamu
   bisa mengirim perintah *reset*.

> **Kenapa repot-repot pakai classifier?** Di Stage 2, kami menentukan "helm dipakai" dengan aturan buatan sendiri:
> tepi atas helm harus berada di 20% teratas kotak orang. Angka 20% itu kami tetapkan sendiri setelah beberapa kali
> uji. Di Stage 3, batasnya dipelajari classifier dari rekaman nyata, termasuk orang yang menenteng helm atau
> menyampirkan rompi di bahu. Hasilnya belum lebih baik dari aturan lama, tapi juga tidak kalah jauh (lihat
> [Hasil Stage 3](#hasil-stage-3)). Selama file modelnya belum ada, pipeline kembali ke aturan lama
> (`model = "rule"`), jadi sistemnya tetap jalan.

<details>
<summary><b>State machine ESP32</b></summary>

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

Tombol `RESET` di board dan tombol *Reset alarm* di dashboard hanya membungkam buzzer. Palangnya tetap tertutup.
Penjelasan lengkapnya ada di [docs/design.md](docs/design.md) bagian 4.

</details>

<details>
<summary><b>Topik dan payload MQTT</b></summary>

<br>

Prefix bawaannya `sic8-montblanc/iris` dan bisa diganti lewat env `MQTT_TOPIC_PREFIX`. Broker yang kami pakai
publik dan dipakai banyak orang, jadi prefix ini sekadar supaya topik kami tidak bertabrakan dengan milik orang lain.
Prefix ini bukan pengaman.

| Topik | Arah | Isi |
|---|---|---|
| `<prefix>/<node>/detection` | server ke ESP32 dan dashboard | orang yang terdeteksi, `prediction` dari classifier, dan `frame_brightness` (kecerahan gambar kamera) |
| `<prefix>/<node>/status` | ESP32 ke dashboard | mode, state, palang, APD yang kurang, kelas yang sedang dijalankan |
| `<prefix>/<node>/event` | ESP32 ke dashboard | `granted`, `denied`, `warning`, `alarm`, `cleared`, `fault`, `recovered` |
| `<prefix>/<node>/override` | dashboard ke ESP32 | `{"cmd":"reset"}` |
| `<prefix>/<node>/explain` | server ke dashboard | ciri yang paling mendorong keputusan model (opsional) |
| `<prefix>/server/heartbeat` | server ke ESP32 | `{"ts":...}` setiap detik |

Contoh isi `prediction` di dalam payload `detection`:

```json
"prediction": {
  "cls": "TANPA_HELM", "conf": 0.91, "model": "logistic_regression", "violation_s": 3.5,
  "probs": {"PATUH": 0.05, "TANPA_APD": 0.03, "TANPA_HELM": 0.91, "TANPA_ROMPI": 0.01}
}
```

Format semua payload ada di [docs/design.md](docs/design.md) bagian 5.

</details>

## Hasil Stage 3

Datanya kami rekam sendiri pada 9 Desember 2026 di area luar Perpustakaan Universitas Mulawarman, di titik yang sama
dengan kamera gerbang. Christian dan Kalingga bergantian jadi aktor, yang lain memegang laptop dan menekan tombol label. Helm yang tidak dipakai sengaja ditenteng atau
dikepit, rompinya disampirkan di bahu, karena kasus seperti itulah yang bisa menipu aturan Stage 2.

| | |
|---|---|
| Data bersih | **3.235 baris** dari 28 segmen rekaman (mentah 3.242) |
| Per kelas | PATUH 999 · TANPA_HELM 808 · TANPA_ROMPI 748 · TANPA_APD 680 |
| Kondisi | 2 aktor, 2 set helm dan rompi (warna rompi beda), 1 lokasi, 2 kondisi cahaya: lampu nyala dan sebagian dimatikan |
| Split | per segmen, bukan per baris: 21 segmen (2.521 baris) untuk train, 7 segmen (714 baris) untuk test |
| Fitur | 17 angka per orang dari hasil YOLO (posisi dan keyakinan helm, rompi, kepala, relatif terhadap badan) |

Kenapa split per segmen? Frame yang berurutan dari satu klip hampir kembar. Kalau dibagi acak, model seperti melihat
bocoran soal ujian. Dengan split per segmen, satu klip utuh selalu ada di train atau di test, tidak pernah di keduanya.

| Model (data test) | F1 macro | Akurasi |
|---|---|---|
| Decision Tree | 0,582 | 0,587 |
| Random Forest | 0,725 | 0,738 |
| **Logistic Regression** (dipakai) | **0,790** | **0,808** |
| Aturan geometri Stage 2 (pembanding) | 0,822 | 0,839 |

Model dipilih dari skor *cross-validation* di data train (0,756), bukan dari skor test. Sebagai cek kedua, kami
menjalankan uji *leave-one-segment-out*: setiap segmen bergiliran jadi data uji, jadi seluruh 3.235 baris pernah
diuji. Hasilnya model 0,780, aturan 0,785. Kesimpulan jujurnya: **dengan data ini, model setara dengan aturan buatan
tangan, belum lebih baik.** Bedanya, model sampai ke angka itu tanpa satu pun ambang yang kami tulis sendiri.

<div align="center">
<img src="docs/assets/classifier/confusion_matrix.png" width="49%" alt="Confusion matrix Logistic Regression di data test">
<img src="docs/assets/classifier/confusion_matrix_rule.png" width="49%" alt="Confusion matrix aturan geometri Stage 2 di data test yang sama">

<sub>Kiri: Logistic Regression. Kanan: aturan Stage 2 di data test yang sama. Titik lemah model ada di baris bawah:
dari 146 baris TANPA_APD, cuma 74 yang benar, 40 dikira TANPA_HELM (recall 0,51).</sub>
</div>

<br>

**Kenapa cuma 17 fitur, padahal yang dicatat 23?** Enam fitur sisanya menggambarkan orangnya, bukan APD-nya: ukuran
badan, posisi kaki di frame, keyakinan deteksi orang, dan kecerahan area badan. Dengan hanya dua aktor, angka-angka
itu lebih menandai siapa berdiri di mana dan di bawah lampu apa. Modelnya jadi menghafal segmen. Setelah enam fitur
itu dibuang, F1 *leave-one-segment-out* naik dari 0,751 ke 0,780, dan F1 di data test dari 0,649 ke 0,790. Keenamnya
tetap dicatat di CSV ([`vision/features.py`](vision/features.py), `MODEL_FEATURES`).

**Pengaruh cahaya.** Cahaya kami ukur dari gambar kamera (`frame_brightness`), bukan dari sensor. Data test dibagi
tiga kelompok sama besar menurut kecerahannya:

| Cahaya kamera | Akurasi model | Akurasi aturan Stage 2 |
|---|---|---|
| redup (9–57%) | 0,731 | 0,765 |
| sedang (57–59%) | 0,903 | 0,933 |
| terang (59–64%) | 0,790 | 0,819 |

Saat lampu sebagian dimatikan, model dan aturan turun dengan pola yang sama. Kelompok sedang dan terang sama-sama
lampu nyala dan cuma beda beberapa persen kecerahan, jadi selisih di antara keduanya lebih mungkin karena segmennya,
bukan cahayanya.

Semua angka, grafik, dan perbandingan ketiga model ada di
[docs/assets/classifier/metrics.md](docs/assets/classifier/metrics.md). Data rekamannya (CSV, tanpa gambar dan
wajah) ada di [data/ppe-clf/](data/ppe-clf/), jadi angkanya bisa kamu hitung ulang sendiri.

## Yang kami pelajari dengan cara susah

Bagian seperti ini jarang masuk README. Padahal, dari sinilah sebagian besar keputusan desain IRIS datang. Semuanya
tercatat di [log pengujian](docs/testing-log.md).

- **Palang buka-tutup enam kali.** Waktu diuji dengan video, keyakinan model untuk helm hitam naik-turun di antara
  0,16 dan 0,36, pas di sekitar ambang. Hasilnya, palang buka-tutup enam kali untuk satu orang yang sebenarnya patuh.
  Sekarang keputusan diambil lewat *voting* selama 1 detik. (uji V2)
- **Helmnya terdeteksi, tapi dianggap tidak dipakai.** Saat pekerja berdiri sangat dekat dengan kamera, kotak helm
  membungkus seluruh kepala, sehingga titik tengahnya jatuh di luar area kepala. Keyakinannya 0,87, tapi hasilnya
  tetap "tanpa helm". Aturannya kami ganti supaya melihat tepi atas helm. (uji V10)
- **Benda merah dikira orang.** Sebuah benda merah di pinggir frame sempat terdeteksi sebagai orang selama kurang dari
  sedetik dan ikut dihitung sebagai pelanggar. Sekarang seseorang baru dihitung setelah terlacak minimal 1 detik.
  (uji V11)
- **Broker publik kadang telat.** Sesekali jeda jaringan lebih dari 5 detik, cukup untuk memicu `FAULT` palsu. Batas
  fail-safe kami naikkan menjadi 8 detik. (uji V6)
- **Rompi susah dikenali.** Di training pertama, AP50 rompi di validasi SH17 cuma 0,33. Setelah kami menambah empat
  dataset publik, angkanya naik ke 0,51, dan di test set publik mencapai 0,93.
  ([metrik model](docs/assets/model/metrics.md))
- **Laptopnya mati mendadak.** Percobaan training dengan batch 8 membuat laptop mati total di tengah validasi. Kami
  turun ke batch 4, mencatat suhu dan daya GPU selama training, dan memastikan charger tercolok dengan kencang.
- **Modelnya menghafal orang, bukan APD.** Model pertama di Stage 3 memakai 23 fitur dan skornya di data test cuma
  0,649. Ternyata ukuran badan dan posisi berdiri sudah cukup untuk menebak segmen mana yang sedang dilihat. Enam
  fitur itu kami keluarkan dari model. (lihat [Hasil Stage 3](#hasil-stage-3))
- **ESP32 tidak mau masuk hotspot.** Hotspot HP ternyata di 5 GHz dengan WPA3, sedangkan ESP32 cuma bisa 2,4 GHz.
  Setelah hotspot dipindah ke 2,4 GHz WPA2, ESP32 langsung tersambung.
- **OLED-nya diam total.** Penyebabnya ternyata bukan modulnya, tapi satu kabel jumper yang rusak. Setelah kabelnya
  diganti, OLED langsung jalan.
- **Alarm zona putus-sambung.** Di uji zona, orang yang sesaat hilang dari deteksi dianggap sudah selesai melanggar.
  29 dari 43 event `cleared` ternyata karena itu, bukan karena orangnya patuh lagi. Belum kami ubah di firmware, tapi
  kami catat apa adanya (lihat [Hardware](#hardware)).
- **Programnya membuka kamera yang salah.** Begitu HP disambungkan sebagai kamera kedua untuk merekam rangkaian, nomor
  webcam bergeser dan vision malah membuka kamera HP. Sekarang nomor `--source` kami cek dulu sebelum mulai.

## Hardware

Rakitannya sengaja kami jaga tetap sama dengan Stage 2. Satu-satunya sensor IRIS adalah kamera, dan ESP32 cukup
mengurus apa yang dilihat dan didengar orang di gerbang. Nomor pin di bawah sama persis dengan
[`firmware/src/config.h`](firmware/src/config.h).

| Komponen | Fungsi | Pin ESP32 |
|---|---|---|
| ESP32 DevKit | otak setiap titik: logika, WiFi, MQTT (TLS) | – |
| Servo SG90 | palang gerbang | GPIO 19 |
| LED hijau, kuning, merah + resistor | patuh, peringatan, pelanggaran | GPIO 18, 17, 16 |
| Buzzer aktif | alarm (di Wokwi diganti piezo pasif dengan nada PWM) | GPIO 23 |
| OLED SSD1306 128×64 (I2C) | status dan APD yang kurang | SDA 22, SCL 21 |
| Push button ×4 | tombol uji `PERSON`, `HELMET`, `VEST`, dan `RESET` untuk supervisor | GPIO 25, 26, 27, 14 |
| Slide switch ×2 | `ROLE` (gerbang/zona) dan `SOURCE` (live/uji); di rakitan fisik cukup kabel jumper ke GND | GPIO 32, 33 |
| Elko 16 V | menahan lonjakan arus saat servo bergerak (rakitan fisik saja) | jalur 5 V (VIN) dekat servo |
| Webcam USB | mata IRIS: sumber gambar untuk server vision | – |

Kit dari Samsung sebenarnya punya PIR, LDR, DHT11, dan relay. Sempat masuk rancangan, lalu kami cabut lagi. Tidak ada satu
pun yang membantu menjawab pertanyaan "APD-nya dipakai atau tidak?", dan memasang komponen cuma karena ada di kit
bukan alasan yang bagus. Cahaya, yang memang memengaruhi akurasi, kami ukur langsung dari gambar kamera
(`frame_brightness`), jadi pengaruhnya tetap bisa dianalisis tanpa sensor tambahan. Servo SG90 justru tidak ada di
kit, jadi kami beli sendiri. Total biaya di luar kit Rp102.000: servo, kabel jumper, dua rompi, dan elko. Panduan
merakitnya, lengkap dengan sketch untuk mengetes komponen satu per satu, ada di [`stage3-hardware/`](stage3-hardware/).

**Yang sudah kami uji di board asli** (5, 9, dan 10 Desember 2026, webcam USB, helm dan rompi sungguhan):

- **Patuh, palang naik.** Orang dengan helm dan rompi dikenali `PATUH` lewat kamera, servo membuka palang, LED hijau
  menyala, lalu palang menutup sendiri setelah 5 detik.
- **Helm cuma dipegang, ditolak.** Palang tetap tertutup, buzzer berbunyi, dan OLED menulis APD yang kurang: helm.
- **Server dimatikan, gerbang terkunci.** Sekitar 8 detik kemudian ESP32 masuk `FAULT`, palang terkunci, OLED menulis
  `OFFLINE`. Begitu server hidup lagi, ESP32 pulih sendiri.
- **Dua orang, satu tanpa rompi.** Palang tetap tertutup. Kalau orang kedua masuk saat palang sedang terbuka, palang
  turun dalam 1 detik.
- **Servo tidak bikin ESP32 restart.** Servo dapat 5 V dari pin `VIN` dengan elko 16 V di dekatnya, dan selama
  pengujian ESP32 tidak pernah reset saat palang bergerak.
- **Mode zona.** Helm dilepas, LED kuning menyala di detik ke-3,0–3,2, lalu LED merah dan buzzer di detik ke-8,0–8,1.
  Helm dipakai lagi, kembali `NORMAL`. Pelanggaran di bawah 3 detik diabaikan.

<div align="center">
<img src="docs/assets/readme/uji-zona.jpg" alt="Uji mode zona 10 Desember 2026: kartu zona di dashboard dan LED di rakitan berubah dari NORMAL (hijau) ke WARNING di 3,0 detik (kuning) lalu ALARM di 8,0 detik (merah)" width="90%">

<sub><b>Uji mode zona, 10 Desember 2026.</b> Kartu zona di dashboard (atas) dan LED di rakitan (bawah) saat helm
dilepas. Semua 5.107 pesan MQTT selama ±15 menit uji kami simpan di
<a href="stage3-hardware/uji-zona/">stage3-hardware/uji-zona/</a>, lengkap dengan skrip untuk menghitung ulang
angkanya.</sub>
</div>

Uji zona juga menunjukkan kelemahannya. Karena posisi kamera, orang beberapa kali hilang sesaat dari deteksi, dan ESP32
menganggap area yang terbaca `KOSONG` sebagai tanda pelanggaran selesai. Selain itu, `TANPA_APD` langsung memicu alarm
tanpa ambang, jadi orang yang baru masuk frame (helm dan rompinya belum terlihat) sempat membunyikan alarm sesaat.
Keduanya belum kami ubah di firmware; catatannya ada di [hasil uji zona](stage3-hardware/uji-zona/README.md).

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
menanyakan ESP32-nya rakitan fisik atau simulasi Wokwi, lalu menampilkan langkahnya. Di rakitan fisik: kabel `SOURCE`
(D33) ke GND untuk LIVE, kabel `ROLE` (D32) ke GND untuk gerbang atau dilepas untuk zona. Di Wokwi, tekan ▶ lalu geser
switch `SOURCE` ke kiri untuk LIVE dan `ROLE` ke kiri untuk gerbang atau ke kanan untuk zona.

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

### Menjalankan semuanya

```powershell
# 1. Dashboard (data live dari MQTT)
.venv\Scripts\streamlit run dashboard/app.py

# 2. Server vision: webcam, YOLO, classifier, lalu kirim ke MQTT
#    --source = nomor kamera (0 = kamera bawaan; di laptop tim, webcam USB = 1).
#    Nomornya bisa bergeser kalau ada kamera lain yang tersambung, misalnya HP jadi webcam (di laptop tim jadi 2).
#    Tambahkan --preview-port 8765 kalau gambar kamera mau tampil di dashboard (hanya di laptop ini).
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show

# 3. ESP32: buka proyek Wokwi, tekan ▶, tunggu "[MQTT] connected", lalu geser SOURCE ke LIVE.
#    Untuk rakitan fisik (dari folder firmware/): salin src/secrets.example.h jadi src/secrets.h,
#    isi nama dan password WiFi (harus 2,4 GHz dan WPA2; ESP32 tidak bisa 5 GHz), lalu:
pio run -e esp32dev -t upload
pio device monitor
```

### Melatih classifier dari data sendiri (Stage 3)

Cukup tiga langkah. Panduan lengkapnya, termasuk pembagian babak rekaman, ada di
[docs/panduan-rekam-dataset.md](docs/panduan-rekam-dataset.md).

```powershell
# 1. Rekam. Tombol 1-4 = label (PATUH / TANPA_HELM / TANPA_ROMPI / TANPA_APD), 0 = jeda.
#    Tambahkan --no-mqtt kalau cuma mau merekam tanpa menyambung ke broker.
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --log-csv data/ppe-clf/raw/sesi01.csv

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
| Uji logika ESP32 di Wokwi (mode tombol) | `.venv\Scripts\python firmware/test/run_tests.py` |
| Uji end-to-end MQTT di Wokwi | `.venv\Scripts\python firmware/test/mqtt_e2e.py gate` / `zone` |
| Build firmware versi Wokwi | `cd firmware` lalu `pio run -e wokwi` |
| Ekspor proyek wokwi.com | `.venv\Scripts\python firmware/export_wokwi_web.py`, lalu tempel isi `firmware/wokwi-web/` ke editor |
| Unit test vision (21 tes) | `.venv\Scripts\python vision/test_compliance.py` dan `vision/test_features.py` |
| Pakai aturan geometri saja, sebagai pembanding | tambahkan `--no-classifier` di `run_vision.py` |
| Helm atau rompi susah terdeteksi | tambahkan `--conf-helmet 0.2 --conf-vest 0.3` |

Panduan uji dan demo langkah demi langkah ada di [docs/demo-runbook.md](docs/demo-runbook.md).

Satu hal yang perlu diingat: satu node cukup dilayani **satu** server vision. Kalau dua laptop sama-sama menjalankan
`--node gate1`, ESP32 akan menerima dua aliran deteksi yang saling bertentangan. Laptop lain cukup membuka dashboard
(boleh banyak sekaligus) atau memakai node lain, misalnya `--node zoneA`.

</details>

## Pengujian

Setiap bagian kami uji dulu sebelum lanjut ke bagian berikutnya. Semua hasilnya, termasuk yang baru lulus setelah
diperbaiki, kami catat di [docs/testing-log.md](docs/testing-log.md).

| ID | Skenario | Hasil |
|---|---|---|
| T1 | Satu orang dengan APD lengkap di gerbang | ✅ palang terbuka, LED hijau, `GRANTED` |
| T2 | Satu orang tanpa rompi | ✅ palang tertutup, buzzer berbunyi, OLED "Kurang: ROMPI" |
| T3 | Server vision dimatikan | ✅ `FAULT`, gerbang terkunci, OLED "OFFLINE" |
| T4 | Dua orang, salah satunya tidak patuh | ✅ palang tetap tertutup |
| T5 | Pelanggar masuk saat palang sedang terbuka | ✅ palang turun dan alarm berbunyi |
| T6 | Di zona, helm dilepas makin lama | ✅ diabaikan, lalu `WARNING` di 3,1 s, `ALARM` di 8,4 s, dan reset saat patuh lagi |

<sub>Enam skenario di atas diuji resmi di Stage 2 memakai webcam, helm, dan rompi asli. Buktinya ada di video demo
dan <code>docs/assets/demo/events-rekaman.csv</code>. Di luar itu masih ada 8 uji logika di Wokwi, 10 uji end-to-end
MQTT, 13 uji pipeline vision, 5 uji dashboard, dan 21 unit test. Firmware di-build untuk dua target,
<code>esp32dev</code> dan <code>wokwi</code>.</sub>

Di Stage 3, skenarionya kami ulang di rakitan fisik dengan classifier yang sudah dilatih (5, 9, dan 10 Desember):

| ID | Skenario | Hasil |
|---|---|---|
| S1–S2 | Area kosong, lalu satu orang dengan APD lengkap | ✅ `KOSONG` palang tertutup; `PATUH` palang naik 5 detik |
| S3–S4 | Helm dipegang / rompi dipegang | 🟡 ditolak dengan APD yang benar di OLED; topi biasa dan rompi disampirkan belum diuji |
| S5 | Helm dan rompi sama-sama dilepas | ✅ `TANPA_APD`, ditolak |
| S6–S7 | Patuh lalu melepas rompi; dua orang; pelanggar masuk saat palang terbuka | ✅ palang tetap tertutup atau langsung menutup (1–2 detik) |
| S8 | Mode zona, helm dilepas makin lama | ✅ `WARNING` di 3,0–3,2 s, `ALARM` di 8,0–8,1 s |
| S9 | Lampu sebagian dimatikan | 🟡 akurasi redup 0,731 dari data rekaman; belum diuji live |
| S10 | Dashboard mode Live dan Simulasi | 🟡 keduanya jalan; skenario internet diputus belum diuji |
| S11 | Server vision dimatikan | ✅ `FAULT` ±8 detik, OLED `OFFLINE`, pulih sendiri |

<sub>Totalnya 7 lulus penuh, 4 sebagian, tidak ada yang gagal. Detail, bukti, dan log event ada di
<a href="docs/testing-log.md">docs/testing-log.md</a> dan <a href="docs/assets/stage3/">docs/assets/stage3/</a>.</sub>

## Sampai mana sekarang

**Stage 2 · IoT: Device & Hardware Discovery.** Selesai, dan kami di peringkat 2 dari 88 tim.
- [x] Gerbang dan monitoring zona tersambung dari kamera sampai aktuator
- [x] Fail-safe *heartbeat*, eskalasi berdasarkan durasi, timer per orang
- [x] YOLO26m dilatih dengan 5 dataset publik, dirilis sebagai [`model-v1`](https://github.com/NaufalFahrozi/iris-ppe/releases/tag/model-v1)
- [x] Simulasi Wokwi, dashboard, laporan, dan video demo

**Stage 3 · AI: Crafting Thoughts for Machines.** Tenggat pengumpulan 11 Desember 2026.
- [x] Pipeline classifier scikit-learn: fitur, perekam dataset, training dan evaluasi, inferensi live
- [x] Firmware untuk rakitan fisik: aktuator mengikuti kelas dari model, hardware tetap set Stage 2
- [x] Cahaya diukur dari gambar kamera, lengkap dengan analisis akurasi per tingkat cahaya
- [x] Dashboard pindah ke Streamlit, lengkap dengan mode simulasi
- [x] Merekam dataset tim (3.235 baris) dan melatih classifier (F1 0,79, setara aturan Stage 2)
- [x] Rakitan fisik: gerbang, fail-safe, dan mode zona lulus di board asli (11 skenario: 7 lulus, 4 sebagian)
- [x] Laporan dan [video demo Stage 3](https://drive.google.com/file/d/1b7XKcLJlHQsM3S8D23MWgRGnH6Ael_TL/view?usp=sharing)

## Isi repo

```
iris-ppe/
├── vision/          # YOLO, ByteTrack, fitur, classifier, dan pengirim MQTT (run_vision.py)
├── training/        # training dan evaluasi YOLO, serta training classifier sklearn
├── firmware/        # firmware ESP32 (PlatformIO), rangkaian Wokwi, dan uji otomatis
├── dashboard/       # dashboard Streamlit + Plotly, mode live dan simulasi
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

- IRIS adalah alat bantu pengawasan. Prosedur K3 dan petugasnya tetap yang utama.
- Akurasinya masih dipengaruhi cahaya, sudut kamera, orang yang saling menutupi, dan kerumunan. Pengaruh cahaya kami
  ukur dari kecerahan gambar kamera dan kami laporkan per tingkat cahaya. Orang yang ikut masuk
  menempel di belakang orang lain (*tailgating*) juga belum sepenuhnya tertangkap.
- Classifier-nya baru belajar dari dua orang di satu lokasi, dalam satu malam rekaman. Segmen di data test memang
  belum pernah dilihat model, tapi orangnya tetap dua orang yang sama, jadi kinerjanya untuk orang dan tempat lain
  belum teruji. Topi biasa dan baju oranye juga belum direkam, jadi model belum kenal dua kasus itu.
- Orang tanpa helm dan tanpa rompi masih sering dibaca `TANPA_HELM` atau `TANPA_ROMPI`. Gerbangnya tetap menolak,
  tapi OLED hanya menyebut satu APD yang kurang.
- Di mode zona, orang yang sesaat hilang dari deteksi masih membuat alarm putus-sambung, dan `TANPA_APD` langsung
  alarm tanpa ambang. Keduanya terlihat di uji 10 Desember dan belum diperbaiki di firmware.
- Kapasitas satu GPU terbatas. Server vision yang terpusat juga berarti kalau server itu mati, semua titik ikut
  berhenti. Karena itulah ada fail-safe.
- Broker MQTT yang kami pakai bersifat publik: tanpa autentikasi dan tanpa jaminan layanan. Host, port, kredensial,
  dan prefix dibaca dari konfigurasi, jadi pindah ke broker yang aman cukup dengan mengganti setelan.
- Wokwi tidak bisa menjalankan YOLO atau kamera, jadi server vision selalu berjalan di luar simulasi.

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

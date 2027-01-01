# Hasil Stage 3: classifier dan rakitan fisik

Catatan lengkap Stage 3, dipindah dari README. Hasil Stage 4 ada di [log pengujian](testing-log.md) dan
[evaluasi classifier Stage 4](assets/classifier-stage4/README.md).

## Dataset dan model

Datanya kami rekam sendiri pada 9 Desember 2026 di area luar Perpustakaan Universitas Mulawarman, di titik yang sama
dengan kamera gerbang. Christian dan Kalingga bergantian jadi aktor, yang lain memegang laptop dan menekan tombol label. Helm yang tidak dipakai sengaja ditenteng atau
dikepit, rompinya disampirkan di bahu, karena kasus seperti itulah yang bisa menipu aturan Stage 2.

| | |
|---|---|
| Data bersih | **3.235 baris** dari 28 segmen rekaman (mentah 3.242) |
| Per kelas | PATUH 999 · TANPA_HELM 808 · TANPA_ROMPI 748 · TANPA_APD 680 |
| Kondisi | 2 aktor, 2 set helm dan rompi (warna rompi beda), 1 lokasi, 2 kondisi cahaya: lampu nyala dan sebagian dimatikan |
| Split | per segmen, bukan per baris: 21 segmen (2.521 baris) untuk train, 7 segmen (714 baris) untuk test |
| Fitur | 17 fitur per orang dari hasil YOLO (posisi dan confidence helm, rompi, kepala, relatif terhadap badan) |

Kenapa split per segmen? Frame yang berurutan dari satu klip hampir kembar. Kalau dibagi acak, model seperti melihat
bocoran soal ujian. Dengan split per segmen, satu klip utuh selalu ada di train atau di test, tidak pernah di keduanya.

| Model (test set) | F1 macro | Akurasi |
|---|---|---|
| Decision Tree | 0,582 | 0,587 |
| Random Forest | 0,725 | 0,738 |
| **Logistic Regression** (dipakai) | **0,790** | **0,808** |
| Aturan geometri Stage 2 (pembanding) | 0,822 | 0,839 |

Model dipilih dari skor *cross-validation* di training set (0,756), bukan dari skor test. Sebagai cek kedua, kami
menjalankan uji *leave-one-segment-out*: setiap segmen bergiliran jadi test set, jadi seluruh 3.235 baris pernah
diuji. Hasilnya model 0,780, aturan 0,785. Kesimpulan jujurnya: **dengan data ini, model setara dengan aturan buatan
tangan, belum lebih baik.** Bedanya, model sampai ke angka itu tanpa satu pun threshold yang kami tulis sendiri.

<div align="center">
<img src="assets/classifier/confusion_matrix.png" width="49%" alt="Confusion matrix Logistic Regression di test set">
<img src="assets/classifier/confusion_matrix_rule.png" width="49%" alt="Confusion matrix aturan geometri Stage 2 di test set yang sama">

<sub>Kiri: Logistic Regression. Kanan: aturan Stage 2 di test set yang sama. Titik lemah model ada di baris bawah:
dari 146 baris TANPA_APD, cuma 74 yang benar, 40 dikira TANPA_HELM (recall 0,51).</sub>
</div>

<br>

**Kenapa cuma 17 fitur, padahal yang dicatat 23?** Enam fitur sisanya menggambarkan orangnya, bukan APD-nya: ukuran
badan, posisi kaki di frame, confidence deteksi orang, dan brightness area badan. Dengan hanya dua aktor, angka-angka
itu lebih menandai siapa berdiri di mana dan di bawah lampu apa. Modelnya jadi menghafal segmen. Setelah enam fitur
itu dibuang, F1 *leave-one-segment-out* naik dari 0,751 ke 0,780, dan F1 di test set dari 0,649 ke 0,790. Keenamnya
tetap dicatat di CSV ([`vision/features.py`](../vision/features.py), `MODEL_FEATURES`).

**Pengaruh cahaya.** Cahaya kami ukur dari gambar kamera (`frame_brightness`), bukan dari sensor. Test set dibagi
tiga kelompok sama besar menurut brightness-nya:

| Cahaya kamera | Akurasi model | Akurasi aturan Stage 2 |
|---|---|---|
| redup (9–57%) | 0,731 | 0,765 |
| sedang (57–59%) | 0,903 | 0,933 |
| terang (59–64%) | 0,790 | 0,819 |

Saat lampu sebagian dimatikan, model dan aturan turun dengan pola yang sama. Kelompok sedang dan terang sama-sama
lampu nyala dan cuma beda beberapa persen brightness, jadi selisih di antara keduanya lebih mungkin karena segmennya,
bukan cahayanya.

Semua angka, grafik, dan perbandingan ketiga model ada di
[docs/assets/classifier/metrics.md](assets/classifier/metrics.md). Data rekamannya (CSV, tanpa gambar dan
wajah) ada di [data/ppe-clf/](../data/ppe-clf/), jadi angkanya bisa kamu hitung ulang sendiri.

## Uji di board asli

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
<img src="assets/readme/uji-zona.jpg" alt="Uji mode zona 10 Desember 2026: kartu zona di dashboard dan LED di rakitan berubah dari NORMAL (hijau) ke WARNING di 3,0 detik (kuning) lalu ALARM di 8,0 detik (merah)" width="90%">

<sub><b>Uji mode zona, 10 Desember 2026.</b> Kartu zona di dashboard (atas) dan LED di rakitan (bawah) saat helm
dilepas. Semua 5.107 pesan MQTT selama ±15 menit uji kami simpan di
<a href="../stage3-hardware/uji-zona/">stage3-hardware/uji-zona/</a>, lengkap dengan skrip untuk menghitung ulang
angkanya.</sub>
</div>

Uji zona juga menunjukkan kelemahannya. Karena posisi kamera, orang beberapa kali hilang sesaat dari deteksi, dan ESP32
menganggap area yang terbaca `KOSONG` sebagai tanda pelanggaran selesai. Selain itu, `TANPA_APD` langsung memicu alarm
tanpa threshold durasi, jadi orang yang baru masuk frame (helm dan rompinya belum terlihat) sempat membunyikan alarm sesaat.
Keduanya belum kami ubah di firmware; catatannya ada di [hasil uji zona](../stage3-hardware/uji-zona/README.md).

## Skenario uji

Stage 2, dengan simulasi Wokwi:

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
<a href="testing-log.md">docs/testing-log.md</a> dan <a href="assets/stage3/">docs/assets/stage3/</a>.</sub>

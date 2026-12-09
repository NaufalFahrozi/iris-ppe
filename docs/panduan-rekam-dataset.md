# Panduan rekam dataset classifier APD (buat tim)

Santai aja, kalau kita berempat kumpul ini kelar sekitar 1 jam (45 menit kalau semuanya lancar). Hasilnya file CSV berlabel buat melatih model
scikit-learn, yang memang jadi syarat wajib Stage 3 (data asli, minimal 150 baris, minimal 3 label). Versi checklist buat dibuka di HP
ada di `docs/sesi-rekam-dataset.html` (versi online: https://claude.ai/artifact/4GvMCzXWxguGH65c5pdQaQ).

## Kenapa kita rekam data sendiri?

YOLO tetap bintang utamanya: dia yang nemuin orang, helm, rompi, dan kepala di gambar. Tapi YOLO cuma bilang
"ada helm di sini", belum tentu helmnya **dipakai**. Di Stage 2 kita nentuin itu pakai aturan geometri buatan
sendiri (helm harus di 20% atas badan, dst). Sekarang aturan itu kita ganti dengan model yang **belajar dari contoh nyata**.
Tiap frame, posisi & keyakinan helm/rompi/kepala relatif ke badan orang dijadikan 23 angka (fitur), lalu kita kasih
label yang benar. Dari situ model belajar sendiri bedanya "helm dipakai" sama "helm ditenteng".

| Tombol | Label | Artinya |
|---|---|---|
| `1` | `PATUH` | helm + rompi dipakai |
| `2` | `TANPA_HELM` | rompi dipakai, helm **tidak dipakai** (lepas, dipegang, ditenteng, atau cuma topi biasa) |
| `3` | `TANPA_ROMPI` | helm dipakai, rompi **tidak dipakai** (lepas, disampirkan di bahu, dipegang) |
| `4` | `TANPA_APD` | dua-duanya tidak dipakai |
| `0` | jeda | berhenti merekam (pas ganti orang/ganti APD) |
| `q` | keluar | tutup program, CSV tersimpan |

## Perlengkapan

| Barang | Butuh | Catatan |
|---|---|---|
| Helm | **2–4, warna beda-beda** | Helm kalian banyak, pakai semua warnanya. Model jadi nggak cuma kenal "helm putih" |
| Rompi | **2** (minimal 1) | Beli 1 lagi worth it, **pilih warna/model beda** dari yang ada (misal kalau punya oranye, beli hijau stabilo; atau model jaring vs kain). Biar model kenal lebih dari satu jenis rompi, plus adegan gerbang berdua patuh jadi bisa direkam. Pilih model rompi proyek yang umum (stabilo/oranye + strip reflektif): itu yang paling sering dilihat YOLO waktu dilatih. **3 nggak perlu** |
| Topi biasa / kupluk | 1 | "Bukan helm" yang mirip helm, biar model nggak ketipu |
| Baju oranye/kuning/stabilo | kalau ada | "Bukan rompi" yang mirip rompi |
| Laptop RTX 4050 + charger | 1 | Charger wajib nyolok (pelajaran Stage 2) |
| Webcam + tripod/tumpukan buku | 1 | Setinggi dada |
| HP + tripod | 1 | Buat Kalingga ngerekam footage video |

**Kalau rompi cuma 1:** tetap bisa, cuma urutannya diatur (lihat bagian "Kalau rompi cuma 1"). Durasi nambah ±5 menit.

## Pembagian tugas

- **Delima, operator laptop:** jalanin program, pencet tombol label, ngecek jumlah data. Duduk **di samping/belakang
  kamera**, jangan sampai masuk frame.
- **Nopal, sutradara:** pegang HP yang buka checklist ini, kasih aba-aba "siap... mulai!" dan ngitung 30 detik.
- **Chris & Kalingga + semuanya:** gantian jadi "pekerja" di depan kamera. Kalingga sambil ngerekam footage pakai HP pas
  lagi nggak giliran.
- Delima juga ikut jadi pekerja; pas gilirannya, Nopal yang pegang laptop.

## Persiapan (±13 menit)

1. Laptop colok charger, restart dulu kalau habis sleep (GPU suka hilang).
2. Pasang webcam **di tempat dan posisi yang sama dengan demo gerbang nanti** (babak 1). Model belajar posisi helm
   & rompi relatif ke badan dari sudut kamera ini, jadi sudut rekam = sudut demo. Webcam setinggi **dada (±1,3–1,5 m)**,
   agak nunduk dikit. Orang berdiri **2,5–4 m** dari kamera, dan **seluruh badan
   dari kepala sampai kaki kelihatan**. Fiturnya dihitung relatif ke kotak badan, jadi kalau badannya kepotong, datanya ikut jelek.
3. Cahaya dari depan/samping. **Jangan membelakangi jendela** (orangnya jadi siluet).
4. Background sebisa mungkin nggak ada orang lain lewat. Yang nggak lagi giliran, tunggu **di luar frame**.
5. Buka terminal di folder repo:

   ```
   git pull
   uv pip install --python .venv -r requirements.txt
   ```

6. Jalankan perekam (babak 1):

   ```
   .venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/babak1.csv
   ```

   Rakitan ESP32 nggak dibutuhkan buat merekam. Tingkat cahaya diukur langsung dari gambar kamera dan otomatis
   masuk kolom `frame_brightness`. `--source 1` = webcam USB (kamera bawaan laptop di indeks 0 cuma ngasih layar
   hitam). Kalau layar tetap hitam, coba `--source 0`.
7. **Tes APD dulu (wajib, ±3 menit), sebelum pencet angka apa pun.** Satu orang pakai helm + rompi lengkap, berdiri di
   2,5–4 m. Harus muncul kotak tipis bertulisan **helm** dan **rompi**, dan kotak badannya **hijau**. Ulangi buat
   **setiap** helm dan rompi yang mau dipakai. Kalau satu barang nggak pernah dapat kotak (misal rompi jaring tipis),
   jangan dipakai di sesi ini: tanpa kotak itu, model nggak punya petunjuk buat bedain PATUH dan TANPA_ROMPI.
   Tulisan pojok kiri bawah harus **JEDA** (belum merekam).
8. Klik jendela "IRIS vision" sekali, biar tombol keyboard masuk ke situ.

## Babak 1: terang, gerak natural (±13 menit)

Tiap orang 4 segmen × **30 detik**. Selama 30 detik gerak natural: jalan mendekat 2 langkah, mundur lagi, nengok
kiri-kanan, berhenti sebentar, badan miring dikit. Jangan diem kaku kayak foto.

Urutan per orang (sambil orang ini rekam, orang berikutnya siap-siap pakai set APD kedua di luar frame):

| # | Tombol | Kondisi | Variasi babak 1 |
|---|---|---|---|
| 1 | `1` | PATUH | helm + rompi dipakai rapi, menghadap kamera |
| 2 | `2` | TANPA_HELM | rompi dipakai, **helm dipegang di tangan / ditenteng di pinggang** |
| 3 | `3` | TANPA_ROMPI | helm dipakai, rompi dilepas (baju biasa) |
| 4 | `4` | TANPA_APD | nggak pakai apa-apa (boleh pakai topi biasa) |

Cara pencet: orang siap → Nopal bilang "mulai" → Delima pencet angka → 30 detik → Delima pencet `0` → ganti kondisi.
Urutan orang: Nopal → Chris → Kalingga → Delima. **Tiap orang pakai helm warna berbeda.**

Habis 4 orang, pencet `q`. Di terminal muncul `[DATA] N baris ditulis ke ...` (harusnya ±1.500–2.000).

## Cek data (1 menit, antar babak)

```
.venv\Scripts\python training/dataset_stats.py
```

Nanti keluar tabel jumlah baris dan segmen per kelas. Abis babak 1 wajar masih "kurang segmen" (baru 4 per kelas, butuh 5).

## Babak 2: variasi (±13 menit)

Bikin kondisinya beda biar model tahan banting:

- **Ubah cahaya:** matiin sebagian lampu / tutup tirai, atau pindah ke lokasi lain (koridor, teras). Ini penting:
  dari sini laporan bisa nunjukin akurasi model waktu redup vs terang. Angka cahaya kelihatan di pojok layar
  (`cahaya N%`).
- **Geser kamera:** sedikit lebih tinggi atau lebih ke samping (sudut beda).
- **Tukar helm & rompi** antar orang (warna beda dari babak 1).

```
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/babak2.csv
```

| # | Tombol | Kondisi | Variasi babak 2 |
|---|---|---|---|
| 1 | `1` | PATUH | **jalan menyamping / setengah badan miring**, sesekali menjauh ke 4 m |
| 2 | `2` | TANPA_HELM | **pakai topi biasa/kupluk**, atau helm dikepit di ketiak / dikalungkan di lengan |
| 3 | `3` | TANPA_ROMPI | **rompi disampirkan di bahu atau dipegang**; kalau ada, pakai baju oranye/kuning |
| 4 | `4` | TANPA_APD | **helm + rompi ditenteng** (dipegang, nggak dipakai) |

Variasi yang ditebalkan itu penting banget. Itu kasus yang bikin aturan lama Stage 2 sering salah, dan di situ model
ML kita kelihatan unggul di laporan.

## Cek, tambal, latih (±7 menit)

1. Cek lagi: `.venv\Scripts\python training/dataset_stats.py`. Targetnya semua kelas **OK** (≥5 segmen, ≥300 baris).
   Kalau ada yang kurang, rekam 1–2 segmen tambahan buat kelas itu aja (file `tambahan.csv`).
2. Latih model (±1 menit):

   ```
   .venv\Scripts\python training/train_classifier.py
   ```

   Terminal nunjukin skor tiap model (Decision Tree, Random Forest, Logistic Regression) + aturan lama. Grafik dan tabel
   lengkapnya di `docs/assets/classifier/metrics.md`. Model tersimpan di `models/ppe-clf.joblib`.
   Cek juga `feature_importance.png`: yang paling atas harusnya fitur helm/rompi/kepala. Kalau `brightness` (kecerahan
   badan) nangkring di atas, modelnya mungkin cuma belajar "baju terang = rompi". Kasih tahu dulu sebelum dipakai demo.
3. Uji live (pakai model baru, otomatis kepakai):

   ```
   .venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt
   ```

   Satu orang coba keempat kondisi. Label di atas kotak harus ikut berubah (`#1 TANPA_HELM 0.93`). Terminal nulis
   `classifier=random_forest` (atau model lain yang menang).
4. Commit hasilnya (author Delima): `data/ppe-clf/`, `docs/assets/classifier/`. File model nggak di-commit.

## Kalau rompi cuma 1

Urutan per orang diubah biar rompi bisa langsung dioper:

1. PATUH → 2. TANPA_HELM (dua-duanya butuh rompi) → **lepas rompi, oper ke orang berikutnya** → 3. TANPA_ROMPI →
4. TANPA_APD. Orang berikutnya pakai rompi selama 60 detik itu, di luar frame.

Di babak 2 triknya nggak jalan, karena keempat variasinya butuh rompi (dipakai, disampirkan, ditenteng). Jadi rompi
baru dioper setelah orang itu selesai segmen 4; tambah ±1 menit per orang. Kekurangannya cuma satu: model baru kenal satu jenis rompi. Itu nanti kita tulis jujur di
bagian keterbatasan laporan.

## Footage buat video (Kalingga)

Sesi ini sekalian dipakai buat adegan di rencana video:

- **Adegan "Data & model"**: rekam pakai HP dari belakang bahu Delima, kelihatan layar `REC PATUH seg 3` + orang di
  depan kamera + jari pencet angka. 2–3 klip @10 detik cukup. Sekalian screen record jendela vision
  (Win+Alt+R, Xbox Game Bar).
- **B-roll "Masalahnya apa?"**: pekerja PATUH jalan masuk frame dari samping (babak 1, segmen PATUH).
- **Hasil training**: screen record terminal pas `train_classifier.py` jalan + buka `metrics.md` / confusion matrix.
- **Latihan demo 4 kelas**: langkah uji live di atas itu gladi resik adegan "Demo: 4 kelas". Rekam sekalian, siapa tahu
  udah bagus.

## Aturan penting (biar labelnya bener)

- **Cuma satu orang di frame** selama merekam. Frame berisi dua orang otomatis dilewati (nggak masuk CSV).
- Label harus sesuai kondisi beneran. Salah pencet lalu langsung dikoreksi (pencet `0`, lalu label yang benar)?
  Aman: segmen di bawah 5 detik (20 baris) otomatis dibuang. Baru sadar salah label setelah lama? Catat jamnya.
  Delima cari nama segmennya pakai `training/dataset_stats.py --segments`, lalu buang saat training:
  `training/train_classifier.py --drop-segments NAMA_SEGMEN`.
- Jangan pencet angka sebelum orangnya siap. Ragu? Pencet `0`.
- CSV cuma isi angka (nggak ada gambar/wajah), aman di-commit.

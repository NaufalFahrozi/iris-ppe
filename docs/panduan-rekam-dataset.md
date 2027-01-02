# Panduan rekam dataset classifier APD (buat tim)

Sesi singkat, **±20 menit** kalau berempat. Hasilnya satu file CSV berlabel buat melatih model scikit-learn, yang jadi
syarat wajib Stage 3 (data asli, minimal 150 baris, minimal 3 label).

Untuk Stage 4, ikuti dulu [Sesi Stage 4](#sesi-stage-4-orang-baru) di bawah. Persiapan dan tombolnya sama.

## Sesi Stage 4: orang baru

Tujuannya menguji model ke orang yang belum pernah dilihatnya, dan menambah contoh yang paling sering salah: orang yang
berputar, rompi yang cuma disampirkan, ruangan redup, dan helm motor.

**Siapa:** 4 orang yang belum pernah direkam, kode `C`, `D`, `E`, `F` (aktor lama `A` dan `B`; pakai kode, bukan nama).
Tetapkan **sebelum merekam** bahwa `E` dan `F` hanya untuk test set. Kalau bisa, rekam mereka di tempat lain.

**Tidak harus sekaligus.** `C` dan `D` bisa direkam dulu, `E` dan `F` menyusul di hari lain, sendiri-sendiri. Tiap sesi pakai
nama CSV baru (`sesi3.csv`, `sesi4.csv`) dan isi `--persons` dengan orang yang hadir saja. Satu orang ±9 menit. Selama `E` dan
`F` belum ada, model yang sekarang diuji dulu ke `C` dan `D` **sebelum** data mereka dipakai melatih, lalu model baru dinilai
bergiliran per orang (`--leave-one-out person`).

**Bawa:** helm proyek, rompi, satu topi biasa, dan helm motor sebanyak mungkin yang warnanya beda. Yang paling dicari helm motor
**putih atau berwarna**, karena yang hitam sudah ada.

**Minta izin dulu ke orang yang direkam.** Foto mentah 1 per detik ikut disimpan ke `datasets/iris-sendiri/` dan wajahnya
kelihatan. Foto itu tidak ikut git; jangan ditaruh di folder Drive tim. Yang keberatan tidak usah direkam.

```
.venv\Scripts\python vision/run_vision.py --source "JETE-W7" --node gate1 --show --no-mqtt --persons C,D,E,F --save-frames --plan --log-csv data/ppe-clf/raw/sesi3.csv
```

Layar menulis siapa yang maju, pakai apa, dan harus bergerak bagaimana. Operator cuma menekan **SPASI** setelah orangnya siap.
Hitung mundur 3 detik, merekam 15 detik, bunyi, lalu pindah sendiri ke langkah berikutnya. Label diatur program.

| Tombol | Guna |
|---|---|
| SPASI | mulai. Kalau sedang merekam: batal, langkah itu diulang |
| `n` / `b` | lewati / mundur satu langkah (barangnya tidak ada, atau mau mengulang) |
| `q` | selesai. Melanjutkan lain waktu: `--plan 23` mulai dari langkah 23 |

**Cahaya:** lihat angka `cahaya` di layar. Putaran terang: semua lampu ruangan menyala, kira-kira 40% ke atas. Putaran redup:
sebagian lampu dimatikan, kira-kira 15–25%. Jangan di bawah 10%, karena di bawah 8% gerbang memang menahan palang. Jangan ada
lampu atau jendela terang di belakang orangnya.

`A` dan `B` boleh ikut lagi kalau sempat (`--persons C,D,A,B`), karena data lamanya belum punya gerakan berputar penuh.

Semua orang dulu di lampu terang, baru lampunya dikurangi dan semua orang lagi:

| | Terang, 3-4 m | Redup, 2 m |
|---|---|---|
| 1 | lengkap, hadap kamera | rompi disampirkan di bahu, hadap lalu putar |
| 2 | lengkap, putar satu lingkaran | rompi dipegang di depan perut |
| 3 | helm dipegang di samping badan | helm dikepit di ketiak, rompi dipegang |
| 4 | **helm motor** dan rompi | helm dikepit di ketiak, rompi dipakai |
| 5 | helm dan rompi dipegang di depan dada | **topi biasa** dan rompi |
| 6 | rompi dipegang di samping badan | **helm motor** lain dan rompi |
| 7 | rompi disampirkan di bahu, putar | lengkap, putar satu lingkaran |

Totalnya 56 langkah, kira-kira 35 menit kalau ganti APD ±20 detik. Waktu mepet: jangan mengurangi jumlah orang, lewati
langkah redup yang mirip. Helm motor dan topi hanya disimpan sebagai foto, tidak masuk CSV, karena gunanya menguji pembeda
helm. Kaki harus kelihatan, dan hanya satu orang di dalam gambar.

Setelah selesai:

```
.venv\Scripts\python training/dataset_stats.py --segments
.venv\Scripts\python training/train_classifier.py --holdout-person E,F
.venv\Scripts\python training/compare_classifiers.py --data "data/ppe-clf/raw/*.csv" --only blend_lr17_rule_0.3 --out-dir runs/ppe-clf/stage4 --out-model runs/ppe-clf/stage4/model.joblib
```

Hasilnya masuk ke `runs/ppe-clf/`, jadi model dan metrik yang sedang dipakai tidak tertimpa.

## Kenapa kita rekam data sendiri?

YOLO cuma bilang "ada helm di sini", belum tentu helmnya **dipakai**. Di Stage 2 itu ditentukan aturan geometri buatan
sendiri. Sekarang tiap orang di frame diubah jadi 17 fitur (posisi & confidence helm/rompi/kepala relatif ke badan),
kita kasih label yang benar, dan model belajar sendiri bedanya "helm dipakai" sama "helm ditenteng".

| Tombol | Label | Artinya |
|---|---|---|
| `1` | `PATUH` | helm + rompi dipakai |
| `2` | `TANPA_HELM` | rompi dipakai, helm **dipegang/ditenteng** |
| `3` | `TANPA_ROMPI` | helm dipakai, rompi **dipegang/disampirkan** |
| `4` | `TANPA_APD` | dua-duanya nggak dipakai |
| `0` | jeda | berhenti merekam (pas ganti APD / ganti orang) |
| `q` | keluar | tutup program, CSV tersimpan |

## Yang dibutuhkan

2 helm, 2 rompi, laptop + charger nyolok, webcam + penyangga. Itu aja.

Delima pegang laptop (pencet tombol), Nopal kasih aba-aba + timer 15 detik dari checklist, semua gantian jadi pekerja.
Pas giliran Delima, Nopal yang pegang laptop.

## 1. Persiapan (±4 menit)

1. Webcam **di tempat yang sama dengan demo gerbang nanti**, setinggi dada, agak nunduk. Orang berdiri 2,5–4 m,
   badan kelihatan dari kepala sampai kaki.
2. Terminal di folder repo:

   ```
   git pull
   .venv\Scripts\python vision/run_vision.py --source "JETE-W7" --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/sesi3.csv
   ```

   Program ini jalan terus sampai selesai ronde 2. Kameranya
   tidak ketemu? `vision/cameras.py` menampilkan nama yang terbaca. Kamera bawaan laptop tim rusak, jangan dipakai.

   **Sesi baru, nama file baru** (`sesi1` dan `sesi2` sudah berisi data Stage 3). Recorder melakukan append ke file yang
   sudah ada, jadi nama lama akan mencampur data baru dengan data sebelumnya.
3. **Tes APD (1 menit):** satu orang pakai helm + rompi. Harus muncul kotak tipis **helm** dan **rompi**, kotak badan
   **hijau**. Coba juga rompi yang satunya. Barang yang nggak pernah dapat kotak, jangan dipakai.
4. Klik window "IRIS vision" sekali biar tombol masuk. Pojok kiri bawah harus **JEDA**.

## 2. Ronde 1: lampu nyala (±7 menit)

Tiap orang 4 segmen × **15 detik**, urutan tombol `1` → `2` → `3` → `4`. Di antara segmen, Delima pencet `0` dan
orangnya ganti APD. Gerak natural: maju-mundur selangkah, nengok, badan miring dikit.

| Tombol | Kondisi |
|---|---|
| `1` | helm + rompi dipakai |
| `2` | lepas helm, **pegang di tangan** |
| `3` | helm dipakai lagi, rompi **dilepas dan dipegang** |
| `4` | lepas helm juga, dua-duanya dipegang |

Orang berikutnya siap-siap pakai set APD kedua di luar frame. Urutan: Nopal → Chris → Kalingga → Delima.

## 3. Ronde 2: lampu sebagian dimatikan (±7 menit)

Program **jangan ditutup**. Matikan sebagian lampu (atau tutup tirai), lalu ulangi persis sama, cuma cara pegangnya
beda: helm dikepit di ketiak, rompi disampirkan di bahu.

Kenapa harus dua ronde: split train/test butuh minimal 5 segmen per kelas (satu ronde cuma 4), dan tabel akurasi
redup vs terang di laporan butuh data dua kondisi cahaya.

Selesai: pencet `q`. Terminal nulis `[DATA] N baris ditulis` (harusnya ±1.500–2.000).

## 4. Cek & latih (±2 menit)

```
.venv\Scripts\python training/dataset_stats.py
.venv\Scripts\python training/train_classifier.py
```

Yang pertama harus nulis "Semua kelas aman" (tiap kelas ≥5 segmen). Yang kedua ngelatih 3 model, hasilnya di
`docs/assets/classifier/`. Commit `data/ppe-clf/` dan `docs/assets/classifier/` (author Delima), atau kabari aja biar
dibantu cek hasilnya.

## Kalau ada yang salah

- **Salah pencet:** pencet `0`, lalu label yang benar. Potongan di bawah 5 detik otomatis dibuang. Kalau baru sadar
  lama setelahnya, catat jamnya; segmen itu bisa dibuang pakai `dataset_stats.py --segments` lalu
  `train_classifier.py --drop-segments NAMA`.
- **Orang lain masuk frame:** santai, frame dengan dua orang otomatis nggak direkam.

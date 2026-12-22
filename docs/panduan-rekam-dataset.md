# Panduan rekam dataset classifier APD (buat tim)

Sesi singkat, **±20 menit** kalau berempat. Hasilnya satu file CSV berlabel buat melatih model scikit-learn, yang jadi
syarat wajib Stage 3 (data asli, minimal 150 baris, minimal 3 label). Versi checklist buat dibuka di HP ada di
`docs/sesi-rekam-dataset.html` (versi online: https://claude.ai/artifact/4GvMCzXWxguGH65c5pdQaQ).

Untuk Stage 4, ikuti dulu [Sesi Stage 4](#sesi-stage-4-orang-baru) di bawah. Persiapan dan tombolnya sama.

## Sesi Stage 4: orang baru

Tujuannya menguji model ke orang yang belum pernah dilihatnya, dan menambah contoh yang paling sering salah
(`docs/assets/classifier-stage4/README.md`).

**Siapa:** 4 orang yang belum pernah direkam, kode `C`, `D`, `E`, `F` (aktor lama `A` dan `B`; pakai kode, bukan nama).
Tetapkan **sebelum merekam** bahwa `E` dan `F` hanya untuk data uji. Kalau bisa, rekam mereka di tempat lain.

```
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt --persons C,D,E,F --save-frames --log-csv data/ppe-clf/raw/sesi3.csv
```

`--save-frames` ikut menyimpan foto mentah 1 per detik ke `datasets/iris-sendiri/`, untuk mengecek di mana YOLO meleset
dan, kalau perlu, melatihnya lagi. **Minta izin dulu ke orang yang direkam**, karena wajahnya kelihatan. Foto itu tidak
ikut git; jangan ditaruh di folder Drive tim. Kalau ada yang keberatan, jalankan tanpa opsi ini.

Tombol `p` = ganti ke orang berikutnya. Kode orang yang aktif tampil di pojok kiri bawah; cek sebelum menekan label.

**Tiap orang 3 putaran, 5 segmen per putaran, 15 detik per segmen:** `1`, `2`, `3` berdiri biasa, `3` sambil menoleh dan
menyamping, `4`. Di antara dua segmen `3`, tekan `0` dulu.

| Putaran | Lampu | Jarak | Helm/rompi yang tidak dipakai |
|---|---|---|---|
| 1 | terang | jauh (3–4 m, kaki kelihatan) | dipegang di samping badan |
| 2 | redup | dekat (±2 m, kaki tetap kelihatan) | helm dikepit di ketiak, rompi disampirkan di bahu |
| 3 | terang | jauh | dipegang **di depan dada atau perut** |

Totalnya 60 segmen (12 per kelas, `TANPA_ROMPI` 24). Kalau ganti APD ±20 detik, waktunya ±35 menit. Waktu mepet: buang
putaran 2, jangan mengurangi jumlah orang. Ada topi biasa? Tambah satu segmen `2` per orang dengan topi di kepala.

**Dua aturan yang tidak boleh dilanggar**, karena data lama rusak di sini:

1. Tekan `0` **sebelum** mulai melepas atau memasang APD.
2. Tekan label baru **setelah** APD-nya terpasang/terlepas penuh dan orangnya sudah diam di posisi.

Setelah selesai:

```
.venv\Scripts\python training/dataset_stats.py --segments
.venv\Scripts\python training/train_classifier.py --holdout-person E,F
.venv\Scripts\python training/compare_classifiers.py --data "data/ppe-clf/raw/*.csv" --only blend_lr17_rule_0.3 --out-dir runs/ppe-clf/stage4 --out-model runs/ppe-clf/stage4/model.joblib
```

Hasilnya masuk ke `runs/ppe-clf/`, jadi model dan metrik yang sedang dipakai tidak tertimpa.

## Kenapa kita rekam data sendiri?

YOLO cuma bilang "ada helm di sini", belum tentu helmnya **dipakai**. Di Stage 2 itu ditentukan aturan geometri buatan
sendiri. Sekarang tiap orang di frame diubah jadi 17 angka (posisi & keyakinan helm/rompi/kepala relatif ke badan),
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
   .venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/sesi3.csv
   ```

   Program ini jalan terus sampai selesai ronde 2. Layar hitam? Coba
   `--source 2` (nomornya bergeser kalau HP tersambung); kamera 0 di laptop tim rusak.

   **Sesi baru, nama berkas baru** (`sesi1` dan `sesi2` sudah berisi data Stage 3). Perekam menambahkan ke berkas yang
   sudah ada, jadi nama lama akan mencampur data baru dengan data sebelumnya.
3. **Tes APD (1 menit):** satu orang pakai helm + rompi. Harus muncul kotak tipis **helm** dan **rompi**, kotak badan
   **hijau**. Coba juga rompi yang satunya. Barang yang nggak pernah dapat kotak, jangan dipakai.
4. Klik jendela "IRIS vision" sekali biar tombol masuk. Pojok kiri bawah harus **JEDA**.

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

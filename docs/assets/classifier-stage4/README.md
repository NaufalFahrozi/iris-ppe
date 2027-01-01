# Evaluasi classifier APD untuk Stage 4

23 Desember 2026, data Stage 3 yang sama (28 segmen, 3.235 baris, 2 aktor), tanpa rekaman baru.
Tabel lengkap: [tables.md](tables.md). Analisis kesalahan: [errors.md](errors.md). Skrip: `training/compare_classifiers.py`
dan `training/error_analysis.py`.

## Kesimpulan

**Belum ada model yang menang secara meyakinkan.** Dari 22 calon, semuanya setara dengan aturan geometri atau lebih
buruk. Model default pipeline tidak diganti.

| Cara uji | Aturan geometri | LR Stage 3 | Prosedur Stage 4 | Selisih Stage 4 vs aturan (CI 95%) |
|---|---|---|---|---|
| Test set Stage 3, per frame (7 segmen, sudah pernah dilihat) | 0,822 (0,733–0,853) | 0,790 (0,707–0,817) | 0,788 (0,723–0,811) | -0,055 s.d. 0,005 |
| Leave-one-segment-out, per frame | 0,785 (0,720–0,845) | 0,780 (0,714–0,843) | 0,782 (0,719–0,841) | -0,014 s.d. 0,007 |
| Leave-one-segment-out, setelah smoothing live 1 s | 0,794 (0,732–0,853) | 0,806 (0,742–0,866) | 0,806 (0,744–0,865) | -0,001 s.d. 0,027 |
| Leave-one-session-out, per frame | 0,785 (0,720–0,845) | 0,682 (0,598–0,757) | 0,681 (0,597–0,757) | -0,164 s.d. -0,052 |
| Leave-one-person-out, per frame (15 segmen) | 0,789 (0,709–0,891) | 0,781 (0,702–0,882) | 0,787 (0,704–0,891) | -0,008 s.d. 0,003 |

Angka = F1 macro, dalam kurung confidence interval 95%. "Prosedur Stage 4" = pilih calon terbaik dengan cross-validation di training
set saja, lalu uji di segmen yang disisihkan (nested).

![F1 per cara uji](f1_per_evaluation.png)

## Yang kami pelajari

1. **Batasnya ada di deteksi, bukan di classifier.** Dari 684 baris yang salah menurut LR, 613 (90%) terjadi waktu hasil
   YOLO memang bertentangan dengan APD yang dipakai: helm dipakai tapi tidak terdeteksi (296 baris), rompi yang dipegang
   atau disampirkan terdeteksi di area badan (226), helm terdeteksi di kepala padahal labelnya tanpa helm (106), rompi
   dipakai tapi tidak terdeteksi (98). Dengan 17 fitur per frame, informasi yang benar tidak ada di input model.
2. **Kelas terlemah sebenarnya `TANPA_ROMPI`, bukan `TANPA_APD`.** Kalau semua segmen diuji bergiliran, recall
   `TANPA_ROMPI` 0,61 dan `TANPA_APD` 0,90 (LR, setelah smoothing). Angka 0,507 untuk `TANPA_APD` di Stage 3 berasal
   dari dua segmen test set saja, kebetulan dua yang tersulit.
3. **Sebagian label tercemar pergantian APD.** Empat segmen (`200558-02`, `-03`, `-04`, dan `205440-05`) mulai 0,3 detik
   setelah segmen sebelumnya, tidak cukup untuk ganti APD, jadi ada baris yang labelnya belum atau sudah tidak cocok.
   Contoh paling jelas: `205440-04` berlabel `TANPA_APD`, tapi helm dan rompi terdeteksi terus di seperempat akhirnya,
   lalu segmen `PATUH` langsung mulai. Ini dibaca dari pola deteksi; tidak ada video untuk memastikan. Memotong 3–5 detik
   di kedua ujung semua segmen menaikkan F1 semua metode, tapi selisih LR terhadap aturan tetap tidak meyakinkan.
4. **Smoothing 1 detik yang sudah ada di pipeline membantu LR** (0,780 → 0,806) lebih banyak daripada aturan
   (0,785 → 0,794). Setelah smoothing, LR lebih jarang meloloskan pelanggar sebagai `PATUH` (8% vs 11%), tapi lebih
   sering menolak orang yang patuh (12% vs 9%). Window 2–3 detik tidak menambah apa-apa untuk LR.
5. **Cahaya redup tidak terbukti jadi masalah**, tapi datanya tidak bisa memisahkan cahaya dan jarak: semua rekaman
   terang dilakukan dekat, semua yang redup dilakukan jauh.
6. **Kalibrasi tidak perlu.** Temperature scaling sedikit menurunkan log loss (0,752 → 0,742) tapi menaikkan ECE
   (0,068 → 0,080).

## Calon untuk diuji di data baru

`blend_lr17_rule_0.3` (70% probabilitas LR + 30% aturan geometri), F1 setelah smoothing live:

| Cara uji | Aturan | LR Stage 3 | Blend |
|---|---|---|---|
| Leave-one-segment-out | 0,794 | 0,806 | 0,811 |
| Leave-one-take-out | 0,794 | 0,809 | 0,814 |
| Leave-one-session-out | 0,794 | 0,727 | 0,787 |

Selisihnya terhadap aturan 0,005 s.d. 0,030 (leave-one-segment-out). Rentang itu memang di atas nol, **tapi calon ini
ditambahkan sesudah hasil pertama terlihat**, jadi angkanya terlalu optimistis dan belum boleh dilaporkan sebagai
kemenangan. Yang membuatnya layak diuji: lebih tahan waktu training set-nya kecil. Kekurangannya, penjelasan keputusan
(topic `explain`) belum mendukung model gabungan.

Pilihan cross-validation di semua data, `split_own_geo`, tidak kami sarankan: F1-nya turun ke 0,497 waktu hanya dilatih
dari sesi 2.

## Cara uji

- 22 calon ditetapkan sebelum skornya dilihat: logistic regression (beberapa regularisasi, bobot per segmen, tambahan skor
  aturan geometri), dua model terpisah untuk helm dan rompi, SVM, random forest, extra trees, gradient boosting, dan
  gabungan dengan aturan. Semuanya ada di [tables.md](tables.md), termasuk yang kalah.
- Dua calon `blend_*` dengan bobot 0,5 ternyata salah rancang: di tiap frame hasilnya selalu sama dengan aturan geometri.
  Dibiarkan tercatat, lalu versi bobot 0,3 dicoba sesudahnya.
- Confidence interval 95% dari 4.000 bootstrap yang menarik ulang **segmen** di dalam kelasnya. Baris dalam satu segmen hampir sama,
  jadi bootstrap per baris akan membuat rentangnya terlalu sempit.
- Kolom live meniru rata-rata probabilitas 1 s dan voting helm/rompi 1 s dari CSV 4 baris per detik (kamera live sekitar
  20 FPS). Keterlambatan saat orang berganti APD tidak ikut terukur.

## Batas

- 17 fitur model dipilih 9 Desember memakai seluruh 28 segmen, jadi semua angka LR sedikit optimistis.
- Test set Stage 3 sudah pernah dilihat. Angka di baris itu hanya untuk dibandingkan dengan laporan Stage 3.
- Uji per orang baru memakai 2 orang dan 15 segmen yang orangnya tercatat jelas
  (`data/ppe-clf/segment_person.csv`). Rentangnya tidak mencerminkan perbedaan antar orang.
- Belum diuji ke orang, tempat, helm, atau rompi lain. Itu tujuan sesi rekam berikutnya:
  [panduan rekam dataset](../../panduan-rekam-dataset.md#sesi-stage-4-orang-baru).

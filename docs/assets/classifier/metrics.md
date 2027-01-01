# Hasil training classifier APD (scikit-learn)

Dibuat 2026-12-09T21:03:39 oleh `training/train_classifier.py`.

## Dataset

- Baris mentah 3242, setelah dibersihkan **3235** (tanpa label/rusak/duplikat dibuang, segmen salah label & segmen < 20 baris dibuang, deteksi orang conf < threshold dan orang terpotong dibuang).
- Split: StratifiedGroupKFold per segmen (5 fold, 1 fold = test). Train 2521 baris (21 segmen), test 714 baris (7 segmen).

| Kelas | Train | Test |
|---|---|---|
| Patuh | 791 | 208 |
| Tanpa Helm | 605 | 203 |
| Tanpa Rompi | 591 | 157 |
| Tanpa APD | 534 | 146 |

## Perbandingan model (test set)

| Model | CV F1 (train) | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|---|
| decision_tree | 0.673 | 0.587 | 0.633 | 0.590 | 0.582 |
| random_forest | 0.703 | 0.738 | 0.751 | 0.721 | 0.725 |
| **logistic_regression** (dipakai) | 0.756 | 0.808 | 0.819 | 0.791 | 0.790 |
| aturan geometri stage 2 (pembanding) | - | 0.839 | 0.862 | 0.815 | 0.822 |

Precision/recall/F1 = macro average 4 kelas. Model dipilih dari CV F1 di training set, bukan dari skor test.

## Per kelas (logistic_regression)

| Kelas | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Patuh | 0.809 | 0.918 | 0.860 | 208 |
| Tanpa Helm | 0.789 | 0.847 | 0.817 | 203 |
| Tanpa Rompi | 0.795 | 0.892 | 0.841 | 157 |
| Tanpa APD | 0.881 | 0.507 | 0.643 | 146 |

## Akurasi vs cahaya kamera

Cahaya diukur dari gambar kamera itu sendiri (rata-rata brightness frame, 0-100%), bukan dari sensor tambahan. Test set dibagi tiga kelompok sama besar menurut brightness-nya.

| Cahaya | Rentang | Baris | Accuracy | F1 | Accuracy aturan |
|---|---|---|---|---|---|
| redup | 9-57% | 238 | 0.731 | 0.683 | 0.765 |
| sedang | 57-59% | 238 | 0.903 | 0.888 | 0.933 |
| terang | 59-64% | 238 | 0.790 | 0.613 | 0.819 |

![Akurasi vs cahaya](accuracy_vs_brightness.png)

![Confusion matrix](confusion_matrix.png)

![Feature importance](feature_importance.png)

![Sebaran label](label_distribution.png)

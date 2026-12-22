# Tabel lengkap perbandingan classifier

Dibuat 2026-12-23T02:38:21 oleh `training/compare_classifiers.py` (7.6 menit, 4 proses CPU). Penjelasan dan kesimpulannya ada di [README.md](README.md).

## Data uji Stage 3 (7 segmen)

7 segmen, 714 baris.

**Per frame**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,822 | 0,733 s.d. 0,853 | 0,839 | 0,520 | - | 0,009 s.d. 0,053 |
| LR Stage 3 | 0,790 | 0,707 s.d. 0,817 | 0,808 | 0,507 | -0,053 s.d. -0,009 | - |
| prosedur Stage 4 (nested) | 0,788 | 0,723 s.d. 0,811 | 0,800 | 0,534 | -0,055 s.d. 0,005 | -0,010 s.d. 0,017 |

**Setelah penghalusan 1 s seperti pipeline live**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,816 | 0,694 s.d. 0,858 | 0,836 | 0,493 | - | -0,097 s.d. 0,008 |
| LR Stage 3 | 0,839 | 0,779 s.d. 0,855 | 0,861 | 0,514 | -0,008 s.d. 0,097 | - |
| prosedur Stage 4 (nested) | 0,858 | 0,819 s.d. 0,868 | 0,871 | 0,603 | 0,006 s.d. 0,134 | 0,012 s.d. 0,041 |

Calon yang dipilih CV dalam: `split_lr` 1x.

## Satu segmen disisihkan (28 fold)

28 segmen, 3235 baris.

**Per frame**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,785 | 0,720 s.d. 0,845 | 0,796 | 0,879 | - | -0,009 s.d. 0,020 |
| LR Stage 3 | 0,780 | 0,714 s.d. 0,843 | 0,789 | 0,893 | -0,020 s.d. 0,009 | - |
| prosedur Stage 4 (nested) | 0,782 | 0,719 s.d. 0,841 | 0,792 | 0,893 | -0,014 s.d. 0,007 | -0,009 s.d. 0,013 |

**Setelah penghalusan 1 s seperti pipeline live**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,794 | 0,732 s.d. 0,853 | 0,806 | 0,872 | - | -0,033 s.d. 0,008 |
| LR Stage 3 | 0,806 | 0,742 s.d. 0,866 | 0,815 | 0,898 | -0,008 s.d. 0,033 | - |
| prosedur Stage 4 (nested) | 0,806 | 0,744 s.d. 0,865 | 0,816 | 0,909 | -0,001 s.d. 0,027 | -0,014 s.d. 0,016 |

Calon yang dipilih CV dalam: `split_own_geo` 13x, `blend_lr17_rule` 11x, `split_lr` 2x, `lr_geo` 1x, `lr_geo_C0.1` 1x.

## Satu putaran disisihkan (8 fold)

28 segmen, 3235 baris.

**Per frame**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,785 | 0,720 s.d. 0,845 | 0,796 | 0,879 | - | -0,010 s.d. 0,021 |
| LR Stage 3 | 0,781 | 0,713 s.d. 0,843 | 0,789 | 0,891 | -0,021 s.d. 0,010 | - |
| prosedur Stage 4 (nested) | 0,780 | 0,714 s.d. 0,841 | 0,790 | 0,884 | -0,015 s.d. 0,002 | -0,012 s.d. 0,010 |

**Setelah penghalusan 1 s seperti pipeline live**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,794 | 0,732 s.d. 0,853 | 0,806 | 0,872 | - | -0,036 s.d. 0,006 |
| LR Stage 3 | 0,809 | 0,745 s.d. 0,870 | 0,818 | 0,898 | -0,006 s.d. 0,036 | - |
| prosedur Stage 4 (nested) | 0,801 | 0,737 s.d. 0,862 | 0,811 | 0,903 | -0,007 s.d. 0,020 | -0,023 s.d. 0,007 |

Calon yang dipilih CV dalam: `split_own_geo` 6x, `blend_lr17_rule` 1x, `lr_geo_C0.1` 1x.

## Satu sesi disisihkan (2 fold)

28 segmen, 3235 baris.

**Per frame**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,785 | 0,720 s.d. 0,845 | 0,796 | 0,879 | - | 0,051 s.d. 0,163 |
| LR Stage 3 | 0,682 | 0,598 s.d. 0,757 | 0,686 | 0,757 | -0,163 s.d. -0,051 | - |
| prosedur Stage 4 (nested) | 0,681 | 0,597 s.d. 0,757 | 0,686 | 0,759 | -0,164 s.d. -0,052 | -0,006 s.d. 0,005 |

**Setelah penghalusan 1 s seperti pipeline live**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,794 | 0,732 s.d. 0,853 | 0,806 | 0,872 | - | 0,011 s.d. 0,136 |
| LR Stage 3 | 0,727 | 0,629 s.d. 0,807 | 0,733 | 0,825 | -0,136 s.d. -0,011 | - |
| prosedur Stage 4 (nested) | 0,727 | 0,631 s.d. 0,807 | 0,734 | 0,835 | -0,136 s.d. -0,011 | -0,007 s.d. 0,010 |

Calon yang dipilih CV dalam: `lr17` 1x, `split_own_geo` 1x.

## Satu orang disisihkan (15 segmen)

15 segmen, 1776 baris.

**Per frame**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,789 | 0,709 s.d. 0,891 | 0,811 | 0,974 | - | -0,003 s.d. 0,025 |
| LR Stage 3 | 0,781 | 0,702 s.d. 0,882 | 0,803 | 0,974 | -0,025 s.d. 0,003 | - |
| prosedur Stage 4 (nested) | 0,787 | 0,704 s.d. 0,891 | 0,810 | 0,974 | -0,008 s.d. 0,003 | -0,003 s.d. 0,021 |

**Setelah penghalusan 1 s seperti pipeline live**

| Model | F1 makro | Rentang 95% | Akurasi | Recall TANPA_APD | Selisih F1 vs aturan (95%) | Selisih F1 vs Stage 3 (95%) |
|---|---|---|---|---|---|---|
| aturan geometri | 0,806 | 0,726 s.d. 0,906 | 0,828 | 0,972 | - | -0,022 s.d. 0,019 |
| LR Stage 3 | 0,809 | 0,734 s.d. 0,905 | 0,830 | 0,943 | -0,019 s.d. 0,022 | - |
| prosedur Stage 4 (nested) | 0,819 | 0,740 s.d. 0,918 | 0,840 | 0,956 | 0,001 s.d. 0,024 | -0,004 s.d. 0,027 |

Calon yang dipilih CV dalam: `lr17` 1x, `rf_shallow_geo` 1x.

## Semua calon yang dicoba

F1 makro per frame. Kolom CV dalam = skor untuk memilih; kolom lain = diagnostik, tidak dipakai memilih.

| Calon | Keterangan | CV 21 segmen latih | Data uji Stage 3 (7 segmen) | Satu segmen disisihkan (28 fold) | Satu putaran disisihkan (8 fold) | Satu sesi disisihkan (2 fold) | Satu orang disisihkan (15 segmen) | CV 28 segmen |
|---|---|---|---|---|---|---|---|---|
| `split_lr` | dua LR: helm dan rompi terpisah | 0,773 | 0,788 | 0,783 | 0,780 | 0,732 | 0,784 | 0,780 |
| `blend_lr17_rule` | rata-rata LR Stage 3 dan aturan geometri | 0,769 | 0,822 | 0,785 | 0,785 | 0,785 | 0,789 | 0,785 |
| `blend_own_rule` | rata-rata split_own dan aturan geometri | 0,769 | 0,822 | 0,785 | 0,785 | 0,785 | 0,789 | 0,785 |
| `lr17` | Logistic Regression Stage 3 (C=1) | 0,768 | 0,790 | 0,780 | 0,781 | 0,682 | 0,781 | 0,779 |
| `split_own_geo` | dua LR, fitur item + skor aturan, C=0,1 | 0,768 | 0,823 | 0,792 | 0,785 | 0,561 | 0,775 | 0,785 |
| `lr_geo` | LR + skor aturan geometri | 0,767 | 0,810 | 0,781 | 0,781 | 0,693 | 0,781 | 0,781 |
| `split_own` | dua LR, tiap model hanya fitur itemnya | 0,766 | 0,809 | 0,785 | 0,780 | 0,718 | 0,784 | 0,777 |
| `lr17_C0.1` | LR, regularisasi kuat | 0,766 | 0,778 | 0,775 | 0,779 | 0,753 | 0,785 | 0,773 |
| `lr_geo_C0.1` | LR + skor aturan, C=0,1 | 0,765 | 0,810 | 0,782 | 0,782 | 0,756 | 0,785 | 0,782 |
| `lr17_C0.01` | LR, regularisasi sangat kuat | 0,765 | 0,781 | 0,772 | 0,772 | 0,758 | 0,785 | 0,772 |
| `extra_trees_geo` | Extra Trees + skor aturan | 0,765 | 0,781 | 0,775 | 0,775 | 0,775 | 0,785 | 0,775 |
| `svm_rbf_geo` | SVM RBF C=0,3 + skor aturan | 0,764 | 0,789 | 0,782 | 0,781 | 0,563 | 0,773 | 0,776 |
| `svm_rbf` | SVM RBF C=1 | 0,764 | 0,803 | 0,779 | 0,779 | 0,711 | 0,785 | 0,781 |
| `lr17_C10` | LR, regularisasi lemah | 0,763 | 0,798 | 0,779 | 0,785 | 0,618 | 0,774 | 0,777 |
| `lr17_segw` | LR, tiap segmen berbobot sama | 0,763 | 0,797 | 0,778 | 0,781 | 0,665 | 0,785 | 0,775 |
| `lr_geo_segw` | LR + skor aturan, C=0,1, bobot per segmen | 0,762 | 0,814 | 0,778 | 0,778 | 0,729 | 0,785 | 0,779 |
| `lr_geo_fill` | LR + skor aturan, posisi kosong diisi median, C=0,1 | 0,751 | 0,800 | 0,778 | 0,779 | 0,559 | 0,777 | 0,774 |
| `rf_shallow_geo` | Random Forest dangkal + skor aturan | 0,746 | 0,789 | 0,769 | 0,782 | 0,627 | 0,785 | 0,768 |
| `rf` | Random Forest Stage 3 | 0,720 | 0,725 | 0,747 | 0,773 | 0,609 | 0,777 | 0,742 |
| `hgb` | gradient boosting | 0,702 | 0,661 | 0,732 | 0,768 | 0,521 | 0,756 | 0,726 |
| `split_hgb_geo` | gradient boosting helm dan rompi terpisah + skor aturan | 0,697 | 0,686 | 0,735 | 0,754 | 0,527 | 0,771 | 0,727 |
| `tree` | Decision Tree Stage 3 | 0,685 | 0,582 | 0,677 | 0,734 | 0,437 | 0,690 | 0,670 |
| aturan geometri | pembanding, tidak dilatih | - | 0,822 | 0,785 | 0,785 | 0,785 | 0,789 | - |

## Per segmen (prediksi saat segmen itu disisihkan)

Terlihat = porsi baris yang item-nya terdeteksi YOLO. Benar = porsi baris dengan kelas yang tepat.

| Segmen | Putaran | Label | Baris | Cahaya | Tinggi orang | Helm terlihat | Rompi terlihat | Benar: aturan | Benar: LR Stage 3 | Benar: nested | Salah terbanyak LR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 200558-01 | 1 | PATUH | 126 | 59% | 80% | 99% | 100% | 99% | 99% | 99% | TANPA_HELM |
| 200558-02 | 1 | TANPA_HELM | 163 | 59% | 79% | 31% | 85% | 67% | 66% | 67% | PATUH |
| 200558-03 | 1 | TANPA_ROMPI | 104 | 57% | 80% | 32% | 0% | 32% | 32% | 32% | TANPA_APD |
| 200558-04 | 1 | TANPA_APD | 114 | 57% | 78% | 0% | 0% | 100% | 100% | 100% | - |
| 200558-05 | 2 | PATUH | 111 | 59% | 75% | 100% | 100% | 100% | 91% | 100% | TANPA_HELM |
| 200558-06 | 2 | TANPA_HELM | 96 | 59% | 71% | 4% | 100% | 96% | 96% | 96% | PATUH |
| 200558-07 | 2 | TANPA_ROMPI | 94 | 58% | 69% | 91% | 0% | 92% | 92% | 92% | TANPA_APD |
| 200558-08 | 2 | TANPA_APD | 105 | 58% | 66% | 3% | 0% | 97% | 97% | 97% | TANPA_ROMPI |
| 200558-09 | 3 | PATUH | 200 | 41% | 36% | 83% | 92% | 80% | 80% | 79% | TANPA_HELM |
| 200558-10 | 3 | TANPA_HELM | 88 | 41% | 40% | 2% | 98% | 97% | 97% | 97% | TANPA_APD |
| 200558-11 | 3 | TANPA_ROMPI | 125 | 40% | 45% | 38% | 9% | 38% | 37% | 38% | TANPA_APD |
| 200558-12 | 3 | TANPA_APD | 112 | 40% | 42% | 1% | 3% | 96% | 97% | 98% | TANPA_HELM |
| 200558-13 | 4 | PATUH | 112 | 40% | 40% | 71% | 93% | 68% | 64% | 68% | TANPA_HELM |
| 200558-14 | 4 | TANPA_HELM | 98 | 39% | 46% | 7% | 79% | 71% | 63% | 71% | TANPA_APD |
| 200558-15 | 4 | TANPA_APD | 128 | 36% | 46% | 4% | 0% | 96% | 96% | 96% | TANPA_ROMPI |
| 200558-24 | 5 | PATUH | 82 | 11% | 32% | 96% | 100% | 96% | 87% | 92% | TANPA_ROMPI |
| 200558-25 | 5 | TANPA_HELM | 74 | 11% | 40% | 5% | 84% | 81% | 70% | 81% | TANPA_APD |
| 200558-26 | 5 | TANPA_ROMPI | 167 | 11% | 34% | 97% | 38% | 59% | 68% | 62% | PATUH |
| 200558-27 | 5 | TANPA_APD | 75 | 10% | 26% | 0% | 0% | 100% | 100% | 100% | - |
| 200558-28 | 6 | PATUH | 198 | 10% | 30% | 96% | 100% | 96% | 96% | 96% | TANPA_HELM |
| 200558-29 | 6 | TANPA_HELM | 86 | 10% | 29% | 0% | 100% | 100% | 100% | 100% | - |
| 200558-30 | 6 | TANPA_ROMPI | 63 | 9% | 29% | 95% | 25% | 71% | 86% | 71% | PATUH |
| 200558-31 | 6 | TANPA_APD | 37 | 9% | 27% | 3% | 76% | 24% | 46% | 43% | TANPA_HELM |
| 205440-01 | 7 | PATUH | 131 | 62% | 85% | 87% | 100% | 87% | 87% | 87% | TANPA_HELM |
| 205440-02 | 7 | TANPA_HELM | 203 | 60% | 99% | 23% | 100% | 93% | 89% | 87% | PATUH |
| 205440-03 | 7 | TANPA_ROMPI | 195 | 59% | 91% | 83% | 33% | 50% | 54% | 51% | PATUH |
| 205440-04 | 7 | TANPA_APD | 109 | 59% | 80% | 24% | 36% | 62% | 62% | 62% | TANPA_ROMPI |
| 205440-05 | 8 | PATUH | 39 | 59% | 56% | 92% | 67% | 64% | 26% | 33% | TANPA_ROMPI |

## Kalibrasi LR Stage 3 (satu segmen disisihkan)

| | Log loss | ECE |
|---|---|---|
| Asli | 0,752 | 0,068 |
| Temperature scaling (T median 1,300) | 0,742 | 0,080 |

## Lebar jendela penghalusan (satu segmen disisihkan)

| Jendela | Aturan geometri | LR Stage 3 |
|---|---|---|
| 1,0 s | 0,794 | 0,806 |
| 2,0 s | 0,802 | 0,803 |
| 3,0 s | 0,804 | 0,804 |

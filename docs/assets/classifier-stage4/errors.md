# Analisis kesalahan

Dibuat oleh `training/error_analysis.py`. Prediksi LR Stage 3 = saat segmennya disisihkan dari data latih.

## Sebab

- Di 660 dari 3235 baris, deteksi YOLO bertentangan dengan APD yang dipakai.
- Kesalahan aturan geometri: 660 baris, 660 di antaranya pada baris yang deteksinya bertentangan.
- Kesalahan LR Stage 3: 684 baris, 613 di antaranya pada baris yang deteksinya bertentangan.
- LR membetulkan 47 baris yang salah menurut aturan, tapi merusak 71 baris yang tadinya benar.

| Sebab | Baris | LR salah | Segmen terbanyak (baris) |
|---|---|---|---|
| helm dipakai, tidak terdeteksi | 296 | 296 | 200558-11 (78), 200558-03 (71), 205440-03 (34) |
| helm dipakai, terdeteksi di luar zona | 0 | 0 |  |
| helm tidak dipakai, terdeteksi di zona pakai | 106 | 102 | 200558-02 (43), 205440-04 (24), 205440-02 (15) |
| rompi dipakai, tidak terdeteksi | 98 | 97 | 200558-02 (25), 200558-14 (21), 200558-09 (17) |
| rompi dipakai, terdeteksi di luar zona | 1 | 1 | 200558-09 (1) |
| rompi tidak dipakai, terdeteksi di zona pakai | 226 | 184 | 205440-03 (65), 200558-26 (64), 205440-04 (39) |

## Setelah penghalusan 1 s (satu segmen disisihkan)

| Model | Recall PATUH | Recall TANPA_HELM | Recall TANPA_ROMPI | Recall TANPA_APD | Pelanggar dianggap PATUH | PATUH ditolak |
|---|---|---|---|---|---|---|
| aturan geometri | 0,909 | 0,866 | 0,543 | 0,872 | 11% | 9% |
| LR Stage 3 | 0,875 | 0,855 | 0,614 | 0,899 | 8% | 12% |

## Per putaran (porsi baris benar, per frame: aturan / LR)

| Putaran | Cahaya | Tinggi orang | PATUH | TANPA_HELM | TANPA_ROMPI | TANPA_APD |
|---|---|---|---|---|---|---|
| 1 | 58% | 79% | 99% / 99% | 67% / 66% | 32% / 32% | 100% / 100% |
| 2 | 59% | 71% | 100% / 91% | 96% / 96% | 91% / 91% | 97% / 97% |
| 3 | 41% | 40% | 80% / 80% | 97% / 97% | 38% / 37% | 96% / 97% |
| 4 | 37% | 45% | 68% / 64% | 71% / 63% | - / - | 96% / 96% |
| 5 | 11% | 32% | 96% / 87% | 81% / 70% | 59% / 68% | 100% / 100% |
| 6 | 10% | 30% | 96% / 95% | 100% / 100% | 71% / 86% | 24% / 46% |
| 7 | 60% | 90% | 87% / 87% | 93% / 89% | 50% / 54% | 61% / 61% |
| 8 | 59% | 56% | 64% / 26% | - / - | - / - | - / - |

## Satu sesi disisihkan

| Model | Diuji di | Segmen latih | Segmen uji | F1 | Akurasi | F1 aturan | Akurasi aturan |
|---|---|---|---|---|---|---|---|
| `lr17` | sesi1.csv | 5 | 23 | 0,670 | 0,677 | 0,800 | 0,814 |
| `lr17` | sesi2.csv | 23 | 5 | 0,704 | 0,722 | 0,709 | 0,727 |
| `split_lr` | sesi1.csv | 5 | 23 | 0,737 | 0,740 | 0,800 | 0,814 |
| `split_lr` | sesi2.csv | 23 | 5 | 0,698 | 0,712 | 0,709 | 0,727 |
| `split_own_geo` | sesi1.csv | 5 | 23 | 0,497 | 0,523 | 0,800 | 0,814 |
| `split_own_geo` | sesi2.csv | 23 | 5 | 0,703 | 0,722 | 0,709 | 0,727 |

## Satu orang disisihkan (15 segmen terpetakan)

| Model | Diuji di | Segmen latih | Segmen uji | F1 | Akurasi | F1 aturan | Akurasi aturan |
|---|---|---|---|---|---|---|---|
| `lr17` | A | 7 | 8 | 0,722 | 0,754 | 0,726 | 0,757 |
| `lr17` | B | 8 | 7 | 0,871 | 0,871 | 0,886 | 0,887 |
| `split_lr` | A | 7 | 8 | 0,720 | 0,751 | 0,726 | 0,757 |
| `split_lr` | B | 8 | 7 | 0,882 | 0,883 | 0,886 | 0,887 |
| `split_own_geo` | A | 7 | 8 | 0,720 | 0,750 | 0,726 | 0,757 |
| `split_own_geo` | B | 8 | 7 | 0,861 | 0,867 | 0,886 | 0,887 |

## Calon tambahan, dicoba sesudah hasil pertama terlihat

| Calon | Segmen: frame / live | Putaran: frame / live | Sesi: frame / live | Selisih live vs aturan, segmen (95%) |
|---|---|---|---|---|
| `lr17` | 0,780 / 0,806 | 0,781 / 0,809 | 0,682 / 0,727 | -0,008 s.d. 0,033 |
| `blend_lr17_rule_0.3` | 0,783 / 0,811 | 0,783 / 0,814 | 0,758 / 0,787 | 0,005 s.d. 0,030 |
| `blend_split_lr_rule_0.3` | 0,786 / 0,812 | 0,787 / 0,817 | 0,769 / 0,800 | 0,004 s.d. 0,034 |

## Tepi segmen

Deteksi sepanjang segmen (20 bagian): H = helm terlihat, V = rompi, B = dua-duanya, . = tidak ada, _ = tidak ada baris. Jeda = detik sejak segmen sebelumnya berakhir.

| Segmen | Label | Jeda | Deteksi |
|---|---|---|---|
| 200558-01 | PATUH | - | `BBBBBBBBBBBBBBBBBBBB` |
| 200558-02 | TANPA_HELM | 0.3 | `BBVVVVVVVVVVBVVBVHHH` |
| 200558-03 | TANPA_ROMPI | 0.3 | `......HH...HH..HH...` |
| 200558-04 | TANPA_APD | 0.3 | `........._......_...` |
| 200558-05 | PATUH | 171.7 | `BBBBBBBBBBBBBBBBBBBB` |
| 200558-06 | TANPA_HELM | 5.9 | `VVVVVVVVVVVBVVVVVVVV` |
| 200558-07 | TANPA_ROMPI | 16.0 | `HHHHHHHHHHHHHHHHHH..` |
| 200558-08 | TANPA_APD | 5.8 | `....................` |
| 200558-09 | PATUH | 170.5 | `BBBBBBBBVB..HHBBBBBV` |
| 200558-10 | TANPA_HELM | 8.8 | `VVVVVVV___HVVVVVVVVV` |
| 200558-11 | TANPA_ROMPI | 22.5 | `H.HHH.....VVV.HHH...` |
| 200558-12 | TANPA_APD | 14.5 | `......._........V...` |
| 200558-13 | PATUH | 82.2 | `BBBBVVVBV.HVVBBBBBBB` |
| 200558-14 | TANPA_HELM | 14.7 | `VVVVV.V.___._._._VVV` |
| 200558-15 | TANPA_APD | 9.7 | `.......____.........` |
| 200558-24 | PATUH | 194.0 | `BBBBBBBBBB_BB_____BB` |
| 200558-25 | TANPA_HELM | 5.1 | `VVVVVVVVVV____.VV_.V` |
| 200558-26 | TANPA_ROMPI | 10.7 | `BBBHHHHHHHBBHH.__B_H` |
| 200558-27 | TANPA_APD | 7.9 | `........._________..` |
| 200558-28 | PATUH | 150.8 | `BBBBBBBBBBBBBBBBBBBB` |
| 200558-29 | TANPA_HELM | 14.5 | `VVVVVVVVVVV_____VVVV` |
| 200558-30 | TANPA_ROMPI | 34.3 | `HBHHHHH____H_H.HHHBH` |
| 200558-31 | TANPA_APD | 15.9 | `VV.V__________VVV.VV` |
| 205440-01 | PATUH | - | `VVBBBBBBBBBBBBBBBBBB` |
| 205440-02 | TANPA_HELM | 9.4 | `VVVVVVVVVVVVVBVVVVBB` |
| 205440-03 | TANPA_ROMPI | 18.1 | `HHH...HHHHHBBBBHHHBH` |
| 205440-04 | TANPA_APD | 7.3 | `......VV.......HBBBB` |
| 205440-05 | PATUH | 0.3 | `BBHHBHHHHBBBBBBBBBBB` |

Kalau tepi SEMUA segmen dipotong (latih dan uji), F1 setelah penghalusan live, satu segmen disisihkan:

| Dipotong per ujung | Baris | Model | F1 | Rentang 95% | Selisih vs aturan (95%) | Recall TANPA_APD |
|---|---|---|---|---|---|---|
| 0 s | 3235 | aturan geometri | 0,794 | 0,732 s.d. 0,853 | - | 0,872 |
| 0 s | 3235 | `lr17` | 0,806 | 0,742 s.d. 0,866 | -0,008 s.d. 0,033 | 0,898 |
| 0 s | 3235 | `blend_lr17_rule_0.3` | 0,811 | 0,750 s.d. 0,869 | 0,005 s.d. 0,030 | 0,893 |
| 0 s | 3235 | `blend_split_lr_rule_0.3` | 0,812 | 0,748 s.d. 0,871 | 0,004 s.d. 0,034 | 0,897 |
| 3 s | 2627 | aturan geometri | 0,807 | 0,745 s.d. 0,870 | - | 0,894 |
| 3 s | 2627 | `lr17` | 0,820 | 0,756 s.d. 0,881 | -0,006 s.d. 0,029 | 0,909 |
| 3 s | 2627 | `blend_lr17_rule_0.3` | 0,824 | 0,760 s.d. 0,883 | 0,004 s.d. 0,028 | 0,904 |
| 3 s | 2627 | `blend_split_lr_rule_0.3` | 0,824 | 0,761 s.d. 0,883 | 0,004 s.d. 0,031 | 0,909 |
| 5 s | 2247 | aturan geometri | 0,815 | 0,754 s.d. 0,872 | - | 0,915 |
| 5 s | 2247 | `lr17` | 0,827 | 0,761 s.d. 0,884 | -0,009 s.d. 0,029 | 0,919 |
| 5 s | 2247 | `blend_lr17_rule_0.3` | 0,835 | 0,771 s.d. 0,894 | 0,008 s.d. 0,033 | 0,919 |
| 5 s | 2247 | `blend_split_lr_rule_0.3` | 0,836 | 0,773 s.d. 0,894 | 0,007 s.d. 0,037 | 0,929 |

# Dataset classifier APD (stage 3)

- `raw/*.csv`: rekaman tim dari `vision/run_vision.py --log-csv` (satu file per sesi). Isinya hanya angka fitur dari
  deteksi YOLO + label + brightness frame kamera (`frame_brightness`), tanpa gambar/wajah.
  Rekaman mulai Stage 4 juga punya kolom `person` (kode orang seperti `C`, bukan nama).
- `segment_person.csv`: kode orang untuk rekaman yang belum punya kolom `person`, beserta dasarnya. `A/B` = salah satu
  dari keduanya, tidak tercatat yang mana. Diisi dari catatan sesi rekam, bukan ditebak dari angka.
- `dataset_clean.csv`: hasil pembersihan `training/train_classifier.py` (dipakai untuk train/test).

Cara merekam: `docs/panduan-rekam-dataset.md`. Arti kolom fitur: `docs/design.md` bagian 7 dan `vision/features.py`.

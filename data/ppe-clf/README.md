# Dataset classifier APD (stage 3)

- `raw/*.csv`: rekaman tim dari `vision/run_vision.py --log-csv` (satu file per sesi). Isinya hanya angka fitur dari
  deteksi YOLO + label + kecerahan frame kamera (`frame_brightness`), tanpa gambar/wajah.
- `dataset_clean.csv`: hasil pembersihan `training/train_classifier.py` (dipakai untuk train/test).

Cara merekam: `docs/panduan-rekam-dataset.md`. Arti kolom fitur: `docs/design.md` bagian 7 dan `vision/features.py`.

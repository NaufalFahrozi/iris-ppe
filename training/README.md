<img src="../docs/assets/readme/plat-training.svg" width="100%" alt="IRIS, training">

Dataset tidak disimpan di repo. Semua perintah dijalankan dari root repo.

## 1. Siapkan dataset SH17-IRIS

Butuh `KAGGLE_API_TOKEN` (atau `KAGGLE_USERNAME` + `KAGGLE_KEY`) di `.env`.

```
.venv\Scripts\python training/prepare_sh17.py --download --delete-zip
```

Skrip men-download zip SH17 (~13 GB), membaca gambar langsung dari zip, me-resize sisi terpanjang ke 1024 px,
dan me-remap kelas ke skema IRIS. Hasil: `datasets/sh17-iris/` (~1,15 GB) + `data.yaml`.

| ID IRIS | Kelas | ID SH17 |
|---|---|---|
| 0 | person | 0 |
| 1 | head | 12 |
| 2 | helmet | 10 |
| 3 | safety-vest | 16 |

Split resmi SH17 (`train_files.txt`, `val_files.txt`). Statistik hasil remap (instance / gambar):

| Split | Gambar | person | head | helmet | safety-vest |
|---|---|---|---|---|---|
| train | 6.479 | 11.068 / 6.102 | 9.558 / 5.181 | 773 / 373 | 433 / 168 |
| val | 1.620 | 2.734 / 1.515 | 2.427 / 1.314 | 154 / 93 | 97 / 45 |

Catatan: `helmet` dan `safety-vest` jauh lebih sedikit dibanding `person`/`head`.

## 1b. Tambahan: Ultralytics Construction-PPE (memperkuat helm & rompi)

```
curl -L -o datasets/raw/construction-ppe.zip https://github.com/ultralytics/assets/releases/download/v0.0.0/construction-ppe.zip
# ekstrak ke datasets/raw/cppe
.venv\Scripts\python training/prepare_cppe.py --model runs/train/sh17-yolo26m/weights/last.pt
```

Remap: `Person`→person, `no_helmet`→head, `helmet`→helmet, `vest`→safety-vest. Kepala berhelm tidak dilabeli di dataset
ini, jadi label `head` diisi pseudo-label dari model SH17 (conf ≥ 0,5). Hasil: `datasets/cppe-iris/` dan
`datasets/iris-merged.yaml` (train/val = SH17-IRIS + CPPE-IRIS).

| Split | Gambar | person | head (termasuk pseudo) | helmet | safety-vest |
|---|---|---|---|---|---|
| train | 1.132 | 1.770 | 1.760 | 1.341 | 1.269 |
| val | 143 | 239 | 230 | 201 | 171 |

## 2. Training

```
.venv\Scripts\python training/train.py --model yolo26m.pt --epochs 1 --name probe-yolo26m
.venv\Scripts\python training/train.py --model yolo26m.pt --epochs 100 --time <jam> --patience 20 --name sh17-yolo26m
```

Hasil di `runs/train/<name>/` (tidak di-commit). Metrik untuk laporan disalin ke `docs/assets/`.

### Riwayat run YOLO26m (29 Okt 2026, RTX 4050 6 GB, imgsz 640)

| Run | Data | Hasil |
|---|---|---|
| Probe | SH17-IRIS, 1 epoch | 420 detik per epoch termasuk validasi; autobatch memilih batch 3 (±2,1 GB VRAM) |
| 1 `sh17-yolo26m` | SH17-IRIS | Berhenti di epoch 21 karena `patience 20` terlalu pendek. AP50 val SH17 (best): person 0,92, head 0,92, helmet 0,62, safety-vest 0,35 |
| 2 `merged-yolo26m` | + Construction-PPE | Dihentikan di epoch 10 (mAP50 val gabungan 0,804) untuk diganti run 3 |
| 3 `all-yolo26m` (**dipakai**) | + Construction Site Safety, Safety Helmet & Reflective Jacket, HardHat-Vest v3 (17.313 gambar train) | 38 epoch. Val SH17 mAP50 0,748 (helmet 0,64, safety-vest 0,51); val gabungan 0,868; test publik 0,846. Rincian: `docs/assets/model/metrics.md` |

Setting run 3: mulai dari best run 2, AdamW lr0 0,0005, cos LR, warmup 1, maks 40 epoch, `patience 25`, `--time 7`,
batch 4. Dataset tambahan disiapkan dengan `prepare_extra.py` dan digabung dengan `build_merged.py`.

Yang perlu diingat kalau melatih ulang:

- Batch 8 pernah membuat laptop mati mendadak saat validasi (penyebab pasti tidak diketahui). Batch 4, workers 4 aman.
- Bounding box helm di HardHat-Vest membungkus seluruh kepala, sedangkan SH17 hanya helmnya, jadi mAP50-95 helm bisa
  sedikit terpengaruh.
- `yolo26s` tidak dilatih karena `yolo26m` sudah 77-80 FPS di imgsz 640 (`model.track`, tanpa beban lain).

## 3. Classifier APD scikit-learn (stage 3)

Panduan rekam data untuk tim: `docs/panduan-rekam-dataset.md`. Ringkasnya:

```
.venv\Scripts\python vision/run_vision.py --source 1 --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/sesi01.csv
.venv\Scripts\python training/dataset_stats.py --segments   # daftar segmen, cari yang salah label
.venv\Scripts\python training/train_classifier.py --drop-segments gate1-20261210-100000-07   # opsional
```

**Uji ke orang, sesi, atau segmen yang belum pernah dilihat model** (hasil ke `runs/ppe-clf/`, tidak menimpa apa pun):

```
.venv\Scripts\python training/train_classifier.py --holdout-person E,F         # latih orang lain, uji di E dan F
.venv\Scripts\python training/train_classifier.py --leave-one-out person       # bergiliran; juga: segment, session
```

Kode orang dibaca dari kolom `person` (rekam dengan `run_vision.py --persons C,D,E,F --plan`, dipandu di layar). Rekaman lama tidak punya kolom
itu, jadi dibaca dari `data/ppe-clf/segment_person.csv`: 15 segmen jelas orangnya, 13 lagi hanya diketahui "A atau B".
Skrip menolak jalan kalau segmen yang tidak jelas itu bisa saja milik orang yang diuji; tambahkan `--mapped-only` untuk
membuangnya, atau lengkapi file-nya kalau ada yang ingat.

**Perbandingan calon model Stage 4** ada di `docs/assets/classifier-stage4/`, dibuat ulang dengan:

```
.venv\Scripts\python training/compare_classifiers.py      # 7,6 menit; --only lr17,split_lr untuk sebagian (±25 detik)
.venv\Scripts\python training/error_analysis.py           # ±20 detik
.venv\Scripts\python training/test_person_split.py        # tes alatnya, data sintetis
```

Model Stage 4 (kalau nanti dipakai) dibuat dengan `compare_classifiers.py --fit <nama> --out-model <file>` dan dicoba
lewat `run_vision.py --classifier <file>`. Model default tetap `models/ppe-clf.joblib`.

Segmen di bawah 20 baris (±5 detik, salah pencet yang langsung dikoreksi) otomatis dibuang.

Output: `data/ppe-clf/dataset_clean.csv`, `models/ppe-clf.joblib` (tidak di-commit), dan `docs/assets/classifier/`
(metrics.md/json, confusion matrix tiap model + aturan stage 2, feature importance, sebaran label). Rancangan fitur &
kelas: `docs/design.md` bagian 7.

## Atribusi

SH17 Dataset, CC BY-NC-SA 4.0. H. M. Ahmad and A. Rahimi, arXiv:2407.04590, 2024.
Ultralytics Construction-PPE Dataset, AGPL-3.0. https://docs.ultralytics.com/datasets/detect/construction-ppe/

## 4. Pembeda helm proyek dan helm motor (stage 4)

Tidak dilatih. `training/build_helmet_type.py` mengambil bagian gambar CLIP ViT-B/32 (OpenAI, lisensi MIT) dan menyimpan dua
kelompok kalimat sebagai vektor ke `models/helmet-type.pt` (168 MB, tidak di-commit). Hasil ujinya di `docs/testing-log.md`.

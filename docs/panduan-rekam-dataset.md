# Panduan rekam dataset classifier APD (buat tim)

Santai aja, ini kerjaan ±45 menit kalau kita berempat kumpul. Hasilnya: file CSV berlabel buat melatih model
scikit-learn, syarat wajib Stage 3 (data asli, minimal 150 baris, minimal 3 label).

## Kenapa kita rekam data sendiri?

YOLO tetap bintang utamanya: dia yang nemuin orang, helm, rompi, dan kepala di gambar. Tapi YOLO cuma bilang
"ada helm di sini", belum tentu helmnya **dipakai**. Di Stage 2 kita nentuin itu pakai aturan geometri buatan
sendiri (helm harus di 20% atas badan, dst). Sekarang aturan itu kita ganti dengan model yang **belajar dari contoh
nyata**: tiap frame, posisi & keyakinan helm/rompi/kepala relatif ke badan orang dijadikan 23 angka (fitur), lalu kita
kasih label yang benar. Model belajar sendiri pola "helm dipakai" vs "helm ditenteng".

Labelnya ada 4:

| Tombol | Label | Artinya |
|---|---|---|
| `1` | `PATUH` | helm + rompi dipakai |
| `2` | `TANPA_HELM` | rompi dipakai, helm **tidak dipakai** (lepas, atau dipegang/ditenteng) |
| `3` | `TANPA_ROMPI` | helm dipakai, rompi **tidak dipakai** (lepas, atau disampirkan di bahu/dipegang) |
| `4` | `TANPA_APD` | dua-duanya tidak dipakai |
| `0` | jeda | berhenti merekam (pas ganti orang/ganti APD) |

## Yang perlu disiapin

- Laptop yang biasa (RTX 4050), webcam, 1 helm, 1 rompi. Cukup segitu, gantian pakainya.
- `git pull` dulu biar dapat kode terbaru, terus `.venv\Scripts\uv pip install -r requirements.txt`
  (atau `uv pip install -r requirements.txt`) karena sekarang ada scikit-learn.
- Ruangan yang muat buat jalan 2–4 meter di depan kamera.

## Cara merekam

1. Buka terminal di folder repo, jalankan:

   ```
   .venv\Scripts\python vision/run_vision.py --source 0 --node gate1 --show --no-mqtt --log-csv data/ppe-clf/raw/sesi01.csv
   ```

   Tiap sesi pakai nama file baru (`sesi02.csv`, `sesi03.csv`, ...), biar gampang dicek kalau ada yang salah.
   Kalau mau sekalian nyatet sensor ESP32 (LDR, PIR, DHT11), hapus `--no-mqtt` dan nyalain ESP32-nya.
2. Jendela "IRIS vision" muncul. Di pojok kiri bawah ada tulisan **JEDA** = belum merekam.
3. Orang pertama pakai APD sesuai label, berdiri di depan kamera, terus **klik jendelanya dulu** (biar keyboard
   masuk ke jendela itu), lalu pencet tombol label (misal `1` buat PATUH). Tulisan berubah jadi
   `REC PATUH seg 1 | ... baris` warna merah.
4. Selama ±30 detik, gerak natural: jalan mendekat, menjauh, nengok kiri-kanan, berhenti sebentar, miring dikit.
   Sistem nyimpen ±4 baris per detik, jadi 30 detik ≈ 120 baris.
5. Pencet `0` (jeda), ganti kondisi APD, pencet tombol label berikutnya. Begitu terus.
6. Selesai? Pencet `q`. Di terminal muncul `[DATA] N baris ditulis ke ...`.

**Aturan penting (biar labelnya bener):**

- **Cuma satu orang di frame** selama merekam. Kalau ada dua orang kelihatan, baris itu otomatis dilewati, jadi yang
  lain nunggu di belakang kamera.
- Label harus sesuai kondisi beneran. Kalau lupa jeda pas lagi lepas helm, ulang aja segmen itu di file baru dan
  bilang ke Delima biar file lama dibuang.
- Jangan pencet tombol sebelum orangnya siap. Pencet `0` dulu kalau ragu.

## Rencana rekaman (contoh, tinggal ikutin)

Tiap orang (Nopal, Chris, Delima, Kalingga) ngerekam 4 kondisi × ±30 detik. Total ±16 segmen, ±2.000 baris.

| Kondisi | Variasi yang dicoba (biar model nggak manja) |
|---|---|
| PATUH | jarak dekat & jauh, menghadap & menyamping |
| TANPA_HELM | helm dilepas; **helm dipegang di tangan/pinggang**; helm dikalungkan di lengan |
| TANPA_ROMPI | rompi dilepas; **rompi disampirkan di bahu**; rompi dipegang |
| TANPA_APD | tanpa apa-apa; **helm + rompi dipegang** |

Variasi yang ditebalkan itu penting banget: itu kasus yang bikin aturan geometri lama sering salah, dan di situ model
ML kita bisa nunjukin kelebihannya di laporan.

Biar split train/test jujur, tiap kelas butuh **minimal 5 segmen terpisah** (5 kali pencet tombol yang sama, beda
orang/waktu). Kalau berempat masing-masing satu segmen per kelas baru 4, jadi tambah 1–2 segmen lagi per kelas, misal
dengan lampu ruangan dimatiin sebagian atau di lokasi lain. Bonus: kondisi cahaya beda bikin model lebih tahan banting.

## Habis merekam: latih model

```
.venv\Scripts\python training/train_classifier.py
```

Skrip ini otomatis:

1. Gabungin semua `data/ppe-clf/raw/*.csv`, bersihin (buang baris tanpa label, duplikat, orang terpotong, deteksi
   orang yang ragu). Hasilnya `data/ppe-clf/dataset_clean.csv`, ini yang dilampirkan di laporan.
2. Split train/test **per segmen** (klip yang sama nggak boleh ada di train dan test sekaligus, biar nilainya nggak
   kegedean palsu).
3. Latih 3 model: Decision Tree, Random Forest, Logistic Regression. Yang dipilih = skor F1 cross-validation terbaik
   di data train.
4. Bandingin juga dengan aturan geometri Stage 2 di data test yang sama.
5. Nyimpen model ke `models/ppe-clf.joblib` dan grafik ke `docs/assets/classifier/` (confusion matrix tiap model,
   pentingnya fitur, sebaran label, `metrics.md`). Semua langsung bisa dicomot buat laporan.

Kalau muncul `PERINGATAN: segmen per kelas minimal ...`, artinya segmennya kurang; model tetap jadi tapi split-nya
pakai potongan waktu. Mending rekam tambahan.

## Jalanin live

Begitu `models/ppe-clf.joblib` ada, `run_vision.py` otomatis pakai classifier (di terminal tertulis
`classifier=random_forest`). Label di jendela berubah jadi `#1 TANPA_HELM 0.93`, dan payload MQTT bawa
`"prediction": {"cls": ..., "conf": ..., "model": ...}` yang dipakai ESP32 buat gerakin servo/LED/buzzer.
Mau bandingin sama cara lama? Tambah `--no-classifier`.

## Commit

CSV-nya kecil dan isinya cuma angka (nggak ada gambar/wajah), jadi aman di-commit: `data/ppe-clf/raw/*.csv`,
`data/ppe-clf/dataset_clean.csv`, dan `docs/assets/classifier/`. File model `models/ppe-clf.joblib` **nggak** di-commit
(folder `models/` di-ignore), cukup dilatih ulang di laptop atau dibagi lewat Release kayak `iris-best.pt`.

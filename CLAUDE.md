# CLAUDE.md: IRIS

Panduan singkat untuk coding agent dan kontributor. Kalau di root ada `AGENTS.md` (file lokal tim, tidak ada di repo),
baca itu dulu; isinya aturan kerja yang berlaku dan menang kalau berbeda dengan file ini.

**IRIS: Smart PPE Compliance Gate and Monitoring System Using Computer Vision.** Gerbang APD (helm + rompi) dan
pemantauan zona kerja berbasis kamera, dibuat Tim Montblanc (Universitas Mulawarman) untuk Samsung Innovation Campus
Batch 8. IRIS adalah nama merek, bukan singkatan.

## Sistem

```
Webcam → laptop: YOLO26m + ByteTrack → 17 fitur per orang → classifier scikit-learn
       → MQTT (HiveMQ, TLS 8883) → ESP32 (LED, buzzer, OLED, layar pekerja, servo) dan dashboard Streamlit
```

- Kamera adalah satu-satunya sensor. Tingkat cahaya diukur dari gambar kamera, bukan sensor terpisah.
- Aktuator digerakkan dari kelas prediksi (`PATUH`, `TANPA_HELM`, `TANPA_ROMPI`, `TANPA_APD`, `KOSONG`) lewat
  `CLASS_TABLE` di `firmware/src/ppe_class.cpp`.
- Gerbang terbuka hanya kalau semua orang di area patuh. Kalau server vision mati, gerbang terkunci sendiri.
- Tanpa pengenalan wajah dan tanpa menyimpan video.

## Baca sesuai kebutuhan

| Topik | File |
|---|---|
| Ringkasan, pemasangan, cara menjalankan | `README.md` |
| Komponen, GPIO, state machine, payload MQTT, dashboard, classifier | `docs/design.md` |
| Hasil uji | `docs/testing-log.md` |
| Dataset dan training (YOLO dan classifier) | `training/README.md`, `docs/panduan-rekam-dataset.md` |
| Perakitan fisik | `stage3-hardware/` |
| Pembagian peran | `docs/contributions.md` |

## Memeriksa perubahan

```
.venv\Scripts\python vision\test_compliance.py
.venv\Scripts\python vision\test_features.py
.venv\Scripts\python -m streamlit run dashboard\app.py -- --sim
pio run -d firmware -e esp32dev -e esp32cek -e wokwi
.venv\Scripts\python firmware\test\host\run_host.py
```

Tes vision adalah skrip biasa, bukan pytest. Dashboard dan `vision/sim_publisher.py` bisa dipakai tanpa kamera dan ESP32.

## Aturan

- Kode, nama variabel, dan commit message berbahasa Inggris (Conventional Commits). Dokumen berbahasa Indonesia.
- `main` harus selalu jalan. Jangan force push atau menulis ulang history.
- Rahasia hanya di `.env` dan `firmware/src/secrets.h`. Jangan commit keduanya, dataset gambar, bobot model (`*.pt`),
  atau video.
- Angka di dokumen harus berasal dari pengukuran atau sumber yang dikutip. Yang belum diuji ditulis belum diuji.
- Kalau pin, payload, state, atau threshold berubah, perbarui `docs/design.md` dan catat ujinya di `docs/testing-log.md`.
- Usulkan dulu ke tim sebelum menambah komponen atau fitur baru.

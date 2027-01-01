# Uji mode zona di rakitan fisik

Skrip ini kami pakai untuk uji mode zona (skenario S8) pada 10 Desember 2026, 18.03–18.18 WITA, di area luar
Perpustakaan Universitas Mulawarman. Semua pesan MQTT selama uji dicatat ke file, lalu diringkas otomatis: FPS server
vision, waktu dari server sampai ESP32 berganti state, dan kapan peringatan serta alarm muncul.

## Hasilnya

Data mentah dan ringkasannya ada di [`hasil/`](hasil/):

| File | Isi |
|---|---|
| `mqtt-20261210-1802.jsonl` | 5.107 pesan MQTT (detection, status, event, heartbeat), masing-masing dengan waktu terima di laptop |
| `laporan-20261210-1802.md` | ringkasan dari `analisis.py`, termasuk daftar 103 event dari ESP32 |
| `grafik-20261210-1802.png` | durasi pelanggaran dari server dan state ESP32 di sekitar 18.05–18.07 WITA (Gambar 13 di laporan) |
| `fitur-20261210-1802.csv` | CSV fitur dari sesi ini. Kosong, karena tombol label tidak dipakai saat uji |

| Yang diukur | Hasil |
|---|---|
| FPS server vision | rata-rata 21,2, median 19,8, 5% terendah 16,6 (863 heartbeat). Classifier, window anotasi, OBS, dan dashboard jalan bersamaan di laptop yang sama |
| Server → ESP32 | median 423 ms, 90% di bawah 592 ms, terlama 1,27 s (65 perubahan state). Sudah termasuk perjalanan bolak-balik lewat broker publik |
| `WARNING` (LED kuning) | 14 kali muncul di 3,0–3,2 s untuk pelanggaran yang baru mulai (threshold 3 s) |
| `ALARM` (LED merah + buzzer) | 10 kali muncul di 8,0–8,1 s sejak pelanggaran mulai (threshold 8 s) |
| Pelanggaran di bawah 3 s | 10 kali helm atau rompi kurang sebentar (0,2–2,7 s): tidak ada peringatan |
| Event dari ESP32 | 103: 20 warning, 38 alarm, 43 cleared, 2 recovered |
| Pesan `detection` | ±4,3 per detik (`--rate 5`) |

Dua kelemahan yang ketahuan dari uji ini, dan belum kami ubah di firmware:

- **Orang sesaat hilang dari deteksi dianggap selesai melanggar.** 29 dari 43 event `cleared` terjadi karena area
  terbaca `KOSONG` sebentar, bukan karena orangnya patuh lagi. Timer di server tetap jalan, jadi alarm langsung
  kembali begitu orangnya terlihat lagi (di laporan terlihat durasi sampai lebih dari 30 s). Rencananya ESP32 menunggu
  ±2 s sebelum menganggap area kosong.
- **`TANPA_APD` langsung alarm tanpa threshold durasi.** 16 dari 21 alarm `TANPA_APD` selesai dalam 2 s, kemungkinan karena helm
  dan rompi orang yang baru masuk frame belum terdeteksi.

Sekali ESP32 tidak menerima pesan ±20 s (18.04), masuk `FAULT`, lalu pulih sendiri. Akurasi model tidak dihitung di
sini karena data uji ini tidak berlabel; akurasi tetap mengacu ke
[`docs/assets/classifier/metrics.md`](../../docs/assets/classifier/metrics.md).

Membuat ulang ringkasan dari data mentah (angkanya harus sama persis):

```powershell
.venv\Scripts\python stage3-hardware\uji-zona\analisis.py --stamp 20261210-1802
```

Kolom waktu di ringkasan memakai zona waktu komputer, jadi jalankan di laptop berzona WITA supaya jamnya cocok.

## Mengulang uji

1. Hotspot HP harus 2,4 GHz dan WPA2 (ESP32 tidak bisa 5 GHz).
2. Colok webcam USB dan ESP32. Kalau HP ikut tersambung sebagai kamera, webcam USB biasanya jadi indeks 2.
3. Lepas kabel ROLE di D32 dari GND. OLED harus menulis `IRIS zoneA`. Di mode zona palang memang diam.
4. Tutup OBS dulu, buka lagi setelah window vision muncul (OBS memakai Window Capture, bukan webcam).

Lalu dari root repo:

```powershell
& .\stage3-hardware\uji-zona\uji-zona.ps1
```

Pilihan: `-Cam 1` kalau HP tidak tersambung, `-Node gate1` untuk uji ulang mode gerbang. Skrip menyalakan dashboard
dua panel dan logger MQTT, lalu vision dengan rekam fitur CSV.

Selama uji:

- Tekan angka di window vision sesuai APD yang sedang dipakai aktor: 1 PATUH, 2 TANPA_HELM, 3 TANPA_ROMPI,
  4 TANPA_APD, 0 jeda. Frame berisi dua orang otomatis tidak direkam.
- Urutan uji: kosong, lalu aktor A lengkap (hijau), aktor B tanpa rompi lewat kurang dari 2 detik (tetap hijau),
  aktor A melepas helm 12 detik (kuning ±3 s, merah + buzzer ±8 s), memakai helm lagi (hijau, `cleared`), lalu keluar.
- Selesai: tekan `q` di window vision.

Hasil baru otomatis masuk `hasil/` dengan timestamp masing-masing. Data uji tidak masuk `data/ppe-clf/raw/`, jadi
tidak ikut melatih model.

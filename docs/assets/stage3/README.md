# Bukti uji gerbang Stage 3 (rakitan fisik, 9 Desember 2026)

Semua file di sini berasal dari rakitan fisik dengan webcam USB, classifier `logistic_regression`, serta helm dan
rompi sungguhan, di area luar Perpustakaan Universitas Mulawarman. Uji mode zona (10 Desember) ada di
[`stage3-hardware/uji-zona/`](../../../stage3-hardware/uji-zona/).

| File | Isi |
|---|---|
| `events-rekaman-utama.csv` | event dashboard selama rekaman demo utama (22.12–22.23 WITA): 88 event, yaitu 44 `granted`, 41 `denied` (19 kurang rompi, 18 kurang helm, 4 kurang keduanya), 1 `fault`, dan 2 `recovered`; 11 event dengan dua orang |
| `events-2026-12-09.csv` | semua event node `gate1` tanggal 9 Desember (21.05–22.48 WITA, termasuk uji coba): 830 event, yaitu 559 `denied`, 258 `granted`, 3 `fault`, dan 10 `recovered` |
| `serial-log-gerbang.txt` | potongan Serial Monitor ESP32 sekitar 1 menit (21.18 WITA): baris `[ML]` (kelas, confidence, model), `[STATE]`, `[EVENT]`, dan `[STATUS]` (JSON yang dikirim ke MQTT). Potongan yang sama dipakai di laporan (Gambar 10) |

Event tidak membawa ground truth, jadi file ini membuktikan pipeline kamera → model → MQTT → ESP32 → dashboard berjalan
terus, bukan akurasi model. Akurasi ada di [`../classifier/metrics.md`](../classifier/metrics.md).

Kolom CSV: `time` (WITA), `node`, `type`, `level` (0 info, 1 peringatan, 2 pelanggaran, 3 gangguan), `missing` (APD
yang kurang), `person_count`, dan `duration_s` (lama pelanggaran saat event dikirim).

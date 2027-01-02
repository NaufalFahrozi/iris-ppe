# Panduan Uji dan Demo IRIS

Untuk rakitan fisik dengan firmware Stage 4. Semua perintah dijalankan di PowerShell dari folder root proyek. Versi
lama untuk simulasi Wokwi ada di riwayat git (commit `8f3bcaf`).

## 1. Sebelum mulai

- Charger laptop terpasang dan sleep dimatikan. Di mode baterai GPU dibatasi, dan setelah sleep GPU kadang hilang
  sehingga vision diam-diam jalan di CPU (±7 FPS). Cek dulu:
  `.venv\Scripts\python -c "import torch; print(torch.cuda.is_available())"` harus `True`. Kalau `False`, restart laptop.
- Webcam 2–4 meter dari orang, minimal kepala sampai pinggang terlihat, cahaya dari depan (jangan membelakangi jendela).
- Hotspot 2,4 GHz WPA2.
- Siapkan helm dan rompi.

Tombol uji lama di D25, D26, dan D27 harus sudah dicabut sebelum memasang firmware apa pun dari versi ini, karena
ketiga pin itu sekarang output untuk layar. Tombol yang tertekan akan membuatnya short circuit ke GND.

Kalau rakitannya baru dibongkar atau dipasang ulang, cek kabelnya dulu dengan `pio run -d firmware -e esp32cek -t upload`.
Semua output menyala bergiliran tanpa WiFi dan kamera. Setelah itu pasang lagi firmware aslinya (`-e esp32dev`).

## 2. Menyalakan

1. Colok ESP32 ke kepala charger HP. Port USB laptop dan power bank sempat membuatnya restart saat servo bergerak (uji 2 Jan).
2. Double-click `start-iris.bat`, pilih 1 (gerbang) atau 2 (zona), lalu nomor kamera. Kalau alatnya
   masih di titik lain, buka tab **Gerbang** atau **Zona** di dashboard dan klik **Pindahkan alat ke sini**. Launcher menyalakan dashboard dan
   vision. Webcam USB biasanya nomor 1, dan bergeser kalau HP ikut tersambung; pastikan dari gambarnya.

Sebelum vision mengirim data, OLED menulis `OFFLINE` dan LED kuning berkedip. Itu benar, karena gerbang memang terkunci
tanpa server. Beberapa detik setelah window "IRIS vision" muncul, OLED berubah menjadi `SIAP` (gerbang) atau `AMAN`
(zona). Tekan `q` di window itu untuk berhenti. Kalau launcher bermasalah, perintah manualnya ada di
[menjalankan.md](menjalankan.md).

## 3. Skenario

Hasilnya dicatat di [testing-log.md](testing-log.md).

| ID | Lakukan | Yang harus terjadi |
|---|---|---|
| T1 | Satu orang memakai helm dan rompi (gerbang) | Palang terbuka, LED hijau, layar pekerja `MASUK`. Menutup sendiri setelah orangnya pergi |
| T2 | Satu orang tanpa rompi | Palang tertutup, LED merah, buzzer bip, layar pekerja bergantian `PAKAI` dan `ROMPI` |
| T3 | Tutup vision dengan `q` | Dalam ±8 detik OLED `OFFLINE`, LED kuning berkedip, palang terkunci, layar pekerja `TUTUP` |
| T4 | Dua orang, satu tanpa helm | Palang tetap tertutup, layar pekerja `PAKAI` dan `HELM` |
| T5 | Palang sedang terbuka, lalu orang tanpa APD masuk | Palang menutup dan buzzer berbunyi. Orang baru dinilai setelah ±1 detik terlihat |
| T6 | Zona: lepas helm dan tunggu | Di bawah 3 detik tetap `AMAN`; 3 detik LED kuning; 8 detik LED merah dan buzzer; helm dipakai lagi, kembali `AMAN` |
| OV | Saat alarm bunyi, tekan `RESET` di alat atau **Diamkan bunyi** di dashboard | Buzzer diam, palang tetap tertutup |

Deteksi paling stabil kalau orangnya menghadap kamera, helmnya berwarna terang, dan rompinya reflektif.

## 4. Kalau ada masalah

| Gejala | Kemungkinan | Yang dilakukan |
|---|---|---|
| Dashboard menulis `Data terputus` atau titiknya `Tidak dipakai` padahal vision jalan | Alatnya sedang dipakai di titik lain | Klik **Pindahkan alat ke sini** di tab yang diinginkan |
| Serial tidak pernah `[MQTT] connected` | Hotspot 5 GHz atau internet putus | Pindahkan hotspot ke 2,4 GHz; firmware mencoba lagi tiap 5 detik |
| Layar pekerja `TUNGGU` | Ada orang yang baru terlihat, atau data tersendat. OLED menulis yang mana | Tunggu 1–8 detik. Kalau terus muncul, cek jaringan |
| Layar pekerja terbalik | Modulnya berbeda, atau konektor DIN terpasang di kiri | Ubah `MATRIX_DIN_LEFT` di `firmware/src/config.h` |
| Window vision tidak muncul | Webcam dipakai aplikasi lain, atau nomornya bergeser | Tutup aplikasi itu, coba nomor kamera lain |
| Helm atau rompi tidak terdeteksi (`H:N`, `V:N`) | Terlalu jauh, gelap, atau membelakangi kamera | Maju ke 2–3 meter, tambah cahaya |
| Vision menolak jalan karena node sudah dipakai | Vision lain masih mengirim ke node yang sama | Tutup yang lama dulu |
| FPS di bawah 10 | GPU hilang atau dipakai training | Cek CUDA seperti di bagian 1 |
| `No Python at '...cpython-3.12.12...'` | Base Python untuk `.venv` belum terpasang | `uv python install 3.12.12` |
| Simulasi Wokwi melambat lalu `OFFLINE` | Window Wokwi tertutup window lain | Tampilkan window-nya, tekan ⟳, geser `SOURCE` ke LIVE |

Membuka port serial me-reset ESP32. Saat demo, pantau lewat dashboard.

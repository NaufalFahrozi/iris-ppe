# Yang kami pelajari dengan cara susah

Sebagian besar keputusan desain IRIS datang dari kesalahan di bawah ini. Semuanya tercatat di
[log pengujian](testing-log.md).

- **Palang buka-tutup enam kali.** Waktu diuji dengan video, confidence model untuk helm hitam naik-turun di antara
  0,16 dan 0,36, pas di sekitar threshold. Hasilnya, palang buka-tutup enam kali untuk satu orang yang sebenarnya patuh.
  Sekarang keputusan diambil lewat *voting* selama 1 detik. (uji V2)
- **Helmnya terdeteksi, tapi dianggap tidak dipakai.** Saat pekerja berdiri sangat dekat dengan kamera, bounding box helm
  membungkus seluruh kepala, sehingga titik tengahnya jatuh di luar area kepala. Confidence-nya 0,87, tapi hasilnya
  tetap "tanpa helm". Aturannya kami ganti supaya melihat tepi atas helm. (uji V10)
- **Benda merah dikira orang.** Sebuah benda merah di pinggir frame sempat terdeteksi sebagai orang selama kurang dari
  sedetik dan ikut dihitung sebagai pelanggar. Sekarang seseorang baru dihitung setelah terlacak minimal 1 detik.
  (uji V11)
- **Broker publik kadang telat.** Sesekali jeda jaringan lebih dari 5 detik, cukup untuk memicu `FAULT` palsu. Batas
  fail-safe kami naikkan menjadi 8 detik. (uji V6)
- **Rompi susah dikenali.** Di training pertama, AP50 rompi di validation set SH17 cuma 0,33. Setelah kami menambah empat
  dataset publik, angkanya naik ke 0,51, dan di test set publik mencapai 0,93.
  ([metrik model](assets/model/metrics.md))
- **Laptopnya mati mendadak.** Percobaan training dengan batch 8 membuat laptop mati total di tengah validasi. Kami
  turun ke batch 4, mencatat suhu dan daya GPU selama training, dan memastikan charger tercolok dengan kencang.
- **Modelnya menghafal orang, bukan APD.** Model pertama di Stage 3 memakai 23 fitur dan skornya di test set cuma
  0,649. Ternyata ukuran badan dan posisi berdiri sudah cukup untuk menebak segmen mana yang sedang dilihat. Enam
  fitur itu kami keluarkan dari model. (lihat [Hasil Stage 3](hasil-stage3.md))
- **ESP32 tidak mau masuk hotspot.** Hotspot HP ternyata di 5 GHz dengan WPA3, sedangkan ESP32 cuma bisa 2,4 GHz.
  Setelah hotspot dipindah ke 2,4 GHz WPA2, ESP32 langsung tersambung.
- **OLED-nya diam total.** Penyebabnya ternyata bukan modulnya, tapi satu kabel jumper yang rusak. Setelah kabelnya
  diganti, OLED langsung jalan.
- **Alarm zona putus-sambung.** Di uji zona, orang yang sesaat hilang dari deteksi dianggap sudah selesai melanggar.
  29 dari 43 event `cleared` ternyata karena itu, bukan karena orangnya patuh lagi. Di Stage 4 firmware
  menunggu 2 detik sebelum menganggap orangnya pergi; di replay rekaman yang sama, alarmnya turun dari 32 menjadi 12.
  Di board belum diuji. (uji H4)
- **Programnya membuka kamera yang salah.** Begitu HP disambungkan sebagai kamera kedua untuk merekam rangkaian, nomor
  webcam bergeser dan vision malah membuka kamera HP. Sekarang kamera dipilih lewat namanya, di dashboard
  atau di `--source`, jadi nomor yang bergeser tidak berpengaruh.

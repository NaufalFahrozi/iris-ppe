<img src="../docs/assets/readme/plat-hardware.svg" width="100%" alt="IRIS, rakitan Stage 3">

# Rakitan Stage 3

Sebelum palangnya boleh digerakkan AI, tiap komponen dites sendiri-sendiri. Folder ini berisi alat tesnya dan data mentah dari
uji lapangan pertama.

<img src="../docs/assets/readme/uji-zona.jpg" width="100%" alt="Uji mode zona di rakitan fisik">

| Isi | Untuk apa |
|---|---|
| [`iris_hw_test/`](iris_hw_test/iris_hw_test.ino) | sketch tes LED, buzzer, OLED, servo, dan tombol lewat Serial Monitor, tanpa WiFi |
| [`rakitan-iris.html`](rakitan-iris.html) | panduan merakit langkah demi langkah; unduh lalu buka di browser |
| [`uji-zona/`](uji-zona/) | uji 10 Desember 2026: 5.107 pesan MQTT, ringkasannya, dan skrip untuk menghitung ulang |

Sketch dan panduannya memakai susunan Stage 3, dengan tiga tombol uji di GPIO 25, 26, dan 27. Di Stage 4 ketiga pin itu dipakai
layar LED, dan cek kabelnya memakai target [`esp32cek`](../firmware/README.md).

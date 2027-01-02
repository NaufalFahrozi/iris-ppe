# Art LED matrix

Easter egg tim kalau lagi gabut atau istirahat merakit, bukan bagian dari gerbang. LED matrix 32x8 yang biasanya
menulis `HELM` dan `ROMPI` jadi pameran art. Rakitannya tidak diubah, buzzer dan servo diam.

**`naruto`**: 26 adegan, satu putaran sekitar 6 menit. Ada Sharingan sampai Rinnegan lengkap dengan jurusnya, lari Naruto,
ekor Kyuubi, Bijuudama, dan lainnya.

![Adegan Naruto](naruto.gif)

**`abstract`**: 19 art, 45 detik per art, lalu urutannya diacak.

![Art abstrak](abstract.gif)

Kedua GIF dihitung di laptop dari kode yang sama, bukan rekaman LED matrix aslinya.

## Pasang

ESP32 dicolok ke laptop, dari folder ini:

```
pio run -e naruto -t upload
pio run -e abstract -t upload
```

Sesudah itu cukup charger HP, tanpa laptop dan WiFi. Untuk balik ke gerbang, dari root repo:
`pio run -d firmware -e esp32dev -t upload`.

## Cara kerjanya

MAX7219 cuma bisa nyala atau mati per titik. Gradasinya dibuat dari empat gambar yang bergantian tiap 2 ms dengan
`intensity` berbeda, jadi ada 16 tingkat terang. Keempat modul digeser gilirannya supaya arusnya rata. Di ESP32 art-nya
jalan sekitar 50 FPS.

| File | Isi |
|---|---|
| `src/art.h` | art abstrak dan alat gambar |
| `src/eyes.h` | mata, jurusnya, dan urutan adegan Naruto |
| `src/scenes.h` | adegan Naruto di luar mata |
| `src/main.cpp` | gradasi, LED, dan pin |
| `preview/` | melihat art di laptop sebelum dipasang |

```
g++ -O1 -static -o preview.exe preview/preview.cpp
./preview.exe naruto | python preview/make_gif.py naruto.gif
```

Karya penggemar. Naruto milik Masashi Kishimoto dan pemegang haknya; tidak ada gambar atau aset aslinya di sini.

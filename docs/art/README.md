# Gambar README

Semua ilustrasi bergerak di README digambar dengan Python, bukan diekspor dari aplikasi desain. Hasilnya SVG biasa: tanpa
JavaScript, font ikut di dalam file, dan diam kalau pembaca mematikan animasi di perangkatnya.

```powershell
uv run docs/art/build.py    # menggambar ulang docs/assets/readme/*.svg
```

| File | Menggambar |
|---|---|
| [`hero.py`](hero.py) | gerbang di bagian atas README: terang, gelap, dan versi tinggi untuk HP |
| [`flowcharts.py`](flowcharts.py) | tiga flowchart beserta contoh kejadiannya |
| [`panels.py`](panels.py) | "Coba antre", papan angka, dan pelat judul tiap folder |
| [`kit.py`](kit.py) | warna, orang, helm, dan LED matrix |

Bentuk huruf di LED matrix dibaca langsung dari [`firmware/src/matrix.cpp`](../../firmware/src/matrix.cpp), jadi tulisannya sama
dengan yang tampil di alat.

**Kalau aturan atau threshold di firmware berubah,** ubah `flowcharts.py` dan `panels.py`, lalu gambar ulang. Versi cetaknya di
[`docs/assets/flowchart/`](../assets/flowchart/) diperbarui terpisah.

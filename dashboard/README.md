<img src="../docs/assets/readme/plat-dashboard.svg" width="100%" alt="IRIS, dashboard">

Layar untuk petugas gerbang dan pengawas K3. Bisa dicoba tanpa kamera dan ESP32:

```powershell
uv run --python 3.12 --with-requirements requirements-sim.txt streamlit run dashboard/app.py -- --sim
```

Dashboard terbuka di http://localhost:8501. Hapus `-- --sim` untuk memakai data asli dari MQTT,
lalu pilih kamera gerbang dan zona lewat tombol **Kamera dan data** di kanan atas.

<img src="../docs/assets/readme/dashboard-zona.webp" width="100%" alt="Halaman zona kerja: panel kuning Peringatan 4 detik, rompi tidak dipakai, dan garis waktu menuju alarm di detik 8">

<sub>Mode simulasi. Orangnya foto stok (<a href="ui/contoh/SUMBER.md">sumber</a>).</sub>

| Halaman | Menjawab |
|---|---|
| Gerbang, Zona | Apa yang terjadi sekarang, dan petugas harus apa? |
| Rekap K3 | Jam berapa dan di mana APD paling sering tidak dipakai? |
| Model | Seberapa sering kameranya keliru? |

Panel keputusannya mengikuti laporan ESP32, bukan tebakan model. Kalau data kamera berhenti 3 detik
atau ESP32 diam 15 detik, layar menandainya dan tidak lagi menampilkan hasil lama.

| Berkas | Tugasnya |
|---|---|
| [`app.py`](app.py), [`page.py`](page.py), [`api.py`](api.py) | pintu masuk Streamlit dan jalur data ke browser |
| [`hub.py`](hub.py), [`store.py`](store.py) | menerima MQTT, menyimpan pesan terbaru, mencatat kejadian ke CSV |
| [`inputs.py`](inputs.py) | menyalakan, mengganti, dan mematikan kamera tiap titik |
| [`view.py`](view.py), [`recap.py`](recap.py) | semua kalimat dan angka di layar, bisa dites tanpa browser |
| [`sim.py`](sim.py) | data contoh |
| [`ui/`](ui/) | gambar layarnya: JavaScript tanpa library, font dan foto lokal |

Aturan tampilan selengkapnya ada di [dokumen desain bagian 6](../docs/design.md#6-dashboard-dashboard).

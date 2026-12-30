<img src="../docs/assets/readme/plat-dashboard.svg" width="100%" alt="IRIS, dashboard">

# Dashboard

Layar untuk petugas gerbang dan pengawas K3. Bisa dicoba sekarang juga, tanpa kamera, ESP32, atau internet:

```powershell
.venv\Scripts\streamlit run dashboard/app.py -- --sim    # http://localhost:8501
```

Hapus `-- --sim` untuk memakai data asli dari MQTT.

<img src="../docs/assets/readme/dashboard-zona.png" width="100%" alt="Halaman zona kerja: panel kuning Peringatan 4 detik, rompi tidak dipakai, dan garis waktu menuju alarm di detik 8">

<sub>Mode simulasi. Orangnya foto stok (<a href="ui/contoh/SUMBER.md">sumber</a>).</sub>

| Halaman | Menjawab |
|---|---|
| Gerbang, Zona | Apa yang terjadi sekarang, dan petugas harus apa? |
| Rekap K3 | Jam berapa dan di mana APD paling sering tidak dipakai? |
| Model | Seberapa sering kameranya keliru? |

Panel putusannya mengikuti laporan ESP32, bukan tebakan model. Kalau datanya basi atau alatnya putus, layar bilang begitu
dan tidak menampilkan hasil lama.

| Berkas | Tugasnya |
|---|---|
| [`app.py`](app.py), [`page.py`](page.py), [`api.py`](api.py) | pintu masuk Streamlit dan jalur data ke browser |
| [`hub.py`](hub.py), [`store.py`](store.py) | menerima MQTT, menyimpan pesan terbaru, mencatat kejadian ke CSV |
| [`view.py`](view.py), [`recap.py`](recap.py) | semua kalimat dan angka di layar, bisa dites tanpa browser |
| [`sim.py`](sim.py) | data contoh |
| [`ui/`](ui/) | gambar layarnya: JavaScript tanpa library, font dan foto lokal |

Aturan tampilan selengkapnya ada di [dokumen desain bagian 6](../docs/design.md#6-dashboard-dashboard).

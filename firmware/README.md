<img src="../docs/assets/readme/plat-firmware.svg" width="100%" alt="IRIS, firmware">

Firmware ESP32 yang menggerakkan palang, LED, buzzer, dan LED matrix. ESP32 tidak mengenali helm. Ia menerima kelas dari
laptop, lalu mencarinya di [`CLASS_TABLE`](src/ppe_class.cpp). Kalau pesannya malformed, terlambat, atau berhenti, palang tidak
dibuka.

> [!IMPORTANT]
> Versi di branch `stage4` belum diuji di board asli, baru di ESP32 virtual. Yang sudah teruji di rakitan adalah versi Stage 3.

```powershell
uv tool install platformio                                    # sekali saja
copy firmware\src\secrets.example.h firmware\src\secrets.h    # isi nama dan password WiFi 2,4 GHz
pio run -d firmware -e esp32dev -t upload
```

| Target | Untuk apa |
|---|---|
| `esp32dev` | dipasang di rakitan |
| `esp32cek` | cek kabel: semua output menyala bergiliran, tanpa WiFi dan kamera. Tahan `RESET`: tiga LED menyala = gerbang, cuma kuning = zona |
| `esp32uji` | untuk mengukur latency: ditambah catatan waktu dan memakai topic `sic8-montblanc/uji`, jadi samakan `MQTT_TOPIC_PREFIX` di laptop |
| `wokwi` | simulasi, dengan tombol pengganti kamera |

## Isi `src/`

| Modul | Tugasnya |
|---|---|
| [`ppe_class`](src/ppe_class.cpp) | tabel kelas ke aksi |
| [`detection`](src/detection.cpp) | membaca pesan dan menolak yang tidak masuk akal |
| [`state_machine`](src/state_machine.cpp) | aturan gerbang dan zona, sama dengan [flowchart-nya](../README.md#cara-kerjanya) |
| [`actuators`](src/actuators.cpp), [`inputs`](src/inputs.cpp) | LED, buzzer, servo; tombol `RESET` dan mode gerbang/zona |
| [`display`](src/display.cpp), [`matrix`](src/matrix.cpp) | LED matrix untuk pekerja; OLED hanya di simulasi |
| [`net_mqtt`](src/net_mqtt.cpp), [`report`](src/report.cpp) | WiFi, MQTT, dan laporan balik ke dashboard |
| [`config.h`](src/config.h) | semua pin dan threshold di satu tempat |

## Uji tanpa board

```powershell
pio pkg install -d firmware                             # sekali, mengambil ArduinoJson
.venv\Scripts\python firmware/test/host/run_host.py    # butuh g++
```

Source yang sama dikompilasi di laptop dengan mock API Arduino dan jam simulasi, lalu dikirimi pesan malformed, data lama, dan
sambungan yang putus. CI menjalankannya di setiap *push*. Pin dan daya ada di
[dokumen desain](../docs/design.md#3-pemetaan-gpio).

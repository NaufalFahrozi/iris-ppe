<img src="../docs/assets/readme/plat-firmware.svg" width="100%" alt="IRIS, firmware">

Program di ESP32 yang menggerakkan palang, lampu, buzzer, OLED, dan layar LED. ESP32 tidak mengenali helm. Ia menerima kelas dari
laptop, lalu mencarinya di [`CLASS_TABLE`](src/ppe_class.cpp). Kalau pesannya rusak, terlambat, atau berhenti, palang tidak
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
| `esp32cek` | cek kabel: semua output menyala bergiliran, tanpa WiFi dan kamera |
| `esp32uji` | untuk mengukur latency: ditambah catatan waktu dan memakai topic `sic8-montblanc/uji`, jadi samakan `MQTT_TOPIC_PREFIX` di laptop |
| `wokwi` | simulasi, dengan tombol pengganti kamera |

## Isi `src/`

| Modul | Tugasnya |
|---|---|
| [`ppe_class`](src/ppe_class.cpp) | tabel kelas ke aksi |
| [`detection`](src/detection.cpp) | membaca pesan dan menolak yang tidak masuk akal |
| [`state_machine`](src/state_machine.cpp) | aturan gerbang dan zona, sama dengan [flowchart-nya](../README.md#cara-kerjanya) |
| [`actuators`](src/actuators.cpp), [`inputs`](src/inputs.cpp) | LED, buzzer, servo; tombol `RESET` dan kabel `ROLE` |
| [`display`](src/display.cpp), [`matrix`](src/matrix.cpp) | OLED untuk petugas, layar LED untuk pekerja |
| [`net_mqtt`](src/net_mqtt.cpp), [`report`](src/report.cpp) | WiFi, MQTT, dan laporan balik ke dashboard |
| [`config.h`](src/config.h) | semua pin dan threshold di satu tempat |

## Uji tanpa board

```powershell
pio pkg install -d firmware                             # sekali, mengambil ArduinoJson
.venv\Scripts\python firmware/test/host/run_host.py    # butuh g++
```

Source yang sama dikompilasi di laptop dengan simulasi API Arduino (mock) dan jam buatan, lalu dikirimi pesan malformed, data lama, dan
sambungan yang putus. CI menjalankannya di setiap *push*. Pin dan daya ada di
[dokumen desain](../docs/design.md#3-pemetaan-gpio).

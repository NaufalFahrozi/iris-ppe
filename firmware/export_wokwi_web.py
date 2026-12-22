"""Siapkan berkas untuk proyek di wokwi.com (link pengumpulan) dari firmware PlatformIO.

Hasil: firmware/wokwi-web/ berisi sketch.ino (= main.cpp), modul .h/.cpp lain, diagram.json, dan libraries.txt.
Isi tiap berkas ditempel ke tab dengan nama yang sama di editor wokwi.com.

Pemakaian (dari root repo): .venv\\Scripts\\python firmware/export_wokwi_web.py
"""

import re
import shutil
from pathlib import Path

FW = Path(__file__).resolve().parent
OUT = FW / "wokwi-web"


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)  # buang berkas dari ekspor lama supaya tidak ikut tertempel
    OUT.mkdir()
    for src in sorted((FW / "src").glob("*.*")):
        if not src.name.startswith(("secrets", "local_broker")):  # WiFi dan password tidak pernah ikut
            shutil.copy(src, OUT / ("sketch.ino" if src.name == "main.cpp" else src.name))
    # wokwi.com tidak memakai build_flags PlatformIO: aktifkan mode Wokwi langsung di config.h
    config = (FW / "src" / "config.h").read_text(encoding="utf-8")
    (OUT / "config.h").write_text("#define IRIS_WOKWI\n" + config, encoding="utf-8")
    shutil.copy(FW / "diagram.json", OUT / "diagram.json")

    # lib_deps di platformio.ini -> nama library Arduino untuk wokwi.com
    ini = (FW / "platformio.ini").read_text(encoding="utf-8")
    names = {"ESP32Servo": "ESP32Servo", "Adafruit SSD1306": "Adafruit SSD1306",
             "Adafruit GFX Library": "Adafruit GFX Library", "PubSubClient": "PubSubClient",
             "ArduinoJson": "ArduinoJson"}
    libs = [lib for key, lib in names.items() if re.search(rf"/{re.escape(key)}@", ini)]
    (OUT / "libraries.txt").write_text("# Wokwi Library List\n" + "\n".join(libs) + "\n", encoding="utf-8")
    print(f"siap di {OUT}: " + ", ".join(sorted(p.name for p in OUT.iterdir())))


if __name__ == "__main__":
    main()

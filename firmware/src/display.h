// Kata untuk layar pekerja, dan OLED SSD1306 128x64 di simulasi (IRIS_OLED).
#pragma once

void beginDisplay();
void drawWorkerDisplay();  // layar besar untuk pekerja
void drawDisplay();  // OLED, hanya digambar kalau isinya berubah; kosong di alat asli

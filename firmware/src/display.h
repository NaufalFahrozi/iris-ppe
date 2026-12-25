// OLED SSD1306 128x64 (status untuk petugas) dan kata untuk layar pekerja.
#pragma once

void beginDisplay();
void drawWorkerDisplay();  // layar besar untuk pekerja
void drawDisplay();  // hanya menggambar kalau isinya berubah

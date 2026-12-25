#pragma once
// Layar pekerja: modul MAX7219 4-in-1, 32x8 titik. Hanya menggambar kata; pilihan katanya ada di display.cpp.

void beginMatrix();
void matrixShow(const char* word);  // rata tengah; huruf yang tidak ada di FONT dilewati

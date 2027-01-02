#pragma once
#include "Arduino.h"
// Penyimpanan NVS tiruan. Isinya ada di harness.cpp dan bisa diisi sebelum boot lewat perintah "nvs <kunci> <angka>".
struct Preferences {
  bool begin(const char* space, bool readOnly = false);
  uint8_t getUChar(const char* key, uint8_t fallback = 0);
  size_t putUChar(const char* key, uint8_t value);
  void end() {}
};

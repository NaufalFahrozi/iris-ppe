// Pesan `detection` dari server vision -> Snapshot. Tanpa akses pin atau jaringan, jadi bisa diuji di laptop.
#pragma once
#include <ArduinoJson.h>

#include "types.h"

// Pesan yang tidak lengkap atau saling bertentangan ditolak: mengembalikan alasannya, atau nullptr kalau sah.
// Yang ditolak diabaikan, jadi data lama menua dan node masuk FAULT. Contoh: firmware/test/invalid_cases.py
const char* parseDetection(const JsonDocument& doc, Snapshot& out);
void noteArrival();               // catat aliran deteksi; dipanggil untuk tiap pesan sah, juga di mode TEST
void holdGrants();                // anggap datanya baru saja tersendat, misalnya setelah pindah node
void commitSnapshot(Snapshot s);  // jadikan data terbaru dan catat ke Serial kalau isinya berubah

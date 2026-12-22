// Pesan `detection` dari server vision -> Snapshot. Tanpa akses pin atau jaringan, jadi bisa diuji di laptop.
#pragma once
#include <ArduinoJson.h>

#include "types.h"

Snapshot parseDetection(const JsonDocument& doc);
void commitSnapshot(Snapshot s);  // jadikan data terbaru dan catat ke Serial kalau isinya berubah

// Pengganti mbedtls_strerror() bawaan, yang membawa tabel teks semua kode error TLS (±15 KB flash).
// Kode heksadesimalnya tetap keluar dan bisa dicari di dokumentasi mbedTLS.
#include <stddef.h>
#include <stdio.h>

extern "C" void mbedtls_strerror(int code, char* buf, size_t len) {
  if (len) snprintf(buf, len, "mbedtls -0x%04X", (unsigned)-code);
}

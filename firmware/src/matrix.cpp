#include "matrix.h"

#include <Arduino.h>

#include "config.h"

#ifdef IRIS_TEST_INPUTS  // pinnya dipakai tombol simulasi
void beginMatrix() {}
void matrixShow(const char*) {}
#else

// Hanya huruf yang dipakai; huruf kecil = versi sempit supaya TUNGGU muat. Tiap angka satu kolom, bit 0 = titik paling atas.
struct Glyph { char letter; uint8_t width, columns[5]; };
static const Glyph FONT[] = {
    {'A', 5, {0x7E, 0x09, 0x09, 0x09, 0x7E}}, {'E', 5, {0x7F, 0x49, 0x49, 0x49, 0x41}},
    {'H', 5, {0x7F, 0x08, 0x08, 0x08, 0x7F}}, {'I', 3, {0x41, 0x7F, 0x41, 0x00, 0x00}},
    {'K', 5, {0x7F, 0x08, 0x14, 0x22, 0x41}}, {'L', 5, {0x7F, 0x40, 0x40, 0x40, 0x40}},
    {'M', 5, {0x7F, 0x02, 0x0C, 0x02, 0x7F}}, {'N', 5, {0x7F, 0x04, 0x08, 0x10, 0x7F}},
    {'O', 5, {0x3E, 0x41, 0x41, 0x41, 0x3E}}, {'P', 5, {0x7F, 0x09, 0x09, 0x09, 0x06}},
    {'R', 5, {0x7F, 0x09, 0x19, 0x29, 0x46}}, {'S', 5, {0x46, 0x49, 0x49, 0x49, 0x31}},
    {'T', 5, {0x01, 0x01, 0x7F, 0x01, 0x01}}, {'U', 5, {0x3F, 0x40, 0x40, 0x40, 0x3F}},
    {'t', 3, {0x01, 0x7F, 0x01, 0x00, 0x00}}, {'u', 4, {0x3F, 0x40, 0x40, 0x3F, 0x00}},
    {'n', 4, {0x7F, 0x06, 0x18, 0x7F, 0x00}}, {'g', 4, {0x3E, 0x41, 0x49, 0x7A, 0x00}},
};

constexpr int CHIPS = 4;
constexpr unsigned long REFRESH_MS = 1000;  // tulis ulang semuanya berkala: gangguan sinyal 3,3 V ke 5 V pulih sendiri
enum Register : uint8_t { ROW_1 = 1, DECODE = 9, INTENSITY = 10, SCAN_LIMIT = 11, POWER = 12, LAMP_TEST = 15 };

static void sendByte(uint8_t b) {
  for (int i = 7; i >= 0; i--) {
    digitalWrite(PIN_MATRIX_DIN, (b >> i) & 1);
    digitalWrite(PIN_MATRIX_CLK, HIGH);  // dibaca saat naik
    digitalWrite(PIN_MATRIX_CLK, LOW);
  }
}

static void sendAll(Register reg, uint8_t value) {
  digitalWrite(PIN_MATRIX_CS, LOW);
  for (int i = 0; i < CHIPS; i++) { sendByte(reg); sendByte(value); }
  digitalWrite(PIN_MATRIX_CS, HIGH);
}

static uint8_t mirrored(uint8_t b) {
  uint8_t r = 0;
  for (int i = 0; i < 8; i++) r |= ((b >> i) & 1) << (7 - i);
  return r;
}

// `pixels`: bit 31 = titik paling kiri. Modul umum (FC-16) tegak kalau konektor DIN-nya di kanan, dan begitu
// juga pemasangan kami. Kalau dipasang terbalik, gambarnya diputar 180 derajat.
static void sendRow(int row, uint32_t pixels) {
  digitalWrite(PIN_MATRIX_CS, LOW);
  for (int chip = CHIPS - 1; chip >= 0; chip--) {  // yang dikirim duluan sampai ke chip terjauh dari DIN
    sendByte(ROW_1 + (MATRIX_DIN_LEFT ? 7 - row : row));
    sendByte(MATRIX_DIN_LEFT ? mirrored(pixels >> (24 - 8 * chip)) : pixels >> (8 * chip));
  }
  digitalWrite(PIN_MATRIX_CS, HIGH);
}

static const Glyph* glyphOf(char c) {
  for (const Glyph& g : FONT) if (g.letter == c) return &g;
  return nullptr;
}

static void render(const char* word, uint32_t rows[8]) {
  int width = -1;
  for (const char* c = word; *c; c++) if (const Glyph* g = glyphOf(*c)) width += g->width + 1;
  int x = max(0, (32 - width) / 2);
  for (const char* c = word; *c; c++) {
    const Glyph* g = glyphOf(*c);
    if (!g) continue;
    for (int i = 0; i < g->width && x < 32; i++, x++)
      for (int row = 0; row < 8; row++) rows[row] |= (uint32_t)((g->columns[i] >> row) & 1) << (31 - x);
    x++;
  }
}

void beginMatrix() {
  for (int pin : {PIN_MATRIX_DIN, PIN_MATRIX_CS, PIN_MATRIX_CLK}) pinMode(pin, OUTPUT);
  digitalWrite(PIN_MATRIX_CLK, LOW);
  digitalWrite(PIN_MATRIX_CS, HIGH);
  matrixShow("");
}

void matrixShow(const char* word) {
  static String shown = "?";
  static unsigned long sentMs = 0;
  if (shown == word && millis() - sentMs < REFRESH_MS) return;
  shown = word;
  sentMs = millis();
  uint32_t rows[8] = {};
  render(word, rows);
  sendAll(LAMP_TEST, 0);
  sendAll(DECODE, 0);
  sendAll(SCAN_LIMIT, 7);
  sendAll(INTENSITY, MATRIX_INTENSITY);
  for (int row = 0; row < 8; row++) sendRow(row, rows[row]);
  sendAll(POWER, 1);
}
#endif

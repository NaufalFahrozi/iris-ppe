// Pertunjukan waktu break: art abstrak bergradasi. Servo dan buzzer sengaja diam, tanpa WiFi.
// Gradasi: 4 bidang bergantian tiap 2 ms dengan intensity berbeda. Tiap chip giliran bidangnya digeser supaya arus rata.
#include <Arduino.h>
#include "eyes.h"

static const int DIN = 25, CS = 26, CLK = 27, LEDS[] = {18, 17, 16}, BUZZER = 23, SERVO = 19;
static const uint8_t INTENSITY[] = {0, 1, 3, 7}, WEIGHT[] = {1, 3, 7, 15};
constexpr float SHOW_S = 45, FADE_S = 3;
#ifndef SHOW_NARUTO
#define SHOW_NARUTO 1                  // 0 = 19 art abstrak
#endif
constexpr bool NARUTO = SHOW_NARUTO;

static uint8_t planes[2][4][8][4];    // [buffer][bidang][baris][chip], chip 0 paling kanan
static volatile int front = 0;

static void sendByte(uint8_t v) {
  for (int i = 7; i >= 0; i--) { digitalWrite(DIN, v >> i & 1); digitalWrite(CLK, HIGH); digitalWrite(CLK, LOW); }
}
static void sendAll(uint8_t reg, uint8_t v) {
  digitalWrite(CS, LOW);
  for (int i = 0; i < 4; i++) sendByte(reg), sendByte(v);
  digitalWrite(CS, HIGH);
}

static void draw(void*) {
  static Img now, old;
  static uint8_t mask[256];           // terang yang dilihat mata -> kombinasi bidang terdekat
  for (int i = 0; i < 256; i++) {
    float want = 26 * powf(i / 255.0f, 2.2f), best = 99;
    for (int m = 0; m < 16; m++) { float s = 0; for (int k = 0; k < 4; k++) if (m >> k & 1) s += WEIGHT[k]; if (fabsf(s - want) < best) best = fabsf(s - want), mask[i] = m; }
  }
  int order[ART_COUNT], at = 0, prev = -1, frames = 0;
  for (int i = 0; i < ART_COUNT; i++) order[i] = i;
  float t = 0, tOld = 0;
  bool start = true;
  uint32_t last = millis();
  for (;;) {
    uint32_t ms = millis(); float dt = fminf((ms - last) / 1000.0f, 0.08f); last = ms;
    t += dt; tOld += dt; frames++;
    if (NARUTO) {
      static int said = -1;
      naruto(now, t, dt, start);
      if (kindNow != said) { Serial.printf("[MATA] %s, %lu FPS\n", KIND_NAME[said = kindNow], (unsigned long)(frames / fmaxf(tOld, 0.1f))); frames = 0; tOld = 0; }
    } else ARTS[order[at]](now, t, dt, start);
    start = false;
    float mix = prev < 0 ? smooth(0, FADE_S, t) : 1;
    if (prev >= 0 && t < FADE_S) { ARTS[prev](old, tOld, dt, false); mix = smooth(0, FADE_S, t); }
    int back = !front; float third[3] = {};
    memset(planes[back], 0, sizeof planes[back]);
    EACH {
      float v = clamp01(now[y][x]) * mix + (prev >= 0 && t < FADE_S ? clamp01(old[y][x]) * (1 - mix) : 0);
      third[x * 3 / W] += v / 85;
      int m = mask[(int)(clamp01(v) * 255)];
      for (int k = 0; k < 4; k++) if (m >> k & 1) planes[back][k][y][3 - x / 8] |= 0x80 >> (x & 7);
    }
    front = back;
    for (int i = 0; i < 3; i++) analogWrite(LEDS[i], (int)(NARUTO ? 150 * powf(clamp01(lamp[i]), 1.8f) : 110 * powf(clamp01(third[i] * 1.5f), 2)));
    if (!NARUTO && t > SHOW_S) {
      Serial.printf("[ART] %d selesai, %.0f FPS\n", order[at], frames / t);
      prev = order[at]; tOld = t; t = 0; frames = 0; start = true;
      if (++at == ART_COUNT) {
        at = 0;
        do for (int i = ART_COUNT - 1; i > 0; i--) { int j = rnd32() % (i + 1), q = order[i]; order[i] = order[j]; order[j] = q; } while (order[0] == prev);
      }
    }
    vTaskDelay(pdMS_TO_TICKS(max(2, 20 - (int)(millis() - ms))));
  }
}

void setup() {
  for (int p : {DIN, CS, CLK, BUZZER, SERVO}) { pinMode(p, OUTPUT); digitalWrite(p, p == CS); }
  Serial.begin(115200);
  seed = esp_random() | 1;
  Serial.printf("[ART] mulai, reset %d, %d adegan\n", esp_reset_reason(), ART_COUNT);
  xTaskCreatePinnedToCore(draw, "draw", 8192, nullptr, 1, nullptr, 0);
}

void loop() {
  static uint32_t next = micros();
  static int k = 0;
  if ((int32_t)(micros() - next) < 0) return;
  next = micros() + 2000;
  if (k % 512 == 0) sendAll(15, 0), sendAll(9, 0), sendAll(11, 7), sendAll(12, 1);   // kabel goyang pun pulih sendiri
  digitalWrite(CS, LOW);
  for (int c = 3; c >= 0; c--) sendByte(10), sendByte(INTENSITY[(k + c) & 3]);
  digitalWrite(CS, HIGH);
  int f = front;
  for (int r = 0; r < 8; r++) {
    digitalWrite(CS, LOW);
    for (int c = 3; c >= 0; c--) sendByte(1 + r), sendByte(planes[f][(k + c) & 3][r][c]);
    digitalWrite(CS, HIGH);
  }
  k++;
}

// Kumpulan art abstrak 32x8, tiap titik 0..1. Dihitung di sini supaya bisa dilihat dulu di laptop (preview.cpp).
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

constexpr int W = 32, H = 8;
typedef float Img[H][W];

static uint32_t seed = 2463534242u;
static uint32_t rnd32() { seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5; return seed; }
static float fr(float a, float b) { return a + (b - a) * (rnd32() >> 8) / 16777216.0f; }
static float clamp01(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
static float smooth(float a, float b, float v) { v = clamp01((v - a) / (b - a)); return v * v * (3 - 2 * v); }
#define EACH for (int y = 0; y < H; y++) for (int x = 0; x < W; x++)

static float hash3(int x, int y, int z) {
  uint32_t h = x * 374761393u + y * 668265263u + z * 2147483647u;
  h = (h ^ h >> 13) * 1274126177u;
  return ((h ^ h >> 16) & 0xffff) / 65535.0f;
}
static float noise(float x, float y, float z) {
  int xi = (int)floorf(x), yi = (int)floorf(y), zi = (int)floorf(z);
  x -= xi; y -= yi; z -= zi;
  x = x * x * (3 - 2 * x); y = y * y * (3 - 2 * y); z = z * z * (3 - 2 * z);
  float r[2];
  for (int k = 0; k < 2; k++) {
    float a = hash3(xi, yi, zi + k), b = hash3(xi + 1, yi, zi + k), c = hash3(xi, yi + 1, zi + k), d = hash3(xi + 1, yi + 1, zi + k);
    a += (b - a) * x; c += (d - c) * x; r[k] = a + (c - a) * y;
  }
  return r[0] + (r[1] - r[0]) * z;
}
// Titik halus: cahayanya dibagi ke tetangga, jadi geraknya tidak patah-patah
static void dot(Img p, float x, float y, float v) {
  int xi = (int)floorf(x), yi = (int)floorf(y); float fx = x - xi, fy = y - yi;
  for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) {
    int a = xi + i, b = yi + j;
    if (a < 0 || a >= W || b < 0 || b >= H) continue;
    float w = v * (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
    p[b][a] = fminf(1, p[b][a] + w);
  }
}
static void fade(Img p, float dt, float life) { float k = expf(-dt / life); EACH p[y][x] *= k; }

// Lampu lava: gumpalan yang menyatu dan berpisah
static void lava(Img o, float t, float, bool start) {
  static float s[6];
  if (start) for (float& v : s) v = fr(0, 100);
  float cx[6], cy[6];
  for (int i = 0; i < 6; i++) cx[i] = 15.5f + 15 * sinf(t * (0.17f + i * 0.035f) + s[i]), cy[i] = 3.5f + 4.2f * sinf(t * (0.33f + i * 0.05f) + s[i] * 2);
  EACH { float f = 0; for (int i = 0; i < 6; i++) { float a = x - cx[i], b = y - cy[i]; f += (3.2f + i % 3) / (a * a + b * b + 1); }
    o[y][x] = smooth(0.35f, 1.1f, f) * (0.55f + 0.45f * smooth(0.9f, 2.4f, f)); }
}
// Tetes hujan di air: persamaan gelombang sungguhan
static void water(Img o, float t, float dt, bool start) {
  static float a[H + 2][W + 2], v[H + 2][W + 2], next;
  if (start) memset(a, 0, sizeof a), memset(v, 0, sizeof v), next = 0;
  if (t > next || start) { float cx = fr(1, W), cy = fr(1, H); for (int y = 1; y <= H; y++) for (int x = 1; x <= W; x++) a[y][x] += 1.5f * expf(-((x - cx) * (x - cx) + (y - cy) * (y - cy)) / 3.2f); next = t + fr(0.5f, 1.5f); }
  for (int n = 0; n < 2; n++) {
    for (int y = 1; y <= H; y++) for (int x = 1; x <= W; x++) v[y][x] += (a[y][x - 1] + a[y][x + 1] + a[y - 1][x] + a[y + 1][x] - 4 * a[y][x]) * 0.09f, v[y][x] *= 0.995f;
    for (int y = 1; y <= H; y++) for (int x = 1; x <= W; x++) a[y][x] = (a[y][x] + v[y][x]) * 0.996f;
    for (int y = 1; y <= H; y++) a[y][0] = a[y][1], a[y][W + 1] = a[y][W];
    for (int x = 0; x < W + 2; x++) a[0][x] = a[1][x], a[H + 1][x] = a[H][x];
  }
  EACH o[y][x] = clamp01(0.06f + a[y + 1][x + 1] * 2.6f);
}
// Aurora: tirai cahaya yang menggantung dan bergoyang
static void aurora(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 500);
  EACH { float u = x * 0.13f + 1.3f * noise(x * 0.07f, t * 0.16f, s);
    float ray = noise(u * 3.5f, t * 0.45f, s + 9), bottom = 3 + 5.5f * noise(x * 0.11f, t * 0.22f, s + 20);
    float d = bottom - y; o[y][x] = d < 0 ? clamp01(0.25f + d * 0.5f) * ray : clamp01(1.15f * expf(-d * (0.18f + 0.3f * (1 - ray))) * smooth(0.2f, 0.75f, ray)); }
}
// Galaksi spiral berputar
static void galaxy(Img o, float t, float, bool start) {
  static float s, arms, dir; if (start) s = fr(0, 9), arms = rnd32() & 1 ? 2 : 3, dir = rnd32() & 1 ? 1 : -1;
  float tilt = 2.1f + 0.5f * sinf(t * 0.21f);
  EACH { float a = x - 15.5f, b = (y - 3.5f) * tilt + a * 0.12f * sinf(t * 0.13f), r = sqrtf(a * a + b * b), g = atan2f(b, a);
    float arm = 0.5f + 0.5f * cosf(arms * (g - 2.1f * logf(r + 1.2f)) + dir * 0 - t * 1.1f);
    float tw = hash3(x, y, (int)s) > 0.9f ? 0.35f * (0.5f + 0.5f * sinf(t * 3 + x * 7 + y)) : 0;
    o[y][x] = clamp01(1.3f * expf(-r * r / 9) + powf(arm, 2.2f) * expf(-r * 0.07f) * 0.9f + tw); }
}
// Terowongan: cincin yang terus datang
static void tunnel(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 50);
  float cx = 15.5f + 7 * sinf(t * 0.37f + s), cy = 3.5f + 1.8f * sinf(t * 0.53f);
  EACH { float a = (x - cx) * 0.62f, b = y - cy, r = sqrtf(a * a + b * b) + 0.35f, g = atan2f(b, a);
    float v = 0.5f + 0.5f * sinf(13 / r + t * 3.2f + 2 * sinf(g * 2 + t * 0.6f));
    o[y][x] = powf(v, 1.8f) * smooth(0.4f, 5, r); }
}
// Api dengan gradasi
static void fire(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 300);
  EACH { float up = (7 - y) / 7.0f, n = 0.65f * noise(x * 0.22f, y * 0.33f + t * 2.6f, s + t * 0.5f) + 0.35f * noise(x * 0.5f, y * 0.6f + t * 4.5f, s + 40 + t);
    float gust = 0.75f + 0.6f * noise(x * 0.1f, t * 0.7f, s + 70);
    o[y][x] = powf(clamp01((n * 1.6f * gust - up * 1.15f) * 1.2f + 0.06f), 1.3f); }
}
// Kunang-kunang
static void fireflies(Img o, float t, float, bool start) {
  static float s[14]; if (start) for (float& v : s) v = fr(0, 400);
  memset(o, 0, sizeof(Img));
  for (int i = 0; i < 14; i++) {
    float cx = -2 + 36 * noise(s[i], t * 0.16f, 1), cy = -1.5f + 11 * noise(s[i], t * 0.2f, 7), g = powf(0.5f + 0.5f * sinf(t * (0.8f + (i % 5) * 0.17f) + s[i]), 3);
    EACH { float a = x - cx, b = y - cy; o[y][x] = fminf(1, o[y][x] + g * 1.1f * expf(-(a * a + b * b) * 0.75f)); }
  }
}
// Komet yang menggambar pola Lissajous
static void comet(Img o, float t, float dt, bool start) {
  static Img p; static float a, b, s; if (start) memset(p, 0, sizeof p), a = 2 + rnd32() % 3, b = a + 1 + rnd32() % 2, s = fr(0, 6);
  fade(p, dt, 0.75f);
  for (int n = 0; n < 6; n++) { float q = (t - dt * n / 6) * 0.62f; for (int k = 0; k < 2; k++) { float h = k * 3.14159f;
    dot(p, 15.5f + 15 * sinf(a * q + s + h), 3.5f + 3.4f * sinf(b * q + h * 0.5f + t * 0.05f), 0.45f); } }
  memcpy(o, p, sizeof p);
}
// Untai ganda 3D, yang dekat lebih terang
static void helix(Img o, float t, float, bool start) {
  static float dir; if (start) dir = rnd32() & 1 ? 1 : -1;
  memset(o, 0, sizeof(Img));
  float tw = 0.3f + 0.1f * sinf(t * 0.23f);
  for (int x = 0; x < W; x++) {
    float p = (x - 15.5f) * tw + dir * t * 1.5f, y0 = 3.5f + 3.4f * sinf(p), y1 = 7 - y0, z = cosf(p);
    if (x % 3 == 0) for (int k = 1; k < 8; k++) { float m = k / 8.0f; dot(o, x, y0 + (y1 - y0) * m, 0.14f + 0.12f * (z * (1 - 2 * m))); }
    dot(o, x, y0, 0.55f + 0.45f * z); dot(o, x, y1, 0.55f - 0.45f * z);
  }
}
// Partikel mengikuti arus angin yang tak terlihat
static void flow(Img o, float t, float dt, bool start) {
  static Img p; static float px[26], py[26], age[26], s;
  if (start) { memset(p, 0, sizeof p); s = fr(0, 300); for (int i = 0; i < 26; i++) px[i] = fr(0, W), py[i] = fr(0, H), age[i] = fr(0, 5); }
  fade(p, dt, 0.55f);
  for (int i = 0; i < 26; i++) {
    float g = 9.5f * noise(px[i] * 0.09f, py[i] * 0.16f, s + t * 0.12f);
    px[i] += cosf(g) * 9 * dt; py[i] += sinf(g) * 5.5f * dt; age[i] -= dt;
    if (age[i] < 0 || px[i] < -1 || px[i] > W || py[i] < -1 || py[i] > H) px[i] = fr(0, W), py[i] = fr(0, H), age[i] = fr(2, 6);
    dot(p, px[i], py[i], fminf(1, 5.5f * dt + 0.06f));
  }
  memcpy(o, p, sizeof p);
}
// Tinta larut: noise yang membengkokkan dirinya sendiri
static void ink(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 300);
  EACH { float a = noise(x * 0.1f, y * 0.16f, s + t * 0.17f), b = noise(x * 0.1f + 5, y * 0.16f + 9, s + t * 0.14f);
    float v = noise(x * 0.09f + 2.6f * a, y * 0.16f + 2.6f * b, s + 50 + t * 0.1f);
    o[y][x] = powf(0.5f + 0.5f * sinf(v * 11 + t * 0.5f), 1.9f); }
}
// Pita puntir yang berputar
static void twist(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 9);
  memset(o, 0, sizeof(Img));
  for (int x = 0; x < W; x++) {
    float g = t * 1.1f + 2.3f * sinf(x * 0.11f + t * 0.45f + s) + 1.1f * sinf(t * 0.31f), c = 3.5f + 0.9f * sinf(x * 0.16f - t * 0.9f);
    for (int k = 0; k < 4; k++) {
      float a = g + k * 1.5708f, y0 = c + 3 * sinf(a), y1 = c + 3 * sinf(a + 1.5708f);
      if (y1 <= y0) continue;                       // sisi yang membelakangi
      float light = 0.08f + 0.85f * powf((y1 - y0) / 4.25f, 2) * (k % 2 ? 1 : 0.45f);
      for (int y = 0; y < H; y++) { float cover = fminf(y + 0.5f, y1) - fmaxf(y - 0.5f, y0); if (cover > 0) o[y][x] = fminf(1, o[y][x] + cover * light); }
    }
  }
}
// Kaleidoskop: satu pola dicerminkan ke empat arah
static void kaleido(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 300);
  EACH { float a = fabsf(x - 15.5f), b = fabsf(y - 3.5f), c = cosf(t * 0.19f), d = sinf(t * 0.19f), u = a * c - b * 1.7f * d, v = a * d + b * 1.7f * c;
    float q = sinf(u * 0.75f + t * 0.9f) + sinf(v * 0.85f - t * 0.7f) + sinf((a + b * 2) * 0.5f - t * 1.3f + s);
    o[y][x] = smooth(0.1f, 2.3f, fabsf(q)); }
}
// Moire: dua kipas lingkaran yang saling lewat
static void moire(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 9);
  float x0 = 15.5f + 12 * sinf(t * 0.31f + s), y0 = 3.5f + 5 * cosf(t * 0.23f), x1 = 15.5f - 13 * sinf(t * 0.27f), y1 = 3.5f - 6 * cosf(t * 0.35f + s);
  EACH { float a = sinf(1.15f * sqrtf((x - x0) * (x - x0) + (y - y0) * (y - y0)) - t * 1.4f), b = sinf(1.15f * sqrtf((x - x1) * (x - x1) + (y - y1) * (y - y1)) - t * 1.1f);
    o[y][x] = powf(clamp01(0.5f + 0.5f * a * b + 0.18f * (a + b)), 1.7f); }
}
// Kembang api dengan gravitasi dan ekor
static void fireworks(Img o, float t, float dt, bool start) {
  struct Spark { float x, y, vx, vy, life; }; static Spark q[70]; static Img p; static float next, rx, ry, rvy; static bool rocket;
  if (start) memset(p, 0, sizeof p), memset(q, 0, sizeof q), next = 0, rocket = false;
  fade(p, dt, 0.3f);
  if (!rocket && (start || t > next)) rocket = true, rx = fr(4, 28), ry = 8, rvy = -fr(9, 11.5f);
  if (rocket) {
    ry += rvy * dt; rvy += 7.5f * dt; dot(p, rx, ry, 0.6f);
    if (ry < 1.2f || rvy > -3.5f) {
      rocket = false; next = t + fr(0.25f, 1.5f); int kind = rnd32() % 3, n = 0;
      for (Spark& k : q) if (k.life <= 0 && n < 26) { float g = n * 0.2417f, v = kind == 0 ? 7 : kind == 1 ? (n % 2 ? 8 : 4) : fr(1, 9); k = {rx, ry, cosf(g) * v * 1.25f, sinf(g) * v * 0.75f, fr(0.9f, 1.7f)}; n++; }
      for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) dot(p, rx + i, ry + j, 0.9f);
    }
  }
  for (Spark& k : q) if (k.life > 0) { k.life -= dt; k.vx *= 1 - 1.5f * dt; k.vy = k.vy * (1 - 1.5f * dt) + 3.2f * dt; k.x += k.vx * dt; k.y += k.vy * dt; dot(p, k.x, k.y, clamp01(k.life) * 0.5f); }
  memcpy(o, p, sizeof p);
}
// Game of Life yang meninggalkan jejak pudar
static void life(Img o, float t, float dt, bool start) {
  static uint8_t g[H][W], old[H][W]; static Img p; static float next;
  if (start) { memset(p, 0, sizeof p); next = 0; EACH g[y][x] = rnd32() % 10 < 3; }
  if (start || t > next) {
    uint8_t n[H][W]; int alive = 0, same = 0; next = t + 0.16f;
    EACH { int c = 0; for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) if (i || j) c += g[(y + j + H) % H][(x + i + W) % W];
      n[y][x] = c == 3 || (c == 2 && g[y][x]); alive += n[y][x]; same += n[y][x] == old[y][x]; }
    memcpy(old, g, sizeof g); memcpy(g, n, sizeof g);
    if (alive < 12 || same > 252) { int cx = rnd32() % W; for (int k = 0; k < 34; k++) g[rnd32() % H][(cx + rnd32() % 12) % W] = 1; }
  }
  fade(p, dt, 0.5f);
  EACH { if (g[y][x]) p[y][x] += (1 - p[y][x]) * fminf(1, dt * 14); o[y][x] = p[y][x]; }
}
// Hujan meteor miring, beda kedalaman
static void meteors(Img o, float t, float dt, bool start) {
  static Img p; static float mx[9], my[9], sp[9]; 
  if (start) { memset(p, 0, sizeof p); for (int i = 0; i < 9; i++) mx[i] = fr(0, 44), my[i] = fr(-10, 8), sp[i] = fr(0.3f, 1); }
  fade(p, dt, 0.28f);
  for (int i = 0; i < 9; i++) {
    for (int n = 0; n < 3; n++) { mx[i] -= 19 * sp[i] * dt / 3; my[i] += 7.5f * sp[i] * dt / 3; dot(p, mx[i], my[i], 0.16f + 0.5f * sp[i] * sp[i]); }
    if (mx[i] < -2 || my[i] > 9) mx[i] = fr(6, 46), my[i] = fr(-4, -1), sp[i] = fr(0.3f, 1);
  }
  EACH { float tw = hash3(x, y, 77) > 0.94f ? 0.3f * (0.5f + 0.5f * sinf(t * 2.3f + x * 5 + y * 3)) : 0; o[y][x] = fminf(1, p[y][x] + tw); }
}
// Ombak malam: tiga lapis dengan puncak berkilau
static void ocean(Img o, float t, float, bool start) {
  static float s; if (start) s = fr(0, 90);
  float mx = 24 + 3 * sinf(t * 0.05f);
  EACH { float a = x - mx, b = y - 1.6f; o[y][x] = clamp01(2.3f - sqrtf(a * a + b * b)) * 0.9f; if (hash3(x, y, 5) > 0.93f && y < 4) o[y][x] = fmaxf(o[y][x], 0.3f * (0.5f + 0.5f * sinf(t * 2 + x * 9))); }
  for (int l = 0; l < 3; l++) for (int x = 0; x < W; x++) {
    float h = 4 + l * 1.3f + (0.7f + l * 0.3f) * sinf(x * (0.42f - l * 0.09f) + t * (0.7f + l * 0.5f) + s + l * 2) + 0.9f * (noise(x * 0.2f, t * 0.4f, s + l * 11) - 0.5f);
    for (int y = 0; y < H; y++) { float d = y - h; if (d > -0.5f) { float c = clamp01(d + 0.5f), v = expf(-fmaxf(d, 0) * 1.5f) * (0.45f + 0.25f * l) + 0.03f; o[y][x] += (v - o[y][x]) * c; } }
  }
}
// Pendulum: 32 bandul dengan tempo sedikit berbeda, kacau lalu serempak lagi
static void pendulum(Img o, float t, float dt, bool start) {
  static Img p; if (start) memset(p, 0, sizeof p);
  fade(p, dt, 0.16f);
  for (int x = 0; x < W; x++) dot(p, x, 3.5f + 3.4f * cosf((t + 2) * (1.2f + x * 0.0785f)), fminf(1, 9 * dt));
  memcpy(o, p, sizeof p);
}

typedef void (*Art)(Img, float, float, bool);
static const Art ARTS[] = {lava, water, galaxy, fireworks, aurora, twist, comet, ink, pendulum, fire, kaleido, meteors,
                           tunnel, life, ocean, helix, flow, moire, fireflies};
constexpr int ART_COUNT = sizeof ARTS / sizeof ARTS[0];

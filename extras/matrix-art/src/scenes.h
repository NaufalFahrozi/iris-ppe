// Adegan Naruto di luar mata. Tiap adegan 12 detik.
#pragma once
#include "art.h"

static void stamp(Img o, const char* const* rows, float x0, int y0, float v) {
  int a = (int)lroundf(x0);
  for (int y = 0; y < H; y++) for (int x = 0; rows[y][x]; x++) { int X = a + x, Y = y0 + y; if (rows[y][x] == '#' && X >= 0 && X < W && Y >= 0 && Y < H) o[Y][X] = fmaxf(o[Y][X], v); }
}
static float bump01(float a, float b, float t) { return smooth(a, a + 0.25f, t) * (1 - smooth(b - 0.25f, b, t)); }
static float seg(float a, float b, float t) { return clamp01((t - a) / (b - a)); }

// Pelat ikat kepala Konoha: lambangnya terukir sendiri, lalu digores ala ninja buronan
static float konoha(Img o, float t, float) {
  static const char* const LEAF[] = {"...######.....", "..#......##...", ".#..####...#..", ".#.#....#...#.", ".#.#.##.#..##.", ".#.#..#.#.#...", "##..##..#.....", "##.#####......"};
  float cut = seg(6.4f, 6.75f, t), shake = t > 6.4f && t < 7 ? 1.3f * sinf(t * 70) * (7 - t) : 0;
  EACH o[y][x] = x > 0 && x < 31 ? 0.27f * smooth(0, 0.8f, t) : 0;
  for (int s = 0; s < 2; s++) for (int j = 2; j < 6; j += 3) o[j][s ? 28 : 3] = 0.75f * smooth(0.3f, 1, t);
  for (int y = 0; y < 8; y++) for (int x = 0; x < 14; x++) if (LEAF[y][x] == '#') {   // terukir dari tengah pusaran ke luar
    float d = sqrtf((x - 6) * (x - 6) * 0.6f + (y - 4) * (y - 4)), at = 0.9f + d * 0.42f, v = smooth(at, at + 0.15f, t); int X = 9 + x + (int)lroundf(shake);
    o[y][X] += (fminf(1, 0.85f + 0.5f * expf(-(t - at) * 4)) - o[y][X]) * v;
  }
  float g = (t - 4.4f) * 34; if (t < 6.4f || t > 8.5f) { if (t > 8.5f) g = (t - 9.3f) * 34; EACH { float d = x + y - g; o[y][x] = fminf(1, o[y][x] + 0.6f * expf(-d * d * 0.25f)); } }
  if (cut > 0) EACH { float d = y - (5.4f - x * 0.12f); if (x < cut * 33) { float hot = expf(-(t - 6.4f - x * 0.011f) * 2.2f); if (fabsf(d) < 0.95f) o[y][x] *= 0.12f; if (fabsf(d) < 0.55f) o[y][x] = 0.12f + 0.88f * hot; } }
  return t > 6.4f && t < 6.9f;
}
// Awan Akatsuki melayang dua lapis
static float akatsuki(Img o, float t, float) {
  memset(o, 0, sizeof(Img));
  for (int l = 0; l < 2; l++) for (int i = 0; i < 2; i++) {
    float span = 46, cx = fmodf(t * (l ? 5.2f : 2.6f) + i * 23 + l * 11, span) - 7, cy = (l ? 3.9f : 2.6f) + 0.6f * sinf(t * 0.8f + i * 2 + l), k = l ? 1 : 0.62f;
    EACH { float a = (x - cx) / k, b = (y - cy) / k, d = 99; static const float C[4][3] = {{-4.6f, 0.9f, 1.9f}, {-0.8f, -0.9f, 2.8f}, {3, 0.1f, 2.2f}, {5.6f, 1.2f, 1.5f}};
      for (auto& c : C) d = fminf(d, sqrtf((a - c[0]) * (a - c[0]) + (b - c[1]) * (b - c[1])) - c[2]);
      d = fmaxf(d, b - 2.5f); if (d > 0.6f) continue;
      float rim = smooth(0.75f, 0.1f, fabsf(d + 0.35f)), curl = fabsf(sqrtf((a + 0.4f) * (a + 0.4f) + (b - 0.2f) * (b - 0.2f)) - 1.1f) < 0.45f && a < 0.5f ? 0.5f : 0;
      o[y][x] = (l ? 1 : 0.5f) * (0.34f + 0.66f * fmaxf(rim, curl)); }
  }
  return 0;
}
// Lari Naruto, lalu Kage Bunshin, lalu satu pasukan lewat
static float runner(Img o, float t, float dt) {
  static const char* const R[3][8] = {{".......##.", ".......##.", "##...###..", ".######...", "....##....", "...####...", ".##...#...", "#.....##.."},
    {".......##.", ".......##.", "##...###..", ".######...", "....##....", "....##....", "..###.....", "....##...."}, {".......##.", ".......##.", "##...###..", ".######...", "....##....", "...###....", ".##..#....", ".....##..."}};
  static const int STEP[] = {0, 1, 2, 1};
  memset(o, 0, sizeof(Img));
  float speed = t < 7.6f ? 26 : 40;
  for (int y = 0; y < 8; y++) for (int i = 0; i < 2; i++) { float x0 = 40 - fmodf(t * speed * (1 + 0.25f * (y * 5 % 3)) + y * 17 + i * 29, 58), len = 3 + y * 3 % 5; for (int q = 0; q < len; q++) dot(o, x0 + q, y, 0.2f); }
  int leg = (int)(t * 13);
  #define RUN(x, n) stamp(o, R[STEP[(leg + (n)) & 3]], x, 0, 1)
  float poof = 0;
  if (t < 3.6f) RUN(-11 + 22 * smooth(0.2f, 1.8f, t), 0);
  else if (t < 7.6f) { float s = smooth(3.7f, 4.1f, t), away = powf(seg(6.8f, 7.6f, t), 2) * 36; RUN(11 + away, 0); if (t > 3.8f) RUN(11 - 11 * s + away, 1), RUN(11 + 11 * s + away, 2); poof = 1 - smooth(3.9f, 4.9f, t); }
  else for (int i = 0; i < 9; i++) RUN(-12 - i * 9 + (t - 7.6f) * 31, i);
  #undef RUN
  if (poof > 0) { float R = 3 + 15 * smooth(3.6f, 4.2f, t); EACH { float d = fabsf(x - 15.5f), n = noise(x * 0.5f, y * 0.6f - t * 3, t * 2); if (d < R + 3 * n) o[y][x] = fmaxf(o[y][x] * (1 - poof), poof * (0.25f + 0.9f * n)); } }
  return poof > 0.7f;
}
// Sembilan ekor mengibas, lalu mata Kyuubi melotot dari gelap
static float tails(Img o, float t, float dt) {
  static Img p; if (t < 0.1f) memset(p, 0, sizeof p);
  float up = smooth(0.2f, 2.2f, t) * (1 - smooth(7, 7.8f, t));
  fade(p, dt, 0.07f);
  if (up > 0) for (int i = 0; i < 9; i++) for (int n = 0; n < 22; n++) {
    float s = n / 21.0f * up, side = i - 4, x = 15.5f + side * 4.1f * powf(s, 0.75f) + 2.3f * s * sinf(t * 2.6f + i * 1.1f - s * 3.5f), y = 8 - s * (8.6f - fabsf(side) * 0.95f) + 0.8f * s * cosf(t * 2.1f + i);
    dot(p, x, y, (0.12f + 0.3f * s * s) * fminf(1, dt * 30));
  }
  memcpy(o, p, sizeof p);
  float open = smooth(8, 8.25f, t) * (1 - smooth(11.3f, 11.6f, t)) * (fabsf(t - 9.6f) < 0.09f ? 0.1f : 1), roar = bump01(10.1f, 11.2f, t);
  if (open > 0) EACH {
    float fx = x - 15.5f + roar * 1.2f * sinf(t * 80), side = fx < 0 ? -1 : 1, a = fx * side - 7.5f, b = y - 3.5f + a * 0.42f, e = a * a / 26 + b * b / (6.5f * open * open + 0.01f);
    float v = smooth(1.15f, 0.8f, e) * (fabsf(a + 0.3f) < 0.75f ? 0 : 0.95f); o[y][x] = fmaxf(v, roar * 0.55f * noise(x * 0.5f, y * 0.5f + t * 9, t * 3) * (v > 0 ? 0 : 1));
  }
  return roar;
}
// Bijuudama: energi terkumpul, memadat, ditembakkan, meledak
static float bijuudama(Img o, float t, float dt) {
  static float a[30], d[30]; static Img p; if (t < 0.1f) { memset(p, 0, sizeof p); for (int i = 0; i < 30; i++) a[i] = fr(0, 6.28f), d[i] = fr(4, 19); }
  fade(p, dt, 0.12f); float charge = t < 4.3f, bx = 15.5f - 11.5f * smooth(4.3f, 5, t);
  for (int i = 0; i < 30; i++) { d[i] -= dt * (4 + 42 / (d[i] + 1)); a[i] += dt * 9 / (d[i] + 2); if (d[i] < 1 && charge) d[i] = fr(13, 19), a[i] = fr(0, 6.28f); if (d[i] > 1) dot(p, 15.5f + cosf(a[i]) * d[i], 3.5f + sinf(a[i]) * d[i] * 0.45f, 0.35f); }
  float R = 0.5f + 3.4f * smooth(0, 4, t) - 2.7f * smooth(4.3f, 4.9f, t), beam = smooth(5.3f, 5.5f, t) * (1 - smooth(8, 8.3f, t)), front = (t - 5.3f) * 75, boom = smooth(7.5f, 8.3f, t), dark = smooth(8.5f, 10, t);
  float jx = t > 4.9f && t < 8 ? 0.7f * sinf(t * 90) : 0;
  EACH {
    float X = x - bx - jx, Y = y - 3.5f, r = sqrtf(X * X + Y * Y), v = p[y][x] * 0.8f;
    if (t < 8.3f) v = fmaxf(v, smooth(R + 0.7f, R - 0.5f, r) * (r < R * 0.55f ? 0.35f + 0.3f * sinf(t * 20 + r * 3) : 1));
    if (beam > 0 && X > 0 && X < front) { float w = (1 + 2.6f * smooth(0, 16, X)) * beam + 0.9f * (noise(x * 0.5f - t * 26, y * 0.3f, t * 5) - 0.5f) * 2, e = fabsf(Y); v = fmaxf(v, smooth(w + 0.8f, w - 0.5f, e) * (e < w * 0.5f ? 1 : 0.55f)); }
    if (boom > 0) { float e = sqrtf((x - 33) * (x - 33) + Y * Y * 2) - boom * 50; if (e < 0) v = fmaxf(v, 1); float n = noise(x * 0.35f, y * 0.5f + t * 1.6f, t * 0.7f); v = v * (1 - dark) + dark * clamp01((n - 0.35f - 0.3f * (1 - y / 7.0f)) * 2.2f); }
    o[y][x] = v;
  }
  return fmaxf(beam, t > 7.5f && t < 9);
}
// Shuriken bertebaran, beradu di tengah, ditutup Fuma Shuriken raksasa
static float shuriken(Img o, float t, float dt) {
  static Img p; static float sx[16], sy[16], vx[16], vy[16], life; if (t < 0.1f) memset(p, 0, sizeof p), life = 0;
  fade(p, dt, 0.09f); float hit = 0;
  auto star = [&](float cx, float cy, float Rx, float Ry, float g, float v) {
    EACH { float a = (x - cx) / Rx, b = (y - cy) / Ry, r = sqrtf(a * a + b * b); if (r > 1.1f) continue; float q = atan2f(b, a) + g, w = fabsf(q / 1.5708f - floorf(q / 1.5708f + 0.5f)) * 2, e = 0.3f + 0.75f * powf(1 - w, 1.7f);
      o[y][x] = fmaxf(o[y][x], v * smooth(e + 0.12f, e - 0.12f, r) * smooth(0.08f, 0.24f, r)); } };
  memset(o, 0, sizeof(Img));
  if (t < 4.2f) for (int i = 0; i < 4; i++) { float q = (t - 0.2f - i * 0.95f) / 0.85f; if (q < 0 || q > 1) continue; float dir = i & 1 ? -1 : 1, cx = 15.5f + dir * (q * 46 - 23); star(cx, 3.5f + (i % 3 - 1) * 1.2f, 3.9f, 3.9f, t * 22 * dir, 1); for (int n = 3; n < 14; n++) dot(p, cx - dir * n, 3.5f + (i % 3 - 1) * 1.2f, 0.12f); }
  else if (t < 6.6f) { float q = seg(4.3f, 4.95f, t); if (q < 1) star(-5 + 17 * q, 3.5f, 3.9f, 3.9f, t * 24, 1), star(36 - 17 * q, 3.5f, 3.9f, 3.9f, -t * 24, 1);
    else { if (life <= 0) for (int i = 0; i < 16; i++) { float g = fr(0, 6.28f), v = fr(7, 24); sx[i] = 15.5f; sy[i] = 3.5f; vx[i] = cosf(g) * v; vy[i] = sinf(g) * v * 0.5f; } life = 1; hit = 1 - seg(4.95f, 5.4f, t); for (int i = 0; i < 16; i++) { sx[i] += vx[i] * dt; sy[i] += vy[i] * dt; vy[i] += 14 * dt; dot(p, sx[i], sy[i], 0.6f); } EACH o[y][x] = fmaxf(o[y][x], hit * expf(-fabsf(x - 15.5f) * 0.22f * (2 - hit))); } }
  else { float s = smooth(6.7f, 8, t) + 1.5f * powf(seg(10.6f, 11.8f, t), 2); star(15.5f, 3.5f, 0.5f + 16 * s, 0.3f + 4.5f * s, 3 * t + 9 * smooth(7.5f, 10.5f, t) * (t - 7.5f), 1); }
  EACH o[y][x] = fmaxf(o[y][x], p[y][x]);
  return hit;
}
// Chibaku Tensei: tanah terangkat dan menggumpal jadi bulan
static float chibaku(Img o, float t, float dt) {
  static float x0[34], y0[34], vx[34], vy[34]; static Img p; if (t < 0.1f) { memset(p, 0, sizeof p); for (int i = 0; i < 34; i++) x0[i] = fr(-2, 34), y0[i] = fr(8, 18), vx[i] = vy[i] = 0; }
  float R = 0.5f + 3.5f * smooth(1, 7.5f, t), crack = smooth(8.4f, 9.6f, t), burst = smooth(9.8f, 10.9f, t); fade(p, dt, 0.06f);
  for (int i = 0; i < 34; i++) { float a = 15.5f - x0[i], b = 3.5f - y0[i], d = sqrtf(a * a + b * b) + 0.1f;
    if (burst > 0) { vx[i] -= a / d * 90 * dt; vy[i] -= b / d * 40 * dt; } else { float g = 30 / (d + 2); vx[i] += (a / d * g - b / d * g * 0.35f) * dt; vy[i] += (b / d * g + a / d * g * 0.2f - (y0[i] > 6 ? 5 : 0)) * dt; vx[i] *= 1 - 0.7f * dt; vy[i] *= 1 - 0.7f * dt; if (d < R && t < 8) x0[i] = fr(-2, 34), y0[i] = fr(8, 12), vx[i] = vy[i] = 0; }
    x0[i] += vx[i] * dt; y0[i] += vy[i] * dt; dot(p, x0[i], y0[i], 0.45f); }
  EACH { float a = x - 15.5f, b = y - 3.5f, d = sqrtf(a * a + b * b), v = 0;
    if (d < R + 0.6f) { float h = sqrtf(fmaxf(0, 1 - d * d / (R * R + 0.5f))), rock = noise(asinf(clamp01((a / R + 1) / 2) * 2 - 1) * 1.6f + t * 0.9f, b * 0.55f, 5), light = clamp01(0.35f + 0.75f * h - 0.09f * a); v = smooth(R + 0.6f, R - 0.3f, d) * light * (0.35f + 0.8f * rock); if (crack > 0 && fabsf(rock - 0.5f) < 0.1f * crack) v = 1; }
    float e = d - burst * 26; v = v * (1 - burst) + (burst > 0 && burst < 1 ? expf(-e * e * (e > 0 ? 0.3f : 0.03f)) * (1 - burst * 0.4f) : 0); o[y][x] = fmaxf(v, p[y][x]); }
  return burst > 0 && burst < 1;
}
// Pusaran Uzumaki yang menyedot
static float uzumaki(Img o, float t, float) {
  float tight = 1.25f - 0.55f * sinf(t * 0.5f), sink = smooth(9.5f, 11.8f, t);
  EACH { float a = (x - 15.5f) * 0.55f, b = y - 3.5f, d = sqrtf(a * a + b * b) * (1 + 5 * sink) + 0.01f, g = atan2f(b, a), v = 0.5f + 0.5f * sinf(g + d * tight + t * (3.2f + 0.45f * t)); o[y][x] = smooth(0.25f, 0.8f, v) * smooth(0, 1.2f, t * 8 - d + 0.5f) * (d > 9 ? 0 : 1); }
  return 0;
}

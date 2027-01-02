// Mata-mata di Naruto. Sepasang mata melirik, pupilnya berputar, lalu kamera zoom ke satu mata.
#pragma once
#include <stdlib.h>
#include "art.h"
#include "scenes.h"

enum Kind { TOMOE, ITACHI, KAKASHI, SASUKE, SHISUI, MADARA, ETERNAL, RINNEGAN, RINNE_SHARINGAN, SASUKE_RINNEGAN, SAGE, KURAMA, KURAMA_SAGE, BYAKUGAN, TENSEIGAN, SHUKAKU, DANZO, PARADE, UZUMAKI, KONOHA, AKATSUKI, RUNNER, TAILS, BIJUUDAMA, SHURIKEN, CHIBAKU, KINDS };
static const char* const KIND_NAME[] = {"Sharingan", "Mangekyou Itachi", "Mangekyou Kakashi + Kamui", "Mangekyou Sasuke + Chidori", "Mangekyou Shisui", "Mangekyou Madara",
  "Eternal Mangekyou Sasuke", "Rinnegan", "Rinne Sharingan", "Rinnegan Sasuke", "Sage Mode", "Kurama", "Kurama + Sage Mode", "Byakugan", "Tenseigan", "Shukaku", "Lengan Danzo", "Semua mata",
  "Pusaran Uzumaki", "Lambang Konoha", "Awan Akatsuki", "Lari Naruto + Kage Bunshin", "Ekor Kyuubi", "Bijuudama", "Shuriken", "Chibaku Tensei"};
static volatile int kindNow = -1;
static float lamp[3];                       // hijau, kuning, merah

static float turn(float a, int n) { float p = 6.28319f / n; return a - p * floorf(a / p + 0.5f); }   // sudut ke lengan terdekat, -p/2..p/2
static bool tomoe(float r, float a, int n, float ring, float size) {
  float d = turn(a, n), u = r * cosf(d) - ring, v = r * sinf(d);
  if (u * u + v * v < size * size) return true;
  float p = 6.28319f / n, tail = fminf(1.15f, p * 0.8f); if (d < 0) d += p;
  return d < tail && fabsf(r - ring - size * 0.75f * d / tail) < size * 0.85f * (1 - d / tail);
}
static bool blades(float r, float a, int n, float bend, float width) {
  float d = turn(a - bend * r, n); return r < 0.97f && fabsf(d) * r < width * (1 - r) + 0.02f && fabsf(d) < 3.2f / n;
}
static int petals(float u, float v, bool& line) {
  int c = 0; line = false;
  for (int k = 0; k < 3; k++) { static const float C[] = {1, 0.5f, -0.5f}, S[] = {0, 0.866f, 0.866f};
    float p = u * C[k] + v * S[k], q = v * C[k] - u * S[k], e = p * p / 0.92f + q * q / 0.1f; if (e < 1) c++; if (e > 0.7f && e < 1.15f) line = true; }
  return c;
}

// Terang satu titik di bola mata. (u, v) sudah diputar, r = 1 di tepi iris; white = terang bagian putihnya
static float pattern(int kind, float u, float v, float t, int n, float white) {
  constexpr float RED = 0.92f, DARK = 0.0f;
  float r = sqrtf(u * u + v * v);
  if (kind == RINNEGAN || kind == RINNE_SHARINGAN || kind == SASUKE_RINNEGAN) {   // cincinnya memenuhi bola mata
    if (r < 0.17f) return DARK;
    float ring = 0.5f + 0.5f * cosf((r - 0.48f - (kind == RINNEGAN ? t * 0.11f : 0)) * 12.566f), base = kind == RINNE_SHARINGAN ? 0.95f : 0.68f;
    if (kind != RINNEGAN) { float a = atan2f(v, u); int m = 3; if (tomoe(r, a, m, 0.48f, 0.17f) || tomoe(r, a + 1.05f, m, 0.98f, 0.17f) || (kind == RINNE_SHARINGAN && tomoe(r, a, m, 1.48f, 0.17f))) return DARK; return base * (0.42f + 0.58f * ring); }
    return base * (0.12f + 0.88f * ring * ring);
  }
  if (r > 1) return kind == SHUKAKU ? 0 : white;
  switch (kind) {
    case TOMOE: return r < 0.2f || tomoe(r, atan2f(v, u), n, 0.58f, 0.215f) ? DARK : RED;
    case ITACHI: return r > 0.17f && blades(r, atan2f(v, u), 3, 1.7f, 0.62f) ? DARK : RED;
    case KAKASHI: { float a = atan2f(v, u); bool hook = r > 0.3f && r < 0.95f && fabsf(turn(a + 2.6f * r, 3)) * r < 0.34f * smooth(0.97f, 0.6f, r) * smooth(0.1f, 0.5f, r);
      return r < 0.27f || hook ? DARK : RED; }
    case SHISUI: return r > 0.2f && blades(r, atan2f(v, u), 4, 0.7f, 0.5f) ? DARK : RED;
    case MADARA: { float a = turn(atan2f(v, u), 3), x = r * cosf(a) - 0.63f, y = r * sinf(a), d = x * x + y * y;
      if (d < 0.014f) return RED; return (r > 0.16f && r < 0.4f) || d < 0.075f ? DARK : RED; }
    case SASUKE: { bool line; int c = petals(u, v, line); if (r < 0.13f) return RED; return c ? (line && c > 1 ? 0.5f : DARK) : RED; }
    case ETERNAL: { bool line; int c = petals(u, v, line); if (r < 0.6f && blades(r / 0.6f, atan2f(v, u), 3, 1.7f, 0.6f) && r > 0.1f) return RED; return c ? DARK : RED; }
    case SAGE: return fabsf(v) < 0.21f && fabsf(u) < 0.72f ? DARK : 0.75f;
    case KURAMA: return fabsf(u) < 0.25f * (1 - v * v * 0.9f) ? DARK : RED;
    case KURAMA_SAGE: return (fabsf(u) < 0.2f && fabsf(v) < 0.8f) || (fabsf(v) < 0.2f && fabsf(u) < 0.8f) ? DARK : 0.85f;
    case BYAKUGAN: return r > 0.86f ? 0.3f : 0.62f + 0.12f * (r < 0.4f);
    case TENSEIGAN: { float a = atan2f(v, u), e = 0.5f + 0.5f * cosf(a * 6); return r < 0.18f ? 1 : r < 0.45f + 0.42f * e * e ? (r < 0.34f ? DARK : 0.3f) : 0.9f; }
    case SHUKAKU: { float a = fabsf(u), b = fabsf(v); float p = a - 0.62f, q = b - 0.62f; if (fminf(a, b) * 3.2f + fmaxf(a, b) < 0.72f) return DARK;
      return p * p + q * q < 0.022f ? DARK : 0.9f; }
  }
  return 0;
}

// Motif yang diam digambar sekali ke tabel 64x64, sesudah itu tinggal dibaca. Tanpa ini ESP32 cuma dapat 13 FPS.
constexpr int TEX = 64;
static uint8_t* tex[KINDS + 2];              // dua terakhir: tomoe 1 dan 2
static float reach(int kind) { return kind == RINNE_SHARINGAN || kind == SASUKE_RINNEGAN ? 1.75f : 1.03f; }
static void bake() {
  for (int i = 0; i < KINDS + 2; i++) {
    int kind = i < KINDS ? i : TOMOE; if (kind >= DANZO || kind == RINNEGAN) continue;
    tex[i] = (uint8_t*)malloc(TEX * TEX); if (!tex[i]) continue;
    for (int b = 0; b < TEX; b++) for (int a = 0; a < TEX; a++) tex[i][b * TEX + a] = (uint8_t)(255 * clamp01(pattern(kind, ((a + 0.5f) * 2 / TEX - 1) * reach(kind), ((b + 0.5f) * 2 / TEX - 1) * reach(kind), 0, i < KINDS ? 3 : i - KINDS + 1, 0)));
  }
}
struct Motif {
  const uint8_t* p; float k; int kind;
  Motif(int kind, int n) : p(tex[kind == TOMOE && n < 3 ? KINDS + n - 1 : kind]), k(TEX / 2 / reach(kind)), kind(kind) {}
  float at(float u, float v, float t) const {
    if (!p) return kind == RINNEGAN ? pattern(kind, u, v, t, 3, 0) : 0;
    float a = u * k + TEX / 2, b = v * k + TEX / 2;
    return a >= 0 && b >= 0 && a < TEX && b < TEX ? p[(int)b * TEX + (int)a] * (1 / 255.0f) : 0;
  }
};

static float bump(float a, float b, float t) { return smooth(a, a + 0.6f, t) * (1 - smooth(b - 0.6f, b, t)); }

// Jurus tiap mata, digambar di atas matanya. k = kekuatan 0..1, q = detik sejak jurus mulai
static float jutsu(int kind, Img o, float t, float q, float k, float dt) {
  static Img fx; static float timer, px[18], py[18];
  if (k <= 0) { memset(fx, 0, sizeof fx); timer = 0; for (int i = 0; i < 18; i++) px[i] = fr(0, W), py[i] = fr(0, H); return 0; }
  float flash = 0;
  switch (kind) {
    case ITACHI: case KURAMA:                                            // Amaterasu; chakra Kyuubi
      fire(fx, t, dt, false);
      EACH o[y][x] = kind == ITACHI ? o[y][x] * (1 - 0.8f * k) + fx[y][x] * k : fmaxf(o[y][x], fx[y][x] * k * 0.75f * smooth(4, 13, fabsf(x - 15.5f)));
      break;
    case SASUKE: case ETERNAL:                                           // Chidori mendatar; Kirin menyambar dari langit
      fade(fx, dt, 0.1f); timer -= dt;
      if (timer < 0) {
        timer = fr(0.05f, 0.24f); flash = 1;
        if (kind == SASUKE) { float yy = fr(1, 6); for (int x = 0; x < W; x++) { yy = fminf(7, fmaxf(0, yy + fr(-1.4f, 1.4f))); fx[(int)yy][x] = 1; if (rnd32() % 6 == 0) fx[rnd32() % H][x] = 0.7f; } }
        else { float xx = fr(3, 29), dir = fr(-1, 1); for (int y = 0; y < H; y++) { xx += dir + fr(-1.6f, 1.6f); for (int w = 0; w < 2; w++) { int a = (int)xx + w; if (a >= 0 && a < W) fx[y][a] = 1; } } EACH fx[y][x] = fmaxf(fx[y][x], 0.22f); }
      }
      EACH o[y][x] = fmaxf(o[y][x] * (1 - 0.6f * k), fx[y][x] * k);
      break;
    case SHISUI: {                                                       // Kotoamatsukami: gambarnya bergelombang
      Img a; memcpy(a, o, sizeof a);
      EACH { float u = x + k * 5 * sinf(y * 0.9f + q * 5) , f = u - floorf(u); int i = ((int)floorf(u) + W * 2) % W; o[y][x] = a[y][i] * (1 - f) + a[y][(i + 1) % W] * f; }
      break; }
    case MADARA: {                                                       // Tengai Shinsei: meteor jatuh, layar berguncang
      float p = fmodf(q, 1.55f) / 1.15f, mx = 30 - 15 * p, my = -5 + 10 * p, hit = p > 1 ? 1 - (p - 1) / 0.35f : 0;
      EACH { float a = x - mx, b = y - my, d = sqrtf(a * a + b * b), tail = a > 0 ? expf(-fabsf(b + a * 0.66f) * 0.55f - a * 0.13f) * (0.6f + 0.4f * noise(x * 0.8f, y * 0.8f + t * 9, t)) : 0;
        float v = p < 1 ? fmaxf(smooth(3.6f, 2.6f, d), tail) : 0, r = fabsf(x - 15.5f) - (p - 1) * 75;
        if (hit > 0) v = fmaxf(hit, expf(-r * r * 0.05f)); o[y][x] = o[y][x] * (1 - 0.75f * k) + v * k * 0.95f; }
      flash = hit; break; }
    case RINNEGAN: {                                                     // Shinra Tensei: gelombang kejut dari tengah
      float p = fmodf(q, 1.5f), R = p < 0.45f ? 3 * (1 - p / 0.45f) : (p - 0.45f) * 27;
      EACH { float a = x - 15.5f, b = (y - 3.5f) * 1.4f, d = sqrtf(a * a + b * b), e = d - R; if (p < 0.45f) { o[y][x] *= 1 - k * smooth(R + 1, R + 9, d); continue; }
        float v = e > 0 ? expf(-e * e * 0.25f) : expf(-e * e * 0.02f); o[y][x] = fmaxf(o[y][x] * (1 - k * (e < 0 ? 0.85f : 0)), v * k); }
      flash = p > 0.45f && p < 0.7f; break; }
    case RINNE_SHARINGAN:                                                // Mugen Tsukuyomi: semua terbalik mengikuti cahaya bulan
      EACH { float a = x - 15.5f, b = y - 3.5f, d = sqrtf(a * a + b * b), w = 0.5f + 0.5f * sinf(d * 0.55f - q * 4.5f); w = smooth(0.35f, 0.65f, w) * k; o[y][x] = o[y][x] * (1 - w) + (0.85f - o[y][x] * 0.85f) * w; }
      break;
    case SASUKE_RINNEGAN: {                                              // Amenotejikara: potongan ruang bertukar tempat
      static int cut[4], jump[4]; timer -= dt; if (timer < 0) { timer = fr(0.08f, 0.3f); for (int i = 0; i < 4; i++) cut[i] = rnd32() % H, jump[i] = rnd32() % 3 ? 0 : (int)fr(-17, 17); }
      Img a; memcpy(a, o, sizeof a); EACH { int m = jump[y / 2]; o[y][x] = a[m ? (y + cut[y / 2]) % H : y][(x + m + W) % W]; } flash = jump[0] != 0; break; }
    case SAGE:                                                           // Energi alam terkumpul ke mata
      fade(fx, dt, 0.2f);
      for (int i = 0; i < 18; i++) { float a = 15.5f - px[i], b = 3.5f - py[i], d = sqrtf(a * a + b * b) + 0.1f, v = 9 + 25 / (d + 1); px[i] += (a / d + b / d * 0.9f) * v * dt; py[i] += (b / d * 0.5f - a / d * 0.35f) * v * dt; dot(fx, px[i], py[i], 0.5f);
        if (d < 2) { float g = fr(0, 6.28f); px[i] = 15.5f + 18 * cosf(g); py[i] = 3.5f + 6 * sinf(g); } }
      EACH o[y][x] = fmaxf(o[y][x] * (1 - 0.72f * k), fx[y][x] * k); break;
    case KURAMA_SAGE: {                                                  // Rasengan membesar lalu meledak jadi Rasenshuriken
      float R = 1 + 3.2f * smooth(0, 1.3f, q), star = smooth(1.3f, 1.9f, q) * 15;
      EACH { float a = x - 15.5f, b = y - 3.5f, d = sqrtf(a * a + b * b), g = atan2f(b, a), v = smooth(R + 0.6f, R - 0.4f, d) * (0.3f + 0.7f * powf(0.5f + 0.5f * sinf(g * 2 + d * 1.5f - q * 17), 2)) + expf(-d * d * 0.5f);
        float arm = turn(g - q * 9 + d * 0.06f, 4); if (d > R * 0.8f && d < R + star) v = fmaxf(v, smooth(1.3f, 0.2f, fabsf(arm) * d * 0.45f) * (1 - d / (R + star + 1))* 1.5f);
        o[y][x] = o[y][x] * (1 - 0.85f * k) + clamp01(v) * k; } break; }
    case BYAKUGAN:                                                       // Hakke 64: totokan makin lama makin cepat
      fade(fx, dt, 0.13f); timer -= dt;
      if (timer < 0) { timer = 0.34f * expf(-q * 0.85f); int a = 1 + rnd32() % 30, b = 1 + rnd32() % 6; fx[b][a] = 1; for (int i = -1; i <= 1; i += 2) fx[b][a + i] = fx[b + i][a] = 0.7f; flash = 0.6f; }
      EACH o[y][x] = fmaxf(o[y][x] * (1 - 0.6f * k), fx[y][x] * k); break;
    case TENSEIGAN:                                                      // Bola-bola kebenaran mengorbit
      fade(fx, dt, 0.13f);
      for (int i = 0; i < 7; i++) for (int n = 0; n < 3; n++) { float g = (q - dt * n / 3) * 3.4f + i * 0.8976f, z = sinf(g), X = 15.5f + 14.3f * cosf(g), Y = 3.5f + 2.9f * z; dot(fx, X, Y, 0.3f + 0.22f * z); if (z > 0) dot(fx, X + 0.9f, Y, 0.25f), dot(fx, X, Y - 0.9f, 0.25f); }
      EACH o[y][x] = o[y][x] * (1 - 0.55f * k) * (1 - 0.5f * fx[y][x]) + fx[y][x] * k; break;
    case SHUKAKU:                                                        // Pasir menyapu layar
      EACH { float line = 8 - 10 * smooth(0, 1.5f, q) + 9 * smooth(1.9f, 3, q) + 2.2f * noise(x * 0.2f, t * 1.5f, 4), v = 0.25f + 0.6f * powf(noise(x * 0.9f - t * 9, y * 1.1f, t * 2), 1.5f); if (y > line) o[y][x] = o[y][x] * (1 - k * 0.85f) + v * k; else if (hash3(x, y, (int)(t * 14)) > 0.95f) o[y][x] = fmaxf(o[y][x], 0.5f * k); }
      break;
  }
  return flash;
}

// Lengan Danzo: empat Sharingan terbuka satu-satu, melirik sendiri-sendiri, lalu padam satu per satu
static void danzo(Img o, float t) {
  Motif motif(TOMOE, 3);
  EACH { int i = x / 8; float sum = 0, gate = smooth(0.4f + i * 0.7f, 0.8f + i * 0.7f, t) * (1 - smooth(9 + (3 - i) * 1.1f, 9.25f + (3 - i) * 1.1f, t));
    float blink = fmodf(t + i * 1.37f, 3.1f) < 0.16f && t < 8 ? 0.1f : 1, g = 1.2f * t * (i % 2 ? -1 : 1) + 16 * smooth(5.5f, 7.5f, t), c = cosf(g), s = sinf(g);
    float look = 0;
    for (int n = 0; n < 9; n++) { float X = (x & 7) - 3.5f + (n % 3 - 1) / 3.0f, Y = y - 3.5f + (n / 3 - 1) / 3.0f; if (fabsf(Y) > 4.6f * gate * blink * (1 - X * X / 17)) continue; X -= look;
      X /= 3.75f; Y /= 3.75f; sum += motif.at(X * c + Y * s, Y * c - X * s, t); }
    o[y][x] = sum / 9; }
}

typedef float (*Scene)(Img, float, float);
static const Scene SCENES[] = {uzumaki, konoha, akatsuki, runner, tails, bijuudama, shuriken, chibaku};
static const uint8_t ORDER[] = {UZUMAKI, KONOHA, RUNNER, TOMOE, SHURIKEN, KAKASHI, AKATSUKI, ITACHI, SHISUI, SASUKE, DANZO, MADARA, ETERNAL, BYAKUGAN, TAILS, KURAMA, BIJUUDAMA,
                                SAGE, KURAMA_SAGE, RINNEGAN, CHIBAKU, SASUKE_RINNEGAN, TENSEIGAN, SHUKAKU, RINNE_SHARINGAN, PARADE};
static_assert(sizeof ORDER == KINDS, "ada adegan yang tertinggal");

static void naruto(Img o, float clock, float dt, bool start) {
  static int at; static float t, rot;
  if (!tex[0]) bake();
  if (start) at = 0, t = 0, rot = 0;
  int kind = ORDER[at];
  t += dt;
  float late = kind == TOMOE ? 6 : 0, T = kind >= UZUMAKI ? 12 : 15 + late;   // Sharingan dapat waktu lebih untuk 1, 2, 3 tomoe
  if (t > T) { at = (at + 1) % KINDS; kind = ORDER[at]; t = 0; rot = 0; late = kind == TOMOE ? 6 : 0; T = kind >= UZUMAKI ? 12 : 15 + late; }
  kindNow = kind;
  if (kind >= UZUMAKI) {
    float hit = clamp01(SCENES[kind - UZUMAKI](o, t, dt)), env = smooth(0, 0.3f, t) * (1 - smooth(T - 0.4f, T - 0.05f, t)), sum = 0;
    EACH { o[y][x] = clamp01(o[y][x]) * env; sum += o[y][x]; }
    for (int i = 0; i < 3; i++) lamp[i] = fmaxf(hit, clamp01(sum / 110) * (0.55f + 0.45f * sinf(t * 5 - i * 2.1f)));   // LED berkejaran, serempak waktu ledakan
    return;
  }
  if (kind == DANZO) { danzo(o, t); lamp[0] = lamp[1] = 0; lamp[2] = 0.15f + 0.85f * bump(5.5f, 7.7f, t); return; }
  // Semua mata bergantian, makin lama makin cepat, ditutup kilat
  int shown = kind; bool parade = kind == PARADE;
  if (parade) { float n = t < 12 ? 0.9f * t + 0.16f * t * t : 34 + (t - 12) * 7; shown = (int)n % DANZO; }
  float l = parade ? -50 : t - late;                                     // waktu relatif sesudah fase tomoe
  bool still = shown == SAGE || shown == KURAMA || shown == KURAMA_SAGE || shown == BYAKUGAN || shown == SHUKAKU || shown == RINNEGAN;
  int n = parade || t > 7.3f ? 3 : t < 4 ? 1 : 2;
  // Tiap mata masuk dengan gaya sendiri: 0 melebar dari tengah, 1 menggelinding, 2 berderet seperti gear, 3 mundur dari jarak dekat
  int intro = parade || kind == TOMOE || kind == BYAKUGAN ? 0 : kind % 4; float cutAt = intro == 1 || intro == 2 ? 4.9f : -9;
  bool early = t < cutAt;
  float fast = bump(2.6f, 4.6f, l) + (late > 0 ? bump(3.3f, 4.7f, t) + bump(6.6f, 8, t) : 0) + bump(6.4f, 8.4f, l) * 0.7f + (intro == 0 ? 1 - smooth(0, 1.6f, t) : 0);
  bool spin = !still || (early && intro == 2);
  if (spin) rot += dt * (0.6f + 11 * fast + (parade ? 1 + t * 0.35f : 0));
  float shut = (t - cutAt) / 0.22f, grow = smooth(0, 0.8f, t) * (1 - smooth(T - 0.5f, T - 0.05f, t)) * (1 - expf(-shut * shut));
  if (grow < 0.02f) grow = 0.02f;
  float near = parade ? 0 : intro == 3 ? 1 - smooth(1.2f, 3.2f, t) : 0; near = fmaxf(near, smooth(8.5f, 9.4f, l) * (1 - smooth(13, 14, l)));
  if (kind == BYAKUGAN) near = 0;
  float Rx = 15.6f - 6 * near, Ry = 4.05f + 5.55f * near;                // satu motif penuh layar <-> close-up bulat
  if (kind == BYAKUGAN) Rx = 4.05f + 2 * bump(5, 8.5f, t);
  float camX = 0, camY = 1.9f * near * sinf(t * 1.1f), c = cosf(rot), s = sinf(rot);
  if (still) { float w = 0.12f * sinf(t * 1.3f) * near; c = cosf(w); s = sinf(w); }
  float k = bump(9.7f, 12.9f, l), q = l - 9.7f, kamui = shown == KAKASHI && !parade ? smooth(9.7f, 12, l) * (1 - smooth(12.3f, 13, l)) : 0;
  float veins = kind == BYAKUGAN ? smooth(1.2f, 3.5f, t) * (0.72f + 0.28f * sinf(t * 6)) : 0;
  float roll = (t < 2.45f ? t / 2.45f : 2 - t / 2.45f) * 62 - 15, wc[3], ws[3]; for (int w = 0; w < 3; w++) wc[w] = cosf((roll - w * 11) / 3.95f), ws[w] = sinf((roll - w * 11) / 3.95f);
  float dim = fminf(1, grow * 1.5f);
  Motif motif(shown, n); float ix = 1 / (Rx * grow), iy = 1 / (Ry * grow), ig = 1 / (3.95f * grow);
  // tiga roda lewat ke kanan, lalu balik ke kiri
  EACH {
    static const float SUB[] = {-0.3333f, 0, 0.3333f};
    float sum = 0;
    for (int m = 0; m < 9; m++) {
      float X = x - 15.5f + SUB[m % 3], Y = y - 3.5f + SUB[m / 3], u, v;
      if (early) {
        float cs = c, sn = s;
        if (intro == 2) { int cell = (int)floorf((X + 16) / 8); u = X + 16 - cell * 8 - 4; v = Y; if (cell & 1) sn = -sn; }
        else { int w = (int)floorf((roll - (X + 15.5f)) / 11 + 0.5f); if (w < 0 || w > 2) continue; u = X + 15.5f - roll + w * 11; v = Y; cs = wc[w]; sn = ws[w]; }
        u *= ig; v *= ig;
        if (u * u + v * v <= 1) sum += motif.at(u * cs + v * sn, v * cs - u * sn, t);
        continue;
      }
      if (kamui > 0) {                                                   // Kamui: ruang terpuntir lalu tersedot
        float r = sqrtf(X * X + Y * Y), g = kamui * 7 * expf(-r * 0.09f), w = 1 + 2.2f * kamui * kamui, h = X;
        X = (X * cosf(g) - Y * sinf(g)) * w; Y = (h * sinf(g) + Y * cosf(g)) * w;
      }
      u = (X + camX) * ix; v = (Y + camY) * iy; float r = u * u + v * v;
      if (r > 1 && veins > 0) { float d = sqrtf(X * X + Y * Y), w = fabsf(noise(X * 0.36f + 40, Y * 0.62f, 3 + floorf(t * 0.5f) * 0.2f) - 0.5f); if (w < 0.085f) sum += veins * smooth(1, 0, (d - smooth(1.2f, 3.5f, t) * 20) / 3) * 0.85f; }
      else sum += motif.at(u * c + v * s, v * c - u * s, t) * dim;
    }
    sum /= 9; o[y][x] = 0.35f * sum + 0.65f * 0.95f * smooth(0.12f, 0.86f, sum);   // pertegas, supaya polanya kebaca di 8 titik
  }
  float flash = parade ? 0 : jutsu(kind, o, t, q, k, dt);
  if (parade) { float w = smooth(13.2f, 14.3f, t) * (1 - smooth(14.5f, 15, t)); EACH { float d = fabsf(x - 15.5f) / 16 + fabsf(y - 3.5f) / 12; o[y][x] += (1 - o[y][x]) * clamp01(w * 2.2f - d); } flash = w; }
  int main = shown == BYAKUGAN || shown == TENSEIGAN ? 0 : shown == SAGE || shown == SHUKAKU || shown == KURAMA_SAGE ? 1 : 2;
  float beat = grow * clamp01(0.25f + 0.15f * sinf(t * 2.5f) + 0.6f * fminf(1, fast + flash) + 0.3f * k);
  bool all = shown == RINNEGAN || shown == RINNE_SHARINGAN || (parade && flash > 0.3f);
  for (int i = 0; i < 3; i++) lamp[i] = i == main || all || (shown == KURAMA_SAGE && i == 2) ? beat : 0;
}

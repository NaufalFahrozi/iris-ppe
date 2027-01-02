// Hitung art di laptop, tanpa board. Tiap baris: nomor adegan, lalu 256 angka terang 0-9. 12,5 gambar per detik.
//   preview naruto | preview abstract
#include <cstdio>
#include <cstring>
#include "../src/eyes.h"

static void print(int scene, Img o) {
  printf("%d ", scene);
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) putchar('0' + (int)(clamp01(o[y][x]) * 9 + 0.5f));
  puts("");
}

int main(int argc, char** argv) {
  static Img o;
  const float dt = 0.04f;
  if (argc > 1 && !strcmp(argv[1], "abstract")) {
    for (int s = 0; s < ART_COUNT; s++)
      for (int f = 0; f < 200; f++) { ARTS[s](o, f * dt, dt, f == 0); if (f % 2 == 0) print(s, o); }
    return 0;
  }
  for (int f = 0, seen = 0, last = -1;; f++) {
    naruto(o, f * dt, dt, f == 0);
    if (kindNow != last) { last = kindNow; if (++seen > KINDS) return 0; }
    if (f % 2 == 0) print(kindNow, o);
  }
}

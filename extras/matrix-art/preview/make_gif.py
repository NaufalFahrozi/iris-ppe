"""Ubah keluaran preview jadi GIF. Pakai: preview naruto | python make_gif.py naruto.gif"""
import sys

from PIL import Image, ImageDraw

P = 7  # piksel per titik LED
PALETTE = [(38 + 217 * v // 9, 24 + 50 * v * v // 81, 24 + 20 * v * v // 81) for v in range(10)] + [(16, 16, 16)]


def draw(dots: str) -> Image.Image:
    image = Image.new("P", (32 * P + 4, 8 * P + 4), 10)
    image.putpalette([c for rgb in PALETTE for c in rgb])
    pen = ImageDraw.Draw(image)
    for i, v in enumerate(dots):
        x, y = 3 + i % 32 * P, 3 + i // 32 * P
        pen.ellipse((x, y, x + P - 3, y + P - 3), fill=int(v))
    return image


frames = [draw(line.split()[1]) for line in sys.stdin]
frames[0].save(sys.argv[1], save_all=True, append_images=frames[1:], duration=80, loop=0)
print(f"{sys.argv[1]}: {len(frames)} gambar")

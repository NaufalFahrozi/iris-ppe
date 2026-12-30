"""Still-life pieces for the README: reactions to try, the board with measured numbers, and the name plates of each folder."""
from hero import stripes
from kit import BOARD, BOARD_2, GREEN, INK, INK_2, INK_3, LED_BED, QUIET, RED, WHITE, YELLOW, Drawing, logo, worker

WORD_S = .8  # MATRIX_WORD_MS


def reaction(name, title, people, words, lamp, is_open=False, blink=False, dark=False, night=False, tall=False):
    """What the gate answers. Loops the display only, so it is right at any moment you open it."""
    seconds = WORD_S * max(len(words), 2)
    W, H = (680, 400) if tall else (1280, 330)
    c = Drawing(W, H, title, f"Layar menulis {', '.join(words)}. Palang {'naik' if is_open else 'tetap turun'}.", seconds)
    stripes(c)
    wall, ground = ("#0a1317", "#050a0d") if dark and night else ("#182d37", INK) if dark or night else (BOARD, BOARD_2)
    c.defs.append(f'<clipPath id="b"><rect width="{W}" height="{H}" rx="18"/></clipPath>')
    c.add(f'<g clip-path="url(#b)"><rect width="{W}" height="{H}" fill="{wall}"/><rect y="{H - 44}" width="{W}" height="44" fill="{ground}"/>')
    left = (140 if tall else 236) - (len(people) - 1) * (66 if tall else 74)
    for i, person in enumerate(people):
        c.add(f'<g transform="translate({left + i * (132 if tall else 148)} {H - 26}) scale(.86)"{" opacity=\'.32\'" if dark else ""}>{worker(**person)}</g>')
    # The barrier stands behind the display, so an open arm never hides the word.
    vx, vy = (640, 296) if tall else (1206, 236)
    arm = 330 if tall else 226
    turn = f' transform="rotate({88 if tall else 84} {vx} {vy})"' if is_open else ""
    c.add(f'<g opacity="{.45 if dark else 1}"><rect x="{vx - 14}" y="{vy}" width="28" height="{H - 24 - vy}" fill="#0c1a20"/>'
          f'<g{turn}><g transform="translate({vx - arm} {vy - 17})"><rect width="{arm + 30}" height="34" rx="5" fill="url(#belang)"/></g></g>'
          f'<circle cx="{vx}" cy="{vy}" r="21" fill="{INK}"/><circle cx="{vx}" cy="{vy}" r="8" fill="{YELLOW}"/></g>')
    pitch, mx, my = (9.5, 276, 54) if tall else (15, 468, 78)
    ledge = 18 if tall else 30
    c.add(f'<rect x="{mx - ledge}" y="{my - ledge}" width="{32 * pitch + 2 * ledge:g}" height="{8 * pitch + 2 * ledge:g}" rx="14" fill="{"#0c1a20" if dark or night else INK}"/>', c.bed(mx, my, pitch, pad=12))
    for i, word in enumerate(words):
        cls = c.windows([(i * WORD_S, (i + 1) * WORD_S)], .02) if len(words) > 1 else ""
        c.add(c.led(word, mx, my, pitch, cls=cls).replace("<path", f'<path opacity="{int(i == len(words) - 1)}"', 1))
    for i, color in enumerate((GREEN, YELLOW, RED)):
        cx, cy = (382 + i * 46, 182) if tall else (1008, my + 14 + i * 46)
        on = lamp == color
        cls = f' class="{c.windows([(k * .8, k * .8 + .4) for k in range(round(seconds / .8))], .02)}"' if on and blink else ""
        c.add(f'<circle cx="{cx}" cy="{cy}" r="19" fill="{"#0c1a20" if dark or night else INK}"/><circle{cls} cx="{cx}" cy="{cy}" r="{14 if on else 12}" fill="{color}" opacity="{1 if on else .25}"/>')
    c.add("</g>")
    c.save(f"antre-{name}{'-tall' if tall else ''}{'-dark' if night else '-light'}")


def board(tall=False):
    """A site safety board with slot-in number plates. Every figure is sourced under the picture in README.md."""
    rows = [("Peringkat Stage 2", "skor rata-rata 91; sekarang di tahap akhir", "2", "dari 88"),
            ("Skenario uji rakitan yang lulus penuh", "4 lainnya lulus sebagian, tidak ada yang gagal", "7", "dari 11"),
            ("Laptop sampai ESP32 bereaksi", "median, bolak-balik lewat broker publik", "0,42", "detik"),
            ("Mengenali orang, kepala, helm, rompi", "mAP50 di gambar yang belum pernah dilihat", "0,846", "dari 1"),
            ("Kecepatan saat semuanya menyala", "kamera, classifier, rekam layar, dashboard", "21", "FPS"),
            ("Menilai APD-nya dipakai", "F1 classifier; aturan manual 0,82", "0,79", "dari 1"),
            ("Firmware Stage 4 di alat asli", "baru lulus di simulasi", "BELUM", "diuji")]
    top, step = (120, 170) if tall else (128, 88)
    width, height = 640 if tall else 1280, top + step * len(rows) + 22
    c = Drawing(width, height, "Papan angka IRIS", "; ".join(f"{a}: {n} {u} ({b})" for a, b, n, u in rows))
    c.add(f'<rect width="{width}" height="{height}" rx="20" fill="#0f5c3b"/><rect x="12" y="12" width="{width - 24}" height="{height - 24}" rx="12" fill="none" stroke="{WHITE}" stroke-width="3"/>',
          logo(48, 42, 50, WHITE), c.text(width - 48, 78, "Tiap angka ada sumbernya", 26, 600, WHITE, "end"))
    for i, (label, detail, number, unit) in enumerate(rows):
        y = top + i * step
        below = 78 if tall else 0  # phones: the number first, its meaning under it
        c.add(f'<path d="M36 {y}H{width - 36}" stroke="{WHITE}" stroke-opacity=".35" stroke-width="2"/>',
              c.text(48, y + 40 + below, label, 27 if tall else 30, 600, WHITE), c.text(48, y + 69 + below, detail, 21 if tall else 22, 450, "#bfe0cf"))
        waiting = number == "BELUM"
        cells = list(number)
        widths = [20 if ch == "," else 48 for ch in cells]
        x = 48 if tall else 1096 - sum(widths) - 5 * (len(cells) - 1)
        for ch, w in zip(cells, widths):
            if ch != ",":
                c.add(f'<rect x="{x}" y="{y + 13}" width="{w}" height="62" rx="5" fill="{YELLOW if waiting else WHITE}"/>')
            c.add(c.text(x + w / 2, y + 60, ch, 44, 700, WHITE if ch == "," else INK, "middle"))
            x += w + 5
        c.add(c.text(x + 11, y + 53, unit, 25, 550, WHITE))
    c.save("papan-angka-tall" if tall else "papan-angka")


PLATES = [("firmware", "Firmware ESP32", "Yang memutuskan palang naik atau tidak", "MASUK"),
          ("vision", "Vision", "Kamera, YOLO26m, dan classifier di laptop", "HELM"),
          ("dashboard", "Dashboard", "Layar untuk petugas dan rekap K3", "AMAN"),
          ("broker", "Broker lokal", "Supaya gerbang tetap jalan tanpa internet", "tunggu"),
          ("training", "Training", "Dataset, YOLO26m, dan classifier", "ROMPI"),
          ("hardware", "Rakitan Stage 3", "Tes komponen dan data uji zona", "SIAP"),
          ("docs", "Dokumen", "Rancangan, hasil uji, dan panduan", "LAMPU")]


def plate(name, title, subtitle, word):
    c = Drawing(1280, 190, f"IRIS: {title}", subtitle)
    stripes(c)
    c.defs.append('<clipPath id="b"><rect width="1280" height="190" rx="18"/></clipPath>')
    c.add(f'<g clip-path="url(#b)"><rect width="1280" height="190" fill="{BOARD}"/><g transform="translate(0 166)"><rect width="1280" height="24" fill="url(#belang)"/></g></g>',
          logo(48, 46, 74, INK), c.text(240, 84, title, 48, 650, INK, extra=' letter-spacing="-.6"'), c.text(240, 122, subtitle, 25, 500, "#1d3f4c"))
    c.add(f'<rect x="902" y="28" width="338" height="112" rx="12" fill="{INK}"/>', c.bed(927, 44, 9, pad=9), c.led(word, 927, 44, 9))
    c.save(f"plat-{name}")


if __name__ == "__main__":
    full, bare = dict(), dict(helmet_on=False, vest=False)
    scenes = [("ditenteng", "Helm cuma ditenteng", [dict(helmet_on=False, carried=True)], ["PAKAI", "HELM"], RED, {}),
              ("dipegang", "Rompi cuma dipegang", [dict(vest=False, held=True)], ["PAKAI", "ROMPI"], RED, {}),
              ("lengkap", "Helm dan rompi dipakai", [full], ["MASUK"], GREEN, dict(is_open=True)),
              ("berdua", "Berdua, yang satu tanpa APD", [full, bare], ["PAKAI", "HELM", "ROMPI"], RED, {}),
              ("gelap", "Lampunya mati", [full], ["LAMPU"], None, dict(dark=True)),
              ("laptop-mati", "Laptopnya mati", [full], ["TUTUP"], YELLOW, dict(blink=True))]
    for *scene, options in scenes:
        for night in (False, True):
            for tall in (False, True):
                reaction(*scene, **options, night=night, tall=tall)
    board()
    board(tall=True)
    for row in PLATES:
        plate(*row)

"""The README hero: the gate at work. Words, lamps and timing follow the firmware (display.cpp, actuators.cpp, config.h).

In dark mode the story starts in the dark: IRIS holds the gate and the display says LAMPU until the light is on.
"""
import math

from kit import (BOARD, BOARD_2, GREEN, INK, INK_2, INK_3, MIST, ORANGE, QUIET, RED, WHITE, YELLOW, Drawing, helmet, logo)

WIDE = dict(w=1280, h=600, floor=520, person=(690, 1.2), kiosk=(936, 78), pivot=(878, 474), logo=(72, 76, 92),
            title=(72, 238, 47), lines=["Helm dan rompi", "dicek kamera.", "Lengkap, palang naik."], arm=930, lamp=0)
TALL = dict(w=720, h=940, floor=850, person=(186, 1.2), kiosk=(376, 400), pivot=(338, 804), logo=(44, 48, 92),
            title=(44, 214, 54), lines=["Helm dan rompi", "dicek kamera.", "Lengkap, palang naik."], arm=372, lamp=408)  # the lamp hangs from the box, below the title


def stripes(c, name="belang"):
    c.defs.append(f'<pattern id="{name}" width="96" height="36" patternUnits="userSpaceOnUse">'
                  f'<rect width="96" height="36" fill="{WHITE}"/><path d="M0 36L24 0H72L48 36Z" fill="#c8281e"/></pattern>')


def scene(layout, theme):
    night = theme == "dark"
    late = 2.7 if night else 0.0  # the dark-mode prologue
    T = 14.6 + late
    c = Drawing(layout["w"], layout["h"], "IRIS: gerbang yang memeriksa helm dan rompi",
                "Ilustrasi bergerak. Seorang pekerja datang sambil menenteng helm, LED matrix menulis PAKAI lalu HELM dan palang tetap turun. "
                "Setelah helmnya dipakai, layar menulis MASUK dan palang naik."
                + (" Di tema gelap, layar lebih dulu menulis LAMPU sampai lampunya menyala." if night else ""), T)
    W, H, floor = layout["w"], layout["h"], layout["floor"]
    at = lambda t: t + late
    arrive, judged, refused, puts_on, worn, granted, leaves, gone = map(at, (1.3, 1.5, 2.5, 5.7, 7.1, 8.1, 9.3, 11.2))
    closes = gone + 1.0

    wall, ground, ink, quiet = ((INK_2, INK, WHITE, "#c3d6dd") if night else (BOARD, BOARD_2, INK, "#1d3f4c"))
    stripes(c)
    c.defs.append(f'<clipPath id="bingkai"><rect width="{W}" height="{H}" rx="22"/></clipPath>')
    c.add(f'<g clip-path="url(#bingkai)"><rect width="{W}" height="{H}" fill="{wall}"/><rect y="{floor - 26}" width="{W}" height="{H - floor + 26}" fill="{ground}"/>')

    px, scale = layout["person"]
    dawn = 1.8  # the light comes on
    lit = c.windows([(dawn, T - .7)], .06) if night else ""
    if night:  # flood light over the waiting line
        ty0 = layout["lamp"]
        if ty0:
            c.add(f'<rect x="{px}" y="{ty0 + 4}" width="{layout["kiosk"][0] - px}" height="9" fill="{INK_3}"/>')
        c.add(f'<g class="{lit}"><path d="M{px - 46} {ty0 + 20}H{px + 46}L{px + 210} {floor + 10}H{px - 210}Z" fill="#3f6b7a"/>'
              f'<ellipse cx="{px}" cy="{floor + 8}" rx="212" ry="26" fill="#5f8d9c"/></g>'
              f'<path d="M{px - 58} {ty0}h116l-14 24h-88z" fill="{INK_3}"/><rect class="{lit}" x="{px - 42}" y="{ty0 + 20}" width="84" height="8" rx="4" fill="#fff3b0"/>')
    c.add(f'<rect x="{px - 118}" y="{floor + 12}" width="236" height="13" fill="{YELLOW}"/>')

    # ------------------------------------------------ the worker
    walk = [(0, "transform:translate(0,-46px) scale(.8);opacity:0"), (at(.05), "transform:translate(0,-46px) scale(.8);opacity:0"),
            (at(.35), "transform:translate(0,-36px) scale(.84);opacity:1"), (arrive, "transform:translate(0,0) scale(1);opacity:1"),
            (leaves, "transform:translate(0,0) scale(1);opacity:1"), (gone - .25, "transform:translate(0,150px) scale(1.5);opacity:1"),
            (gone, "transform:translate(0,190px) scale(1.6);opacity:0"), (T, "transform:translate(0,190px) scale(1.6);opacity:0")]
    step, t = [(0, "transform:translateY(0)")], at(.05)
    for begin, end in ((at(.05), arrive), (leaves, gone)):
        step.append((begin, "transform:translateY(0)"))
        k, t = 0, begin + .16
        while t < end - .1:
            step.append((t, f"transform:translateY({-7 if k % 2 == 0 else 0}px)"))
            t, k = t + .16, k + 1
        step.append((end, "transform:translateY(0)"))
    step.append((T, "transform:translateY(0)"))
    up = puts_on + .8
    ease = lambda f: f * f * (3 - 2 * f)
    N = 10

    def swing(sign, begin):  # arm turns around the shoulder; both hands end on the helmet
        keys = [(0, "transform:rotate(0)")]
        keys += [(begin + (up - begin) * i / N, f"transform:rotate({-sign * 180 * ease(i / N):.1f}deg)") for i in range(N + 1)]
        keys += [(worn - .3, f"transform:rotate({-sign * 180}deg)"), (worn + .2, "transform:rotate(0)"), (T, "transform:rotate(0)")]
        return c.animate(keys, "linear", f"{50 * sign}px -196px")

    held = [(0, "transform:translate(72px,-82px)")]
    for i in range(N + 1):  # the helmet follows the right hand, then settles on the head
        f = ease(i / N)
        angle = math.radians(180 * f)
        hx, hy = 13 * math.cos(angle) + 98 * math.sin(angle), 98 * math.cos(angle) - 13 * math.sin(angle)
        g = max(0, 2 * f - 1)
        held.append((puts_on + (up - puts_on) * i / N, f"transform:translate({50 + hx + 9 - g * (hx + 59):.1f}px,{-196 + hy + 16 - 14 * f:.1f}px)"))
    held += [(worn - .55, "transform:translate(0,-292px)"), (worn - .3, "transform:translate(0,-252px)"), (T, "transform:translate(0,-252px)")]
    hat = c.animate(held)
    skin, shirt, trousers = "#a8714b", "#e8eef0", "#2b4a63"
    arm = lambda s: (f'<g class="{swing(s, puts_on if s > 0 else puts_on + .3)}"><path d="M{50 * s}-196L{62 * s}-112" stroke="{shirt}" stroke-width="25" stroke-linecap="round"/>'
                     f'<circle cx="{63 * s}" cy="-98" r="12.5" fill="{skin}"/></g>')
    body = (f'<path d="M-24-128V-10M24-128V-10" stroke="{trousers}" stroke-width="38"/>'
            f'<path d="M-46 0c0-14 8-20 22-20h20V0zM46 0c0-14-8-20-22-20H4V0z" fill="#0c1a20"/>'
            f'<path d="M-52-190c0-14 10-22 24-22h56c14 0 24 8 24 22v78h-104z" fill="{shirt}"/>'
            f'<rect x="-13" y="-226" width="26" height="24" rx="8" fill="{skin}"/><circle cx="0" cy="-246" r="29" fill="{skin}"/><path d="M-29-250a29 29 0 0 1 58 0c-10-10-48-10-58 0z" fill="#2a1c16"/>'
            f'<path d="M-52-190c0-14 10-22 24-22h10L-6-168V-108h-46zM52-190c0-14-10-22-24-22H18L6-168V-108h46z" fill="{ORANGE}"/>'
            f'<path d="M-52-158h44M8-158h44M-52-130h46M6-130h46" stroke="#fff3b0" stroke-width="9"/>')
    figure = (f'<g transform="translate({px} {floor + 6}) scale({scale})"><g class="{c.animate(walk, "ease-in-out", "0 0")}"><g class="{c.animate(step)}">'
              f'{body}<g transform="translate(72 -82)" class="{hat}">{helmet(0, 0)}</g>{arm(1)}{arm(-1)}</g></g></g>')
    c.add(figure)

    # ------------------------------------------------ what the camera sees
    top, bottom, half = floor + 6 - 312 * scale, floor + 10, 104
    corner = 30
    frame = "".join(f"M{px + sx * half} {y + sy * corner}V{y}H{px + sx * (half - corner)}" for sx in (-1, 1) for y, sy in ((top, 1), (bottom, -1)))

    def seen(spans, color, label, label_color, base):
        width = 24 + len(label) * 11.4
        return (f'<g class="{c.windows(spans)}" opacity="{base}"><path d="{frame}" stroke="{color}" stroke-width="5" fill="none"/>'
                f'<rect x="{px - half - 2.5:g}" y="{top - 40:g}" width="{width:g}" height="34" fill="{color}"/>'
                + c.text(px - half + 10, top - 16, label, 20, 650, label_color) + "</g>")

    c.add(seen([(judged, refused)], WHITE, "Dinilai", INK, 0), seen([(refused, worn)], RED, "Tanpa helm", WHITE, 1),
          seen([(worn, granted)], WHITE, "Dinilai", INK, 0), seen([(granted, leaves)], GREEN, "Lengkap", WHITE, 0))

    # ------------------------------------------------ the box: camera, 32x8 display, three lamps
    kx, ky = layout["kiosk"]
    pitch = 8
    c.add(f'<rect x="{kx + 134}" y="{ky + 300}" width="34" height="{floor - ky - 300}" fill="#0c1a20"/><rect x="{kx + 84}" y="{floor - 8}" width="134" height="16" rx="4" fill="#0c1a20"/>',
          f'<rect x="{kx}" y="{ky}" width="302" height="322" rx="16" fill="{"#dfe8eb" if night else WHITE}"/><rect x="{kx + 11}" y="{ky + 11}" width="280" height="222" rx="9" fill="{INK}"/>')
    c.add(logo(kx + 24, ky + 26, 22, WHITE))
    c.add(f'<circle cx="{kx + 151}" cy="{ky + 52}" r="29" fill="#0b1418" stroke="{INK_3}" stroke-width="3"/><circle cx="{kx + 151}" cy="{ky + 52}" r="16" fill="#1f4a63"/><circle cx="{kx + 145}" cy="{ky + 46}" r="5" fill="#bfe0ee"/>')
    mx, my = kx + 23, ky + 104
    c.add(c.bed(mx, my, pitch, pad=8))
    turns = {"PAKAI": [], "HELM": []}
    t, k = refused, 0
    while t < worn - .05:
        turns["HELM" if k % 2 else "PAKAI"].append((t, min(worn, t + .8)))
        t, k = t + .8, k + 1
    words = {"SIAP": [(at(0) if night else 0, judged), (closes, T)], "tunggu": [(judged, refused), (worn, granted)], "MASUK": [(granted, closes)], **turns}
    if night:
        words["LAMPU"] = [(0, dawn + .3), (T - .5, T)]
        words["SIAP"] = [(dawn + .3, judged), (closes, T - .5)]
        c.words |= set("LAMPU")
    for word, spans in words.items():
        c.add(c.led(word, mx, my, pitch, cls=c.windows(spans, .03)).replace("<path", f'<path opacity="{int(word == "HELM")}"', 1))
    lamp_y = ky + 204
    for i, (color, spans) in enumerate(((GREEN, [(granted, closes)]), (YELLOW, []), (RED, [(refused, worn)]))):
        cx = kx + 111 + i * 40
        c.add(f'<circle cx="{cx}" cy="{lamp_y}" r="11" fill="{color}" opacity=".22"/>')
        if spans:
            c.add(f'<circle class="{c.windows(spans)}" opacity="{int(color == RED)}" cx="{cx}" cy="{lamp_y}" r="12" fill="{color}"/>')
    # mandatory signs, drawn after ISO 7010 M014 and M015
    for sx, kind in ((kx + 104, "helmet"), (kx + 198, "vest")):
        cy = ky + 277
        c.add(f'<circle cx="{sx}" cy="{cy}" r="31" fill="#0b5fa5"/>')
        if kind == "helmet":
            c.add(f'<path d="M{sx - 17} {cy + 1}c0-14 7-21 17-21s17 7 17 21z" fill="#fff"/><rect x="{sx - 21}" y="{cy}" width="42" height="5" rx="2.5" fill="#fff"/><path d="M{sx - 12} {cy + 8}h24c0 9-5 14-12 14s-12-5-12-14z" fill="#fff"/>')
        else:
            c.add(f'<path d="M{sx - 17} {cy - 12}l9-6 8 13 8-13 9 6v31h-34z" fill="#fff"/><path d="M{sx - 17} {cy + 5}h34M{sx - 17} {cy + 12}h34" stroke="#0b5fa5" stroke-width="3"/>')

    # ------------------------------------------------ the barrier, in front of everything
    vx, vy = layout["pivot"]
    lift = c.animate([(0, "transform:rotate(0)"), (granted, "transform:rotate(0)"), (granted + .7, "transform:rotate(86deg)"), (closes, "transform:rotate(86deg)"),
                      (closes + .7, "transform:rotate(0)"), (T, "transform:rotate(0)")], "cubic-bezier(.4,0,.3,1)", f"{vx}px {vy}px")
    c.add(f'<rect x="{vx - 17}" y="{vy - 8}" width="34" height="{floor - vy + 8}" fill="#0c1a20"/>'
          f'<g class="{lift}"><g transform="translate({vx - layout["arm"]} {vy - 18})"><rect width="{layout["arm"] + 40}" height="36" rx="5" fill="url(#belang)"/></g></g>'
          f'<circle cx="{vx}" cy="{vy}" r="24" fill="{INK}"/><circle cx="{vx}" cy="{vy}" r="9" fill="{YELLOW}"/>')
    if night:  # everything but the display and the title goes dark
        c.add(f'<rect class="{c.windows([(0, dawn), (T - .7, T)], .06)}" opacity="0" width="{W}" height="{H}" fill="#070d10" fill-opacity=".72"/>')
        c.add(c.bed(mx, my, pitch, pad=8).replace("<rect", f'<g class="{c.windows([(0, dawn), (T - .7, T)], .06)}" opacity="0"><rect', 1)
              + c.led("LAMPU", mx, my, pitch, cls=c.windows([(0, dawn + .3), (T - .5, T)], .03)) + "</g>")
    # ------------------------------------------------ words on the left
    lx, ly, lh = layout["logo"]
    tx, ty, size = layout["title"]
    c.add(logo(lx, ly, lh, ink))
    for i, line in enumerate(layout["lines"]):
        c.add(c.text(tx, ty + i * size * 1.14, line, size, 650, ink, extra=' letter-spacing="-.8"'))
    c.add(c.text(tx, ty + 3 * size * 1.14 - 8, "IRIS, Tim Montblanc, Universitas Mulawarman", 21, 550, quiet))
    c.add("</g>")
    return c


if __name__ == "__main__":
    for theme in ("light", "dark"):
        scene(WIDE, theme).save(f"hero-{theme}")
        scene(TALL, theme).save(f"hero-tall-{theme}")

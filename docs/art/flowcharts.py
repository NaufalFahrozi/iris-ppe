"""Animated flowcharts for the README. The rules are the ones in firmware/src/state_machine.cpp and vision/.

The plain versions for printing are docs/assets/flowchart/*.png; both must tell the same story.
"""
from kit import BOARD, BOARD_2, GREEN, INK, INK_2, INK_3, MIST, QUIET, RED, WHITE, YELLOW, Drawing, worker

STEP, HOLD, GAP = .42, 2.6, .35  # seconds per arrow, result on screen, pause between stories


THEMES = {
    "dark": dict(page=INK, fill=INK_2, line=INK_3, ask=BOARD, text=MIST, quiet=QUIET, label=YELLOW, bar=BOARD, bar_text="#1d3f4c", lane="#182d37", tint="#4a3f16", tint_text="#ffe9a8"),
    "light": dict(page="#eaf1f3", fill=WHITE, line="#8fa8b2", ask=BOARD_2, text=INK, quiet="#4d616b", label="#7a5a00", bar=BOARD, bar_text="#1d3f4c", lane="#dde8ec", tint="#fdeeb5", tint_text=INK),
}


class Flow(Drawing):
    def __init__(self, theme, width, height, title, description, stories):
        self.stories, self.c, self.theme = stories, THEMES[theme], theme
        self.starts, t = [], 0.0
        for story in stories:
            self.starts.append(t)
            t += STEP * len(story["route"]) * .5 + HOLD + GAP
        super().__init__(width, height, title, description, t)
        self.add(f'<rect width="{width}" height="{height}" rx="22" fill="{self.c["page"]}"/>')
        self.under, self.over = [], []

    # when is a part of the chart lit?
    def spans(self, name):
        name, _, outcome = name.partition(":")  # "bus:warn" = the way home, only in stories that end in "warn"
        spans = []
        for i, story in enumerate(self.stories):
            if name in story["route"] and (not outcome or outcome in story["route"]):
                at = self.starts[i] + .3 + story["route"].index(name) * STEP * .5
                spans.append((at, self.end(i)))
        return spans

    def end(self, i):
        return (self.starts[i + 1] if i + 1 < len(self.starts) else self.seconds) - GAP * .6

    def edge(self, name, *points, label="", at=None, anchor="start", dash=False):
        d = "M" + "L".join(f"{x:g} {y:g}" for x, y in points)
        (x1, y1), (x2, y2) = points[-2:]
        ux, uy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        tip = f"M{x2:g} {y2:g}L{x2 - 13 * ux - 7 * uy:g} {y2 - 13 * uy - 7 * ux:g}L{x2 - 13 * ux + 7 * uy:g} {y2 - 13 * uy + 7 * ux:g}Z"
        style = ' stroke-dasharray="7 7"' if dash else ""
        self.under.append(f'<path d="{d}" stroke="{self.c["line"]}" stroke-width="3" fill="none" stroke-linejoin="round"{style}/><path d="{tip}" fill="{self.c["line"]}"/>')
        if label:
            self.under.append(self.text(*at, label, 21, 600, self.c["quiet"], anchor))
        spans = self.spans(name)
        if not spans:
            return
        keys = [(0, "stroke-dashoffset:1;opacity:0")]
        for a, b in spans:
            keys += [(a - .01, "stroke-dashoffset:1;opacity:0"), (a, "stroke-dashoffset:1;opacity:1"),
                     (a + STEP, "stroke-dashoffset:0;opacity:1"), (b, "stroke-dashoffset:0;opacity:1"), (b + .15, "stroke-dashoffset:0;opacity:0"),
                     (b + .16, "stroke-dashoffset:1;opacity:0")]
        keys.append((self.seconds, "stroke-dashoffset:1;opacity:0"))
        line = self.animate(keys)
        late = self.windows([(a + STEP * .9, b) for a, b in spans])
        run = f'<path class="{line}" opacity="0" pathLength="1" stroke-dasharray="1 1" d="{d}" stroke="{{}}" stroke-width="{{}}" fill="none" stroke-linejoin="round"/>'
        if dash:  # stays dashed while it is lit: the moving line only uncovers the dashes
            self.defs.append(f'<mask id="m-{name}" maskUnits="userSpaceOnUse" x="0" y="0" width="{self.w}" height="{self.h}">{run.format("#fff", 12)}</mask>')
            run = f'<g mask="url(#m-{name})"><path d="{d}" stroke="{YELLOW}" stroke-width="6" stroke-dasharray="7 7" fill="none" stroke-linejoin="round"/></g>'
        self.over.append(run.format(YELLOW, 6) +
                         f'<path class="{late}" opacity="0" d="{tip}" fill="{YELLOW}" stroke="{YELLOW}" stroke-width="5" stroke-linejoin="round"/>')
        if label:
            soon = self.windows(spans)
            self.over.append(f'<g class="{soon}" opacity="0">' + self.text(*at, label, 21, 700, self.c["label"], anchor) + "</g>")

    def node(self, name, kind, x, y, w, h, *lines, size=22):
        l, r, t, b = x - w / 2, x + w / 2, y - h / 2, y + h / 2
        shape = {"ask": f'<path d="M{l:g} {y:g}L{x:g} {t:g}L{r:g} {y:g}L{x:g} {b:g}Z" stroke-linejoin="round"',
                 "end": f'<rect x="{l:g}" y="{t:g}" width="{w:g}" height="{h:g}" rx="{h / 2:g}"',
                 "io": f'<path d="M{l + h * .35:g} {t:g}H{r:g}L{r - h * .35:g} {b:g}H{l:g}Z" stroke-linejoin="round"',
                 }.get(kind, f'<rect x="{l:g}" y="{t:g}" width="{w:g}" height="{h:g}" rx="6"')
        inner = f'<path d="M{l + 12:g} {t:g}v{h:g}M{r - 12:g} {t:g}v{h:g}"' if kind == "sub" else ""

        def draw(fill, stroke, color):
            out = f'{shape} fill="{fill}" stroke="{stroke}" stroke-width="3"/>'
            if inner:
                out += f'{inner} stroke="{stroke}" stroke-width="3"/>'
            gap = size * 1.24
            for i, line in enumerate(lines):
                weight, content = (650, line[1:]) if line.startswith("*") else (500, line)
                out += self.text(x, y + size * .35 + (i - (len(lines) - 1) / 2) * gap, content, size, weight, color, "middle")
            return out

        self.under.append(draw(self.c["fill"], self.c["ask"] if kind == "ask" else self.c["line"], self.c["text"]))
        spans = self.spans(name)
        if spans:
            self.over.append(f'<g class="{self.windows(spans)}" opacity="0">' + (draw(YELLOW, YELLOW, INK) if kind == "ask" else draw(self.c["tint"], YELLOW, self.c["tint_text"])) + "</g>")

    def screen(self, name, x, y, words, lamp, title, *caption, pitch=8.6):
        """An outcome: the worker display with the word the firmware really shows, and the lamp next to it."""
        w = 32 * pitch
        left, top = x - w / 2, y - 4 * pitch
        self.under.append(self.bed(left, top, pitch))
        color = {"red": RED, "yellow": YELLOW, "green": GREEN}.get(lamp)
        cy = top + 8 * pitch + 38
        if title:
            self.under.append(f'<circle cx="{left - 1:g}" cy="{cy - 7:g}" r="8" fill="{self.c["fill"]}" stroke="{self.c["line"]}" stroke-width="2"/>')
            self.under.append(self.text(left + 18, cy, title, 21, 650, self.c["text"]))
        for i, line in enumerate(caption):
            self.under.append(self.text(left - 9, cy + 26 + i * 24, line, 19, 450, self.c["quiet"]))
        spans = self.spans(name)
        lit = self.windows(spans) if spans else ""
        shown = {}  # word -> when it is on; words take turns every 0.8 s, like MATRIX_WORD_MS
        for story, start in zip(self.stories, self.starts):
            if name not in story["route"]:
                continue
            cycle = story.get("words", words)
            begin, end = next(s for s in spans if s[0] > start)
            if len(cycle) == 1:
                shown.setdefault(cycle[0], []).append((begin, end))
                continue
            t, k = begin, 0
            while t < end - .1:
                shown.setdefault(cycle[k % len(cycle)], []).append((t, min(end, t + .74)))
                t, k = t + .8, k + 1
        if title:  # a dim word while nobody is on this branch, so the chart can be read at any moment
            idle, last = [], 0.0
            for begin, end in spans:
                idle.append((last, begin))
                last = end
            idle.append((last, self.seconds))
            self.over.append(self.led(words[-1], left, top, pitch, cls=self.windows(idle, .03), color="#b04a40").replace("<path", '<path opacity="0"', 1))
        for word in dict.fromkeys([*words, *shown]):
            cls = self.windows(shown[word], .03) if word in shown else ""
            self.over.append(self.led(word, left, top, pitch, cls=cls).replace("<path", f'<path opacity="{int(word == words[-1])}"', 1))
        if spans:
            self.over.append(f'<g class="{lit}" opacity="0"><rect x="{left - 10:g}" y="{top - 10:g}" width="{w + 20:g}" height="{8 * pitch + 20:g}" rx="8" fill="none" stroke="{YELLOW}" stroke-width="5"/>'
                             + (f'<circle cx="{left - 1:g}" cy="{cy - 7:g}" r="10" fill="{color}"/>' if color else "") + "</g>")

    def header(self, title, x=36, y=30):
        """Who is standing in front of the camera, one story at a time."""
        self.under.append(f'<rect x="{x}" y="{y}" width="{self.w - 2 * x}" height="118" rx="12" fill="{self.c["bar"]}"/>')
        for i, story in enumerate(self.stories):
            cls = self.windows([(self.starts[i], self.end(i) + .1)])
            person = story.get("person")
            figure = f'<g transform="translate({x + 60} {y + 112}) scale(.355)">{worker(**person)}</g>' if person is not None else ""
            self.over.append(f'<g class="{cls}" opacity="{0 if i else 1}">{figure}'
                             + self.text(x + (116 if person else 28), y + 44, title, 20, 600, self.c["bar_text"])
                             + self.text(x + (116 if person else 28), y + 82, story["say"], 31, 650, INK) + "</g>")
        n = len(self.stories)
        dots = y + (59 if self.w > 900 else 36)
        for i in range(n):
            cx = self.w - x - 28 - (n - 1 - i) * 24
            self.under.append(f'<circle cx="{cx}" cy="{dots}" r="6" fill="{INK}" opacity=".28"/>')
            self.over.append(f'<circle class="{self.windows([(self.starts[i], self.end(i) + .1)])}" opacity="{0 if i else 1}" cx="{cx}" cy="{dots}" r="7" fill="{INK}"/>')

    def note(self, x, y, content, anchor="middle"):
        self.under.append(self.text(x, y, content, 19, 450, self.c["quiet"], anchor))

    def bus(self, outcomes, x, end_y, node_right):
        """Every outcome ends in the same place; only the way from the active one lights up."""
        for outcome, y in outcomes.items():
            self.edge(f"bus:{outcome}", (x - 24, y), (x, y), (x, end_y), (node_right, end_y))

    def finish(self, name):
        self.add(*self.under, *self.over)
        self.save(f"{name}{'' if self.w > 900 else '-tall'}-{self.theme}")


FULL, BARE = dict(helmet_on=True), dict(helmet_on=False, vest=False)
CARRY, NO_VEST = dict(helmet_on=False, carried=True), dict(helmet_on=True, vest=False)


def main_flow(theme, tall=False):
    """tall = for phones: the ESP32 lane (moved by ox, oy) goes under the laptop lane."""
    ox, oy = (-572, 1040) if tall else (0, 0)
    vision = ["shot", "l1", "yolo", "l2", "any"]
    seen = vision + ["l3", "features", "l4", "model", "l5", "worst", "l6", "send", "mqtt", "check", "e3", "fresh"]
    empty = vision + ["l7", "nobody", "l8", "send", "mqtt", "check", "e3", "fresh"]
    out = ["e7", "act", "e8", "report", "up", "board"]
    stories = [
        dict(say="Orang lengkap, di gerbang" if tall else "Orang lengkap, alat dipasang di gerbang", person=FULL, route=seen + ["e4", "role", "e5", "gate"] + out),
        dict(say="Area kosong, di zona" if tall else "Area kosong, alat dipasang di zona", person=None, words=["AMAN"], route=empty + ["e4", "role", "e6", "zone", "e7z", *out[1:]]),
        dict(say="Laptopnya mati", person=None, words=["TUTUP"], route=["dead", "check", "e3", "fresh", "e9", "offline", "e10", *out[1:]]),
    ]
    c = Flow(theme, 608 if tall else 1180, 2424 if tall else 1330, "Flowchart 1: alur utama IRIS", "Laptop mengambil gambar, mencari orang, helm, dan rompi, lalu mengirim kelas terberat lewat MQTT. "
             "ESP32 menjalankan aturan gerbang atau zona, menggerakkan palang, LED, buzzer, dan layar, lalu melapor ke dashboard. "
             "Kalau laptop diam lebih dari 8 detik, ESP32 mengunci gerbang sendiri.", stories)
    c.header("Contoh yang sedang jalan")
    for x, y, name in ((36, 172, "Laptop"), (608 + ox, 172 + oy, "ESP32")):
        c.under.append(f'<rect x="{x}" y="{y}" width="536" height="1010" rx="12" fill="{c.c["lane"]}"/>')
        c.under.append(c.text(x + 22, y + 34, name, 24, 650, c.c["text"]))
    x = 250
    c.node("on1", "end", x, 214, 130, 44, "*Mulai", size=20)
    c.node("shot", "io", x, 306, 320, 56, "Ambil gambar dari kamera", size=20)
    c.node("yolo", "do", x, 406, 320, 78, "*YOLO26m + ByteTrack", "cari orang, kepala, helm, rompi", size=20)
    c.node("any", "ask", x, 536, 300, 112, "Ada orang", "di area?")
    c.node("features", "do", x, 660, 320, 54, "Hitung 17 fitur tiap orang", size=20)
    c.node("model", "do", x, 784, 320, 108, "*Classifier scikit-learn", "patuh, tanpa helm,", "tanpa rompi, atau tanpa APD", size=20)
    c.node("worst", "do", x, 910, 320, 56, "Ambil yang paling parah", size=20)
    c.node("send", "io", x, 1046, 344, 112, "*Kirim lewat MQTT", "kelas, kondisi cahaya,", "orang yang belum dinilai", size=20)
    c.node("nobody", "do", 490, 660, 124, 72, "Kelas", "*KOSONG", size=20)
    for name, a, b in (("l0", 236, 278), ("l1", 334, 367), ("l2", 445, 480), ("l3", 592, 633), ("l4", 687, 730), ("l5", 838, 882), ("l6", 938, 990)):
        c.edge(name, (x, a), (x, b), label="Ya" if name == "l3" else "", at=(x + 14, 620))
    c.edge("l7", (400, 536), (490, 536), (490, 624), label="Tidak", at=(408, 524))
    c.edge("l8", (490, 696), (490, 1030), (408, 1030))
    c.edge("again1", (98, 1046), (58, 1046), (58, 306), (99, 306))
    x = 876 + ox
    c.node("on2", "end", x, 214 + oy, 130, 44, "*Mulai", size=20)
    c.node("lock", "do", x, 306 + oy, 330, 78, "Palang ditutup dulu,", "lalu sambung WiFi dan MQTT", size=20)
    c.node("check", "io", x, 414 + oy, 320, 56, "Cek pesan dari laptop", size=20)
    c.node("fresh", "ask", x, 536 + oy, 300, 112, "Ada pesan dalam", "8 detik terakhir?", size=21)
    c.node("role", "ask", x, 706 + oy, 316, 120, "Dipasang", "sebagai gerbang?", size=21)
    c.node("offline", "do", 1072 + ox, 624 + oy, 120, 50, "*OFFLINE", size=20)
    c.node("gate", "sub", 750 + ox, 842 + oy, 212, 72, "*Aturan gerbang", "Flowchart 2", size=20)
    c.node("zone", "sub", 984 + ox, 842 + oy, 212, 72, "*Aturan zona", "Flowchart 3", size=20)

    def edge(name, *points, at=None, **more):
        c.edge(name, *((px + ox, py + oy) for px, py in points), at=at and (at[0] + ox, at[1] + oy), **more)

    edge("e1", (876, 236), (876, 267))
    edge("e2", (876, 345), (876, 386))
    edge("e3", (876, 442), (876, 480))
    edge("e4", (876, 592), (876, 646), label="Ya", at=(890, 626))
    edge("e9", (1026, 536), (1072, 536), (1072, 599), label="Tidak", at=(1034, 524))
    edge("e5", (718, 706), (706, 706), (706, 806), label="Ya", at=(690, 694))
    edge("e6", (1034, 706), (1044, 706), (1044, 806), label="Tidak", at=(1038, 694))
    edge("e7", (770, 878), (770, 912))
    edge("e7z", (964, 878), (964, 912))
    edge("e10", (1118, 649), (1118, 956), (1018, 956))
    c.screen("act", x, 956 + oy, ["MASUK"], None, "", pitch=8)
    c.note(x, 1032 + oy, "atur palang, LED, buzzer, dan layar")
    c.node("report", "io", x, 1112 + oy, 330, 56, "Kirim status dan kejadian", size=20)
    edge("e8", (876, 1044), (876, 1084))
    edge("again2", (721, 1112), (632, 1112), (632, 426), (720, 426))
    if tall:
        c.edge("mqtt", (394, 1070), (590, 1070), (590, 414 + oy), (456, 414 + oy), dash=True)
        c.edge("up0", (250, 1102), (250, 1197), (18, 1197), (18, 2294), (69, 2294), dash=True)
        c.edge("up", (x, 1140 + oy), (x, 2252), dash=True)
        c.node("board", "io", x, 2294, 500, 84, "*Dashboard", "kelas, status alat, grafik, dan riwayat", size=22)
        c.note(x, 2370, "Garis putus-putus = pesan MQTT.")
        c.note(x, 2396, "Kedua program berulang terus sampai dimatikan.")
    else:
        c.edge("mqtt", (394, 1070), (590, 1070), (590, 402), (730, 402), dash=True)
        c.edge("up0", (250, 1102), (250, 1206), dash=True)
        c.edge("up", (x, 1140), (x, 1206), dash=True)
        c.node("board", "io", 590, 1236, 900, 60, "*Dashboard: kelas, status alat, grafik, dan riwayat", size=22)
        c.note(590, 1300, "Garis putus-putus = pesan MQTT. Kedua program berulang terus sampai dimatikan.")
    at = c.starts[2]
    c.over.append(f'<g class="{c.windows([(at + .1, c.end(2))])}" opacity="0"><rect x="36" y="172" width="536" height="1010" rx="12" fill="{INK}" opacity=".96"/>'
                  + c.text(304, 660, "Laptop mati", 40, 650, WHITE, "middle") + c.text(304, 702, "tidak ada pesan lagi", 22, 450, QUIET, "middle") + "</g>")
    c.finish("alur-utama")


def gate(theme, tall=False):
    top = ["start", "a", "short"]
    stories = [
        dict(say="Helm cuma ditenteng", person=CARRY, route=top + ["a-yes", "denied", "bus", "end"]),
        dict(say="Helm dan rompi lengkap", person=FULL,
             route=top + ["a-no", "open", "b-no", "sure", "c-yes", "who", "d-yes", "rest", "e-yes", "enter", "last", "end"]),
        dict(say="Lengkap, palang masih terbuka", person=FULL, route=top + ["a-no", "open", "b-yes", "still", "f-yes", "stay", "bus", "end"]),
        dict(say="Lengkap, tapi gambarnya gelap", person=FULL, route=top + ["a-no", "open", "b-no", "sure", "c-no", "wait", "bus", "end"]),
        dict(say="Tidak ada siapa-siapa", person=None, route=top + ["a-no", "open", "b-no", "sure", "c-yes", "who", "d-no", "ready", "bus", "end"]),
    ]
    c = Flow(theme, 760 if tall else 1180, 1626 if tall else 1370, "Flowchart 2: aturan gerbang", "ESP32 memutuskan palang dibuka, ditutup, atau ditahan. Lima keadaan bergantian menyala: "
             "helm ditenteng ditolak; helm dan rompi lengkap boleh masuk; palang tetap terbuka selama orangnya lengkap dan masih ada; gambar gelap ditahan; area kosong siap.", stories)
    c.header("Di depan gerbang")
    if tall:
        return gate_tall(c)
    x, m, r = 240, 634, 988
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 370, 116, "Ada yang", "kurang APD?")
    c.node("open", "ask", x, 500, 370, 116, "Palang sedang", "terbuka?")
    c.node("still", "ask", m, 500, 336, 160, "Orang hilang < 1 detik,", "dan kamera ragu", "< 3 detik?", size=20)
    c.node("shut", "do", m, 654, 250, 66, "Tutup palang,", "mulai jeda 2 detik", size=20)
    c.node("sure", "ask", x, 780, 416, 162, "Pesan masih baru,", "gambar terang, semua", "orang sudah dinilai?", size=21)
    c.node("who", "ask", x, 966, 370, 116, "Ada orang dan", "semuanya patuh?")
    c.node("rest", "ask", x, 1128, 370, 116, "Jeda 2 detik", "sudah lewat?")
    c.edge("a", (x, 230), (x, 268))
    c.edge("a-yes", (425, 326), (838, 326), label="Ya", at=(438, 314))
    c.edge("a-no", (x, 384), (x, 442), label="Tidak", at=(x + 14, 420))
    c.edge("b-yes", (425, 500), (466, 500), label="Ya", at=(432, 484))
    c.edge("b-no", (x, 558), (x, 699), label="Tidak", at=(x + 14, 592))
    c.edge("f-yes", (802, 500), (838, 500), label="Ya", at=(806, 484))
    c.edge("f-no", (m, 580), (m, 621), label="Tidak", at=(m + 14, 608))
    c.edge("g", (509, 654), (x, 654))
    c.edge("c-no", (448, 780), (838, 780), label="Tidak", at=(461, 768))
    c.edge("c-yes", (x, 861), (x, 908), label="Ya", at=(x + 14, 892))
    c.edge("d-no", (425, 966), (838, 966), label="Tidak", at=(438, 954))
    c.edge("d-yes", (x, 1024), (x, 1070), label="Ya", at=(x + 14, 1054))
    c.edge("e-no", (425, 1128), (634, 1128), (634, 992), (838, 992), label="Tidak", at=(438, 1116))
    c.edge("e-yes", (x, 1186), (x, 1232), label="Ya", at=(x + 14, 1216))
    c.screen("denied", r, 326, ["PAKAI", "HELM"], "red", "DITOLAK", "palang tutup, buzzer bunyi")
    c.screen("stay", r, 500, ["MASUK"], "green", "MASUK", "palang tetap terbuka")
    c.screen("wait", r, 780, ["LAMPU"], None, "TUNGGU", "layar menyebut alasannya")
    c.screen("ready", r, 966, ["SIAP"], None, "SIAP", "palang tutup")
    c.screen("enter", x, 1278, ["MASUK"], "green", "MASUK: palang naik, satu bip")
    c.node("end", "end", r, 1278, 300, 52, "*Kembali ke Flowchart 1", size=21)
    c.edge("last", (390, 1278), (838, 1278))
    c.bus(dict(denied=326, stay=500, wait=780, ready=966), 1160, 1278, 1138)
    c.finish("aturan-gerbang")


def zone(theme, tall=False):
    top = ["start", "a", "short"]
    stories = [
        dict(say="Semua lengkap", person=FULL, route=top + ["a-no", "gone", "b-no", "safe", "bus", "end"]),
        dict(say="Helm dilepas 1 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-no", "some", "e-no", "brief", "last", "end"]),
        dict(say="Helm dilepas 3 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-no", "some", "e-yes", "warn", "bus", "end"]),
        dict(say="Helm dilepas 8 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-yes", "alarm", "bus", "end"]),
        dict(say="Tanpa helm dan rompi, 1 detik", person=BARE, words=["PAKAI", "HELM", "ROMPI"], route=top + ["a-yes", "bare", "c-yes", "alarm", "bus", "end"]),
    ]
    c = Flow(theme, 760 if tall else 1180, 1346 if tall else 1190, "Flowchart 3: aturan zona", "ESP32 menentukan aman, peringatan, atau alarm dari lamanya pelanggaran: di bawah 3 detik diabaikan, "
             "3 detik peringatan, 8 detik alarm, dan tanpa helm sekaligus rompi langsung alarm setelah 1 detik.", stories)
    c.header("Di zona kerja")
    if tall:
        return zone_tall(c)
    x, m, r = 238, 620, 988
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 330, 116, "Ada yang", "kurang APD?")
    c.node("gone", "ask", m, 326, 332, 160, "Sedang peringatan", "atau alarm, pelanggar", "hilang < 2 detik?", size=20)
    c.node("keep", "do", m, 476, 250, 56, "Pertahankan statusnya", size=20)
    c.node("bare", "ask", x, 560, 400, 132, "Tanpa helm dan rompi", "selama 1 detik?", size=21)
    c.node("long", "ask", x, 738, 420, 140, "Sedang alarm, atau", "kurang APD 8 detik?")
    c.node("some", "ask", x, 920, 420, 140, "Sedang peringatan, atau", "kurang APD 3 detik?")
    c.edge("a", (x, 230), (x, 268))
    c.edge("a-no", (403, 326), (454, 326), label="Tidak", at=(430, 300), anchor="middle")
    c.edge("a-yes", (x, 384), (x, 494), label="Ya", at=(x + 14, 420))
    c.edge("b-no", (786, 326), (838, 326), label="Tidak", at=(808, 300), anchor="middle")
    c.edge("b-yes", (m, 406), (m, 448), label="Ya", at=(m + 14, 434))
    c.edge("c-yes", (438, 560), (r, 560), (r, 606), label="Ya", at=(451, 548))
    c.edge("c-no", (x, 626), (x, 668), label="Tidak", at=(x + 14, 654))
    c.edge("d-yes", (448, 738), (620, 738), (620, 652), (838, 652), label="Ya", at=(461, 726))
    c.edge("d-no", (x, 808), (x, 850), label="Tidak", at=(x + 14, 836))
    c.edge("e-yes", (448, 920), (838, 920), label="Ya", at=(461, 908))
    c.edge("e-no", (x, 990), (x, 1038), label="Tidak", at=(x + 14, 1022))
    c.screen("safe", r, 326, ["AMAN"], "green", "AMAN", "kalau gelap: layar menulis LAMPU")
    c.screen("alarm", r, 652, ["PAKAI", "HELM"], "red", "ALARM", "buzzer bunyi, kejadian dicatat")
    c.screen("warn", r, 920, ["PAKAI", "HELM"], "yellow", "PERINGATAN", "kejadian dicatat")
    c.screen("brief", x, 1084, ["AMAN"], "green", "AMAN: belum 3 detik")
    c.node("end", "end", r, 1084, 300, 52, "*Kembali ke Flowchart 1", size=21)
    c.edge("last", (388, 1084), (838, 1084))
    c.under.append(f'<path d="M745 476H1160" stroke="{c.c["line"]}" stroke-width="3" fill="none"/>')
    c.bus(dict(safe=326, alarm=652, warn=920), 1160, 1084, 1138)
    c.finish("aturan-zona")


def gate_tall(c):
    """The same rules as gate(), drawn 760 wide so the letters stay readable on a phone."""
    x, r, left = 220, 590, 469
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 340, 116, "Ada yang", "kurang APD?")
    c.node("open", "ask", x, 540, 340, 116, "Palang sedang", "terbuka?")
    c.node("still", "ask", r, 540, 250, 214, "Orang hilang", "< 1 detik, dan", "kamera ragu", "< 3 detik?", size=18)
    c.node("shut", "do", r, 862, 218, 66, "Tutup palang,", "mulai jeda 2 detik", size=20)
    c.node("sure", "ask", x, 1000, 356, 170, "Pesan masih baru,", "gambar terang, semua", "orang sudah dinilai?", size=19)
    c.node("who", "ask", x, 1186, 340, 116, "Ada orang dan", "semuanya patuh?", size=21)
    c.node("rest", "ask", x, 1348, 340, 116, "Jeda 2 detik", "sudah lewat?")
    c.edge("a", (x, 230), (x, 268))
    c.edge("a-yes", (390, 326), (left, 326), label="Ya", at=(402, 314))
    c.edge("a-no", (x, 384), (x, 482), label="Tidak", at=(x + 14, 424))
    c.edge("b-yes", (390, 540), (465, 540), label="Ya", at=(402, 528))
    c.edge("b-no", (x, 598), (x, 915), label="Tidak", at=(x + 14, 634))
    c.edge("f-yes", (r, 647), (r, 682), label="Ya", at=(r + 14, 670))
    c.edge("f-no", (715, 540), (738, 540), (738, 862), (699, 862), label="Tidak", at=(746, 512), anchor="end")
    c.edge("g", (481, 862), (x, 862))
    c.edge("c-no", (398, 1000), (left, 1000), label="Tidak", at=(400, 980))
    c.edge("c-yes", (x, 1085), (x, 1128), label="Ya", at=(x + 14, 1114))
    c.edge("d-no", (390, 1186), (left, 1186), label="Tidak", at=(400, 1174))
    c.edge("d-yes", (x, 1244), (x, 1290), label="Ya", at=(x + 14, 1274))
    c.edge("e-no", (390, 1348), (452, 1348), (452, 1210), (left, 1210), label="Tidak", at=(394, 1374))
    c.edge("e-yes", (x, 1406), (x, 1459), label="Ya", at=(x + 14, 1440))
    c.screen("denied", r, 326, ["PAKAI", "HELM"], "red", "DITOLAK", "tutup, buzzer bunyi", pitch=6.8)
    c.screen("stay", r, 721, ["MASUK"], "green", "MASUK", "palang tetap terbuka", pitch=6.8)
    c.screen("wait", r, 1000, ["LAMPU"], None, "TUNGGU", "layar menyebut alasannya", pitch=6.8)
    c.screen("ready", r, 1186, ["SIAP"], None, "SIAP", "palang tutup", pitch=6.8)
    c.screen("enter", x, 1498, ["MASUK"], "green", "MASUK: palang naik, satu bip", pitch=6.8)
    c.note(380, 1602, "Setelah tiap hasil, kembali ke Flowchart 1.")
    c.finish("aturan-gerbang")


def zone_tall(c):
    """The same rules as zone(), 760 wide."""
    x, r, left = 215, 590, 469
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 330, 116, "Ada yang", "kurang APD?")
    c.node("gone", "ask", r, 326, 280, 204, "Sedang alarm", "atau peringatan,", "pelanggar hilang", "< 2 detik?", size=19)
    c.node("keep", "do", r, 690, 236, 56, "Pertahankan statusnya", size=20)
    c.node("bare", "ask", x, 640, 370, 140, "Tanpa helm dan rompi", "selama 1 detik?", size=19)
    c.node("long", "ask", x, 848, 370, 150, "Sedang alarm, atau", "kurang APD 8 detik?", size=19)
    c.node("some", "ask", x, 1036, 370, 150, "Sedang peringatan, atau", "kurang APD 3 detik?", size=19)
    c.edge("a", (x, 230), (x, 268))
    c.edge("a-no", (380, 326), (450, 326), label="Tidak", at=(384, 312))
    c.edge("a-yes", (x, 384), (x, 570), label="Ya", at=(x + 14, 424))
    c.edge("b-no", (r, 428), (r, 472), label="Tidak", at=(r + 14, 458))
    c.edge("b-yes", (730, 326), (742, 326), (742, 690), (710, 690), label="Ya", at=(746, 300), anchor="end")
    c.edge("c-yes", (400, 640), (438, 640), (438, 822), (left, 822), label="Ya", at=(406, 628))
    c.edge("c-no", (x, 710), (x, 773), label="Tidak", at=(x + 14, 748))
    c.edge("d-yes", (400, 848), (left, 848), label="Ya", at=(408, 874))
    c.edge("d-no", (x, 923), (x, 961), label="Tidak", at=(x + 14, 948))
    c.edge("e-yes", (400, 1036), (left, 1036), label="Ya", at=(408, 1024))
    c.edge("e-no", (x, 1111), (x, 1163), label="Tidak", at=(x + 14, 1144))
    c.screen("safe", r, 511, ["AMAN"], "green", "AMAN", "kalau gelap, layar", "menulis LAMPU", pitch=6.8)
    c.screen("alarm", r, 836, ["PAKAI", "HELM"], "red", "ALARM", "buzzer bunyi,", "kejadian dicatat", pitch=6.8)
    c.screen("warn", r, 1036, ["PAKAI", "HELM"], "yellow", "PERINGATAN", "kejadian dicatat", pitch=6.8)
    c.screen("brief", x, 1202, ["AMAN"], "green", "AMAN: belum 3 detik", pitch=6.8)
    c.note(380, 1318, "Setelah tiap hasil, kembali ke Flowchart 1.")
    c.finish("aturan-zona")


if __name__ == "__main__":
    for theme in THEMES:
        for tall in (False, True):
            main_flow(theme, tall)
            gate(theme, tall)
            zone(theme, tall)

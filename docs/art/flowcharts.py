"""Animated flowcharts for the README. The rules are the ones in firmware/src/state_machine.cpp and vision/.

The plain versions for printing are docs/assets/flowchart/*.png; both must tell the same story.
"""
from kit import BOARD, BOARD_2, GREEN, INK, INK_2, INK_3, MIST, QUIET, RED, WHITE, YELLOW, Drawing, worker

STEP, HOLD, GAP = .42, 2.6, .35  # seconds per arrow, result on screen, pause between stories


THEMES = {
    "dark": dict(page=INK, fill=INK_2, line=INK_3, ask=BOARD, text=MIST, quiet=QUIET, label=YELLOW, bar=BOARD, bar_text="#27505f", lane="#182d37", tint="#4a3f16", tint_text="#ffe9a8"),
    "light": dict(page="#eaf1f3", fill=WHITE, line="#8fa8b2", ask=BOARD_2, text=INK, quiet="#4d616b", label="#7a5a00", bar=BOARD, bar_text="#27505f", lane="#dde8ec", tint="#fdeeb5", tint_text=INK),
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
        spans = []
        for i, story in enumerate(self.stories):
            if name in story["route"]:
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
        self.over.append(f'<path class="{line}" opacity="0" pathLength="1" stroke-dasharray="1 1" d="{d}" stroke="{YELLOW}" stroke-width="6" fill="none" stroke-linejoin="round"/>'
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
        for word in dict.fromkeys([*words, *shown]):
            cls = self.windows(shown[word], .03) if word in shown else ""
            self.over.append(self.led(word, left, top, pitch, cls=cls).replace("<path", f'<path opacity="{int(word == words[-1])}"', 1))
        if spans:
            self.over.append(f'<g class="{lit}" opacity="0"><rect x="{left - 10:g}" y="{top - 10:g}" width="{w + 20:g}" height="{8 * pitch + 20:g}" rx="8" fill="none" stroke="{YELLOW}" stroke-width="5"/>'
                             + (f'<circle cx="{left - 1:g}" cy="{cy - 7:g}" r="10" fill="{color}"/>' if color else "") + "</g>")

    def header(self, title, x=36, y=30):
        """Who is standing in front of the camera, one story at a time."""
        self.under.append(f'<rect x="{x}" y="{y}" width="{self.w - 2 * x}" height="118" rx="12" fill="{self.c["bar"]}"/>')
        self.under.append(self.text(x + 116, y + 44, title, 20, 600, self.c["bar_text"]))
        for i, story in enumerate(self.stories):
            cls = self.windows([(self.starts[i], self.end(i) + .1)])
            person = story.get("person")
            figure = f'<g transform="translate({x + 60} {y + 112}) scale(.355)">{worker(**person)}</g>' if person is not None else ""
            self.over.append(f'<g class="{cls}" opacity="{0 if i else 1}">{figure}' + self.text(x + 116, y + 82, story["say"], 31, 650, INK) + "</g>")
        n = len(self.stories)
        for i in range(n):
            cx = self.w - x - 28 - (n - 1 - i) * 24
            self.under.append(f'<circle cx="{cx}" cy="{y + 59}" r="6" fill="{INK}" opacity=".28"/>')
            self.over.append(f'<circle class="{self.windows([(self.starts[i], self.end(i) + .1)])}" opacity="{0 if i else 1}" cx="{cx}" cy="{y + 59}" r="7" fill="{INK}"/>')

    def note(self, x, y, content, anchor="middle"):
        self.under.append(self.text(x, y, content, 19, 450, self.c["quiet"], anchor))

    def bus(self, ys, x, end_y, node_right):
        """Every outcome ends in the same place."""
        for y in ys:
            self.under.append(f'<path d="M{x - 24:g} {y:g}H{x:g}" stroke="{self.c["line"]}" stroke-width="3"/>')
        self.edge("bus", (x, ys[0]), (x, end_y), (node_right, end_y))

    def finish(self, name):
        self.add(*self.under, *self.over)
        self.save(f"{name}-{self.theme}")


FULL, BARE = dict(helmet_on=True), dict(helmet_on=False, vest=False)
CARRY, NO_VEST = dict(helmet_on=False, carried=True), dict(helmet_on=True, vest=False)


def main_flow(theme):
    vision = ["shot", "l1", "yolo", "l2", "any"]
    seen = vision + ["l3", "features", "l4", "model", "l5", "worst", "l6", "send", "mqtt", "check", "e3", "fresh"]
    empty = vision + ["l7", "nobody", "l8", "send", "mqtt", "check", "e3", "fresh"]
    out = ["e7", "act", "e8", "report", "up", "board"]
    stories = [
        dict(say="Orang lengkap, alat dipasang di gerbang", person=FULL, route=seen + ["e4", "role", "e5", "gate"] + out),
        dict(say="Area kosong, alat dipasang di zona", person=None, words=["AMAN"], route=empty + ["e4", "role", "e6", "zone", "e7z", *out[1:]]),
        dict(say="Laptopnya mati", person=None, words=["TUTUP"], route=["dead", "check", "e3", "fresh", "e9", "offline", "e10", *out[1:]]),
    ]
    c = Flow(theme, 1180, 1330, "Flowchart 1: alur utama IRIS", "Laptop mengambil gambar, mencari orang, helm, dan rompi, lalu mengirim kelas terberat lewat MQTT. "
             "ESP32 menjalankan aturan gerbang atau zona, menggerakkan palang, lampu, buzzer, dan layar, lalu melapor ke dashboard. "
             "Kalau laptop diam lebih dari 8 detik, ESP32 mengunci gerbang sendiri.", stories)
    c.header("Contoh yang sedang jalan")
    for x, w, name in ((36, 536, "Laptop"), (608, 536, "ESP32")):
        c.under.append(f'<rect x="{x}" y="172" width="{w}" height="1010" rx="12" fill="{c.c["lane"]}"/>')
        c.under.append(c.text(x + 22, 206, name, 24, 650, c.c["text"]))
    x = 250
    c.node("on1", "end", x, 214, 130, 44, "*Mulai", size=20)
    c.node("shot", "io", x, 306, 320, 56, "Ambil gambar dari kamera", size=20)
    c.node("yolo", "do", x, 406, 320, 78, "*YOLO26m + ByteTrack", "cari orang, kepala, helm, rompi", size=20)
    c.node("any", "ask", x, 536, 300, 112, "Ada orang", "di area?")
    c.node("features", "do", x, 660, 320, 54, "Hitung 17 angka tiap orang", size=20)
    c.node("model", "do", x, 784, 320, 108, "*Classifier scikit-learn", "patuh, tanpa helm,", "tanpa rompi, atau tanpa APD", size=20)
    c.node("worst", "do", x, 910, 320, 56, "Ambil yang paling parah", size=20)
    c.node("send", "io", x, 1046, 344, 112, "*Kirim lewat MQTT", "kelas, kondisi cahaya,", "orang yang belum dinilai", size=20)
    c.node("nobody", "do", 490, 660, 124, 72, "Kelas", "*KOSONG", size=20)
    for name, a, b in (("l0", 236, 278), ("l1", 334, 367), ("l2", 445, 480), ("l3", 592, 633), ("l4", 687, 730), ("l5", 838, 882), ("l6", 938, 990)):
        c.edge(name, (x, a), (x, b), label="Ya" if name == "l3" else "", at=(x + 14, 620))
    c.edge("l7", (400, 536), (490, 536), (490, 624), label="Tidak", at=(408, 524))
    c.edge("l8", (490, 696), (490, 1030), (416, 1030))
    c.edge("again1", (84, 1046), (58, 1046), (58, 306), (88, 306))
    x = 876
    c.node("on2", "end", x, 214, 130, 44, "*Mulai", size=20)
    c.node("lock", "do", x, 306, 330, 78, "Palang ditutup dulu,", "lalu sambung WiFi dan MQTT", size=20)
    c.node("check", "io", x, 414, 320, 56, "Cek pesan dari laptop", size=20)
    c.node("fresh", "ask", x, 536, 300, 112, "Ada pesan dalam", "8 detik terakhir?", size=21)
    c.node("role", "ask", x, 706, 300, 112, "Dipasang", "sebagai gerbang?")
    c.node("offline", "do", 1072, 624, 120, 50, "*OFFLINE", size=20)
    c.node("gate", "sub", 750, 842, 212, 72, "*Aturan gerbang", "Flowchart 2", size=20)
    c.node("zone", "sub", 984, 842, 212, 72, "*Aturan zona", "Flowchart 3", size=20)
    c.edge("e1", (x, 236), (x, 267)); c.edge("e2", (x, 345), (x, 386)); c.edge("e3", (x, 442), (x, 480))
    c.edge("e4", (x, 592), (x, 650), label="Ya", at=(x + 14, 628))
    c.edge("e9", (1026, 536), (1072, 536), (1072, 599), label="Tidak", at=(1034, 524))
    c.edge("e5", (726, 706), (706, 706), (706, 806), label="Ya", at=(690, 694))
    c.edge("e6", (1026, 706), (1044, 706), (1044, 806), label="Tidak", at=(1034, 694))
    c.edge("e7", (770, 878), (770, 912)); c.edge("e7z", (964, 878), (964, 912))
    c.edge("e10", (1118, 649), (1118, 956), (1018, 956))
    c.screen("act", x, 956, ["MASUK"], None, "", pitch=8)
    c.note(x, 1032, "atur palang, lampu, buzzer, dan layar")
    c.node("report", "io", x, 1112, 330, 56, "Kirim status dan kejadian", size=20)
    c.edge("e8", (x, 1044), (x, 1084))
    c.edge("again2", (721, 1112), (632, 1112), (632, 426), (720, 426))
    c.edge("mqtt", (414, 1070), (590, 1070), (590, 402), (728, 402), dash=True)
    c.edge("up0", (250, 1102), (250, 1206), dash=True)
    c.edge("up", (x, 1140), (x, 1206), dash=True)
    c.node("board", "io", 590, 1236, 900, 60, "*Dashboard: kelas, status alat, grafik, dan riwayat", size=22)
    c.note(590, 1300, "Garis putus-putus = pesan MQTT. Kedua program berulang terus sampai dimatikan.")
    at = c.starts[2]
    c.over.append(f'<g class="{c.windows([(at + .1, c.end(2))])}" opacity="0"><rect x="36" y="172" width="536" height="1010" rx="12" fill="{INK}" opacity=".96"/>'
                  + c.text(304, 660, "Laptop mati", 40, 650, WHITE, "middle") + c.text(304, 702, "tidak ada pesan lagi", 22, 450, QUIET, "middle") + "</g>")
    c.finish("alur-utama")


def gate(theme):
    top = ["start", "a", "short"]
    stories = [
        dict(say="Helm cuma ditenteng", person=CARRY, route=top + ["a-yes", "denied", "bus", "end"]),
        dict(say="Helm dan rompi lengkap", person=FULL,
             route=top + ["a-no", "open", "b-no", "sure", "c-yes", "who", "d-yes", "rest", "e-yes", "enter", "last", "end"]),
        dict(say="Lengkap, dan palangnya masih terbuka", person=FULL, route=top + ["a-no", "open", "b-yes", "still", "f-yes", "stay", "bus", "end"]),
        dict(say="Lengkap, tapi gambarnya gelap", person=FULL, route=top + ["a-no", "open", "b-no", "sure", "c-no", "wait", "bus", "end"]),
        dict(say="Tidak ada siapa-siapa", person=None, route=top + ["a-no", "open", "b-no", "sure", "c-yes", "who", "d-no", "ready", "bus", "end"]),
    ]
    c = Flow(theme, 1180, 1370, "Flowchart 2: aturan gerbang", "ESP32 memutuskan palang dibuka, ditutup, atau ditahan. Lima keadaan bergantian menyala: "
             "helm ditenteng ditolak; helm dan rompi lengkap boleh masuk; palang tetap terbuka paling lama 5 detik; gambar gelap ditahan; area kosong siap.", stories)
    c.header("Di depan gerbang")
    x, m, r = 240, 634, 988
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 370, 116, "Ada yang", "kurang APD?")
    c.node("open", "ask", x, 500, 370, 116, "Palang sedang", "terbuka?")
    c.node("still", "ask", m, 500, 336, 160, "Belum 5 detik,", "orangnya tidak hilang", "lebih dari 1 detik?", size=20)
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
    c.bus((326, 500, 780, 966), 1160, 1278, 1138)
    c.finish("aturan-gerbang")


def zone(theme):
    top = ["start", "a", "short"]
    stories = [
        dict(say="Semua lengkap", person=FULL, route=top + ["a-no", "gone", "b-no", "safe", "bus", "end"]),
        dict(say="Helm dilepas 1 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-no", "some", "e-no", "brief", "last", "end"]),
        dict(say="Helm dilepas 3 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-no", "some", "e-yes", "warn", "bus", "end"]),
        dict(say="Helm dilepas 8 detik", person=CARRY, route=top + ["a-yes", "bare", "c-no", "long", "d-yes", "alarm", "bus", "end"]),
        dict(say="Tanpa helm dan rompi, 1 detik", person=BARE, words=["PAKAI", "HELM", "ROMPI"], route=top + ["a-yes", "bare", "c-yes", "alarm", "bus", "end"]),
    ]
    c = Flow(theme, 1180, 1190, "Flowchart 3: aturan zona", "ESP32 menentukan aman, peringatan, atau alarm dari lamanya pelanggaran: di bawah 3 detik diabaikan, "
             "3 detik peringatan, 8 detik alarm, dan tanpa helm sekaligus rompi langsung alarm setelah 1 detik.", stories)
    c.header("Di zona kerja")
    x, m, r = 238, 620, 988
    c.node("start", "end", x, 204, 330, 52, "*Pesan terbaru dari laptop", size=21)
    c.node("short", "ask", x, 326, 330, 116, "Ada yang", "kurang APD?")
    c.node("gone", "ask", m, 326, 332, 160, "Sedang peringatan", "atau alarm, orangnya", "hilang < 2 detik?", size=20)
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
    c.bus((326, 652, 920), 1160, 1084, 1138)
    c.finish("aturan-zona")


if __name__ == "__main__":
    for theme in THEMES:
        main_flow(theme)
        gate(theme)
        zone(theme)

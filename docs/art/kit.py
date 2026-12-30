"""Shared pieces for the animated README art: palette, embedded font, LED matrix, timeline, worker figure.

GitHub shows SVG files through <img>, so every file must stand alone: no scripts, no external fonts, no links.
Each drawing is readable without animation (that state is also used for prefers-reduced-motion).
"""
import base64
import io
import re
from html import escape
from pathlib import Path
from xml.dom.minidom import parseString

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "assets" / "readme"

INK, INK_2, INK_3 = "#13242c", "#1d3641", "#4a6875"
BOARD, BOARD_2, MIST = "#7db4c6", "#5d99ad", "#dbe7eb"
WHITE, QUIET = "#ffffff", "#9db6c0"
RED, YELLOW, GREEN, ORANGE = "#d0342a", "#f2b90c", "#2fa36b", "#f0642d"
LED_ON, LED_OFF, LED_BED = "#ff5a48", "#2b191c", "#0b1418"


# ---------------------------------------------------------------- font
def font_css(text: str) -> str:
    """Instrument Sans (OFL), cut down to the characters this drawing uses."""
    font = TTFont(ROOT / "dashboard/ui/huruf/instrument-sans.woff2")
    options = subset.Options(flavor="woff2", layout_features=["kern", "tnum"])
    cutter = subset.Subsetter(options)
    cutter.populate(text=text + " ")
    cutter.subset(font)
    buffer = io.BytesIO()
    font.flavor = "woff2"
    font.save(buffer)
    data = base64.b64encode(buffer.getvalue()).decode()
    return f"@font-face{{font-family:I;src:url(data:font/woff2;base64,{data}) format('woff2');font-weight:400 700}}"


# ---------------------------------------------------------------- LED matrix, letters read from the firmware
def firmware_font() -> dict[str, list[int]]:
    source = (ROOT / "firmware/src/matrix.cpp").read_text(encoding="utf-8")
    glyphs = {}
    for letter, width, columns in re.findall(r"\{'(.)', (\d), \{([^}]*)\}\}", source):
        glyphs[letter] = [int(c, 16) for c in columns.split(",")][: int(width)]
    return glyphs


GLYPHS = firmware_font()


def word_width(word: str) -> int:
    return sum(3 if c == " " else len(GLYPHS[c]) + 1 for c in word) - 1


def led_dots(word: str, x: float, y: float, pitch: float, columns: int = 32, start: int | None = None) -> str:
    """One path with a round dot per lit LED, laid out the way matrix.cpp centres a word."""
    column = max(0, (columns - word_width(word)) // 2) if start is None else start
    path = []
    for letter in word:
        if letter == " ":
            column += 3
            continue
        for bits in GLYPHS[letter]:
            for row in range(8):
                if bits >> row & 1:
                    path.append(f"M{x + (column + .5) * pitch:g} {y + (row + .5) * pitch:g}h0")
            column += 1
        column += 1
    return "".join(path)


# ---------------------------------------------------------------- timeline -> CSS keyframes
class Drawing:
    def __init__(self, width: int, height: int, title: str, description: str, seconds: float = 0):
        self.w, self.h, self.title, self.description, self.seconds = width, height, title, description, seconds
        self.body: list[str] = []
        self.defs: list[str] = []
        self.rules: dict[str, str] = {}
        self.words: set[str] = set()
        self.beds: set[float] = set()

    def add(self, *parts: str) -> None:
        self.body += parts

    def text(self, x, y, content, size=22, weight=500, color=MIST, anchor="start", extra="") -> str:
        self.words |= set(content)
        return (f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" font-weight="{weight}" fill="{color}" '
                f'text-anchor="{anchor}"{extra}>{escape(content, quote=False)}</text>')

    def animate(self, keys: list[tuple[float, str]], easing: str = "linear", origin: str = "") -> str:
        """keys = [(second, css declarations)]. Returns a class name; equal animations share one rule."""
        steps = "".join(f"{100 * t / self.seconds:.3f}".rstrip("0").rstrip(".") + f"%{{{css}}}" for t, css in keys)
        body = f"{steps}|{easing}|{origin}"
        if body not in self.rules:
            self.rules[body] = f"a{len(self.rules)}"
        return self.rules[body]

    def windows(self, spans: list[tuple[float, float]], fade: float = .12) -> str:
        """Visible only inside the given (from, to) spans."""
        spans = sorted(spans)
        keys = [(0, f"opacity:{1 if spans and spans[0][0] <= 0 else 0}")]
        for a, b in spans:  # out before the next one comes in, so two LED words never overlap
            if a > 0:
                keys += [(a, "opacity:0"), (a + fade, "opacity:1")]
            if b < self.seconds:
                keys += [(b - fade, "opacity:1"), (b, "opacity:0")]
        keys.append((self.seconds, f"opacity:{1 if spans and spans[-1][1] >= self.seconds else 0}"))
        return self.animate(keys)

    def bed(self, x, y, pitch, columns=32, pad=10, frame=INK_3) -> str:
        """Unlit LED matrix with its housing."""
        name = f"led{pitch:g}".replace(".", "_")
        if pitch not in self.beds:
            self.beds.add(pitch)
            self.defs.append(f'<pattern id="{name}" width="{pitch:g}" height="{pitch:g}" patternUnits="userSpaceOnUse">'
                             f'<circle cx="{pitch / 2:g}" cy="{pitch / 2:g}" r="{pitch * .36:g}" fill="{LED_OFF}"/></pattern>')
        w, h = columns * pitch, 8 * pitch
        return (f'<rect x="{x - pad:g}" y="{y - pad:g}" width="{w + 2 * pad:g}" height="{h + 2 * pad:g}" rx="{pad * .8:g}" '
                f'fill="{LED_BED}" stroke="{frame}" stroke-width="2"/>'
                f'<g transform="translate({x:g} {y:g})"><rect width="{w:g}" height="{h:g}" fill="url(#{name})"/></g>')

    def led(self, word, x, y, pitch, columns=32, start=None, cls="", color=LED_ON) -> str:
        attr = f' class="{cls}"' if cls else ""
        return (f'<path{attr} d="{led_dots(word, x, y, pitch, columns, start)}" stroke="{color}" '
                f'stroke-width="{pitch * .78:g}" stroke-linecap="round" fill="none"/>')

    def svg(self) -> str:
        style = [font_css("".join(sorted(self.words)))] if self.words else []
        style.append("text{font-family:I,'Segoe UI',system-ui,sans-serif}")
        moving = []
        for body, name in self.rules.items():
            steps, easing, origin = body.split("|")
            where = f"transform-origin:{origin};" if origin else ""
            moving.append(f"@keyframes {name}{{{steps}}}.{name}{{{where}animation:{name} {self.seconds:g}s {easing} infinite}}")
        if moving:
            style.append("@media (prefers-reduced-motion:no-preference){" + "".join(moving) + "}")
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
                f'role="img" aria-labelledby="t d"><title id="t">{escape(self.title)}</title><desc id="d">{escape(self.description)}</desc>'
                f'<style>{"".join(style)}</style>{defs}{"".join(self.body)}</svg>\n')

    def save(self, name: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name}.svg"
        svg = self.svg()
        parseString(svg.encode())  # GitHub refuses to show a file that is not well-formed XML
        path.write_text(svg, encoding="utf-8", newline="\n")
        print(f"{path.name:32} {path.stat().st_size / 1024:6.0f} KB")


# ---------------------------------------------------------------- pictures
def logo(x: float, y: float, height: float, color: str) -> str:
    source = (OUT / "logo.svg").read_text(encoding="utf-8")
    path = re.search(r' d="([^"]+)"', source)[1]
    return f'<path transform="translate({x:g} {y:g}) scale({height / 356:.4f})" fill="{color}" fill-rule="evenodd" d="{path}"/>'


def helmet(cx: float, cy: float) -> str:
    """Front view, 84 wide; (cx, cy) is the middle of the brim."""
    return (f'<g transform="translate({cx:g} {cy:g})"><path d="M-35 0C-35-27-21-42 0-42S35-27 35 0Z" fill="{YELLOW}"/>'
            f'<path d="M-6-42h12v36h-12z" fill="#ffd659"/><rect x="-43" y="-5" width="86" height="11" rx="5.5" fill="#d99f00"/></g>')


def worker(helmet_on: bool = True, vest: bool = True, carried: bool = False, held: bool = False) -> str:
    """Front view, feet at (0, 0), about 290 tall. No face on purpose: IRIS does not look at faces."""
    skin, shirt, trousers = "#a8714b", "#e8eef0", "#2b4a63"
    parts = [f'<path d="M-24-128V-10M24-128V-10" stroke="{trousers}" stroke-width="38" stroke-linecap="butt"/>',
             f'<path d="M-46 0c0-14 8-20 22-20h20V0zM46 0c0-14-8-20-22-20H4V0z" fill="{INK}"/>',
             f'<path d="M-50-196L-62-112M50-196L62-112" stroke="{shirt}" stroke-width="25" stroke-linecap="round"/>',
             f'<circle cx="-63" cy="-96" r="12" fill="{skin}"/><circle cx="63" cy="-96" r="12" fill="{skin}"/>',
             f'<path d="M-52-190c0-14 10-22 24-22h56c14 0 24 8 24 22v78h-104z" fill="{shirt}"/>',
             f'<rect x="-13" y="-226" width="26" height="24" rx="8" fill="{skin}"/><circle cx="0" cy="-246" r="29" fill="{skin}"/>'
             f'<path d="M-29-250a29 29 0 0 1 58 0c-10-10-48-10-58 0z" fill="#2a1c16"/>']
    if vest:
        parts.append(f'<path d="M-52-190c0-14 10-22 24-22h10L-6-168V-108h-46zM52-190c0-14-10-22-24-22H18L6-168V-108h46z" fill="{ORANGE}"/>'
                     f'<path d="M-52-158h44M8-158h44M-52-130h46M6-130h46" stroke="#fff3b0" stroke-width="9"/>')
    if held:  # vest in the hand: brought along, not worn
        parts.append(f'<path d="M46-104c6-8 26-8 32 0l6 62c-14 6-30 6-44 0z" fill="{ORANGE}"/><path d="M43-76h38M41-56h42" stroke="#fff3b0" stroke-width="8"/>'
                     f'<circle cx="62" cy="-102" r="12" fill="{skin}"/>')
    if helmet_on:
        parts.append(helmet(0, -252))
    if carried:
        parts.append(helmet(72, -78))
    return "".join(parts)

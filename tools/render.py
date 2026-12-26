#!/usr/bin/env python3
"""Render the profile artwork: a two-plate risograph proof.

Every colour on the sheet is one of two inks, or the overprint where they
cross. Type is converted to outlines so the SVGs look the same everywhere and
carry no font files. Screens are composed from real captures in .capture/
(run `node tools/capture.mjs` first).

    python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
    .venv/bin/python tools/render.py
"""

import io
import json
from publish import build_artwork
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "proof-20261222"
CAPTURE = ROOT / ".capture"
FONTS = ROOT / "tools" / "fonts"
PIXEL_FONT = ROOT / "assets" / "ark-pixel-12px-proportional-latin.woff2"

# ---------------------------------------------------------------- inks


def hexrgb(value):
    return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))


def rgbhex(rgb):
    return "#" + "".join(f"{round(c):02x}" for c in rgb)


def multiply(a, b):
    return rgbhex([x * y / 255 for x, y in zip(hexrgb(a), hexrgb(b))])


def screen(a, b):
    return rgbhex([255 - (255 - x) * (255 - y) / 255 for x, y in zip(hexrgb(a), hexrgb(b))])


# Light: riso Blue and Bright Red on uncoated white; ink = their overprint.
# Dark: the same two plates screen-printed on black stock.
THEMES = {
    "light": {"paper": "#f5f3ee", "a": "#0068b4", "b": "#f04e5e", "blend": "multiply"},
    "dark": {"paper": "#0f1114", "a": "#3f9bff", "b": "#ff5b6c", "blend": "screen"},
}
for t in THEMES.values():
    mix = multiply if t["blend"] == "multiply" else screen
    t["ab"] = mix(t["a"], t["b"])
    # Hairlines and slugs: the overprint, thinned on the paper.
    t["rule"] = t["ab"]
# Body text: the overprint on white stock; on black stock a warm paper white,
# because two light inks overprinted read lavender, not black.
THEMES["light"]["ink"] = THEMES["light"]["ab"]
THEMES["dark"]["ink"] = "#ece6dc"
# Two light inks screened together on black go lavender, so the dark sheet
# carries a third, key plate in paper white over the overlap instead.
THEMES["dark"]["ab"] = "#ece6dc"
THEMES["dark"]["key"] = True
THEMES["dark"]["rule"] = "#5d5a63"


# ---------------------------------------------------------------- type


def _face(path):
    font = TTFont(path)
    font.flavor = None
    data = io.BytesIO()
    font.save(data)
    return hb.Face(data.getvalue()), data.getvalue()


class Type:
    """A shaped, outlined voice: one font file at one variation instance."""

    def __init__(self, path, variations=None, tracking=0.0):
        self.face, self.blob = _face(path)
        self.font = hb.Font(self.face)
        if variations:
            self.font.set_variations(variations)
        self.upem = self.face.upem
        self.tracking = tracking
        font = TTFont(io.BytesIO(self.blob))
        self.cmap = font.getBestCmap()
        self.has_tnum = "GSUB" in font and any(
            r.FeatureTag == "tnum" for r in font["GSUB"].table.FeatureList.FeatureRecord
        )

    def _shape(self, text, tnum=False):
        missing = [c for c in text if ord(c) not in self.cmap and not c.isspace()]
        if missing:
            raise SystemExit(f"glyphs missing for {missing!r} in {text!r}")
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        # 数字统计行要等宽（tnum）：Archivo / Bricolage 带这个特性。
        # Ark Pixel 的数字本来就是等宽 600，没有 tnum 也不塌，缺特性时直接跳过。
        features = {"tnum": True} if tnum and self.has_tnum else None
        hb.shape(self.font, buf, features)
        return buf.glyph_infos, buf.glyph_positions

    def width(self, text, size, tnum=False):
        _, pos = self._shape(text, tnum=tnum)
        adv = sum(p.x_advance for p in pos) + self.tracking * self.upem * len(pos)
        return adv * size / self.upem

    def path(self, text, size, x, y, anchor="start", tnum=False):
        if anchor != "start":
            w = self.width(text, size, tnum=tnum)
            x -= w if anchor == "end" else w / 2
        infos, pos = self._shape(text, tnum=tnum)
        scale = size / self.upem
        pen = SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        cursor = 0.0
        for info, p in zip(infos, pos):
            gx = x + (cursor + p.x_offset) * scale
            gy = y - p.y_offset * scale
            self.font.draw_glyph_with_pen(
                info.codepoint, TransformPen(pen, (scale, 0, 0, -scale, gx, gy))
            )
            cursor += p.x_advance + self.tracking * self.upem
        return pen.getCommands()

    def wrap(self, text, size, width):
        words, lines, line = text.split(" "), [], ""
        for word in words:
            trial = f"{line} {word}".strip()
            if line and self.width(trial, size) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line]


DISPLAY = Type(FONTS / "archivo-latin.woff2", {"wdth": 62, "wght": 900})
LABEL = Type(FONTS / "archivo-latin.woff2", {"wdth": 72, "wght": 800}, tracking=0.02)
TEXT = Type(FONTS / "archivo-latin.woff2", {"wdth": 88, "wght": 500})
PAIR = Type(FONTS / "bricolage-grotesque-latin.woff2", {"wdth": 78, "wght": 800, "opsz": 96})
PIXEL = Type(PIXEL_FONT)


# ---------------------------------------------------------------- sheet furniture


class Sheet:
    def __init__(self, width, height, theme, title, desc):
        self.w, self.h, self.t = width, height, THEMES[theme]
        self.title, self.desc = title, desc
        self.style, self.body = [], []
        # Phone sheets render at ~0.45x, so their small type is set larger.
        self.slug = 24 if width >= 1600 else 30

    def add(self, markup):
        self.body.append(markup)

    def fill(self, d, ink, extra=""):
        if d:
            self.add(f'<path d="{d}" fill="{self.t[ink]}"{extra}/>')

    def rule(self, x1, y1, x2, y2, ink="rule", width=1.5, extra=""):
        self.add(
            f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{self.t[ink]}" '
            f'stroke-width="{width}" fill="none"{extra}/>'
        )

    def crops(self, inset=34, length=22):
        """Crop marks at the four trim corners, off the live area."""
        w, h, i, n = self.w, self.h, inset, length
        for cx, sx in ((i, -1), (w - i, 1)):
            for cy, sy in ((i, -1), (h - i, 1)):
                self.rule(cx + sx * 6, cy, cx + sx * (6 + n), cy, width=1)
                self.rule(cx, cy + sy * 6, cx, cy + sy * (6 + n), width=1)

    def target(self, x, y, r=11):
        """A registration target: both plates, so misregistration shows."""
        for ink, dx, dy in (("a", -1.2, -0.8), ("b", 1.2, 0.8)):
            stroke = f'stroke="{self.t[ink]}" stroke-width="1.4" fill="none"'
            self.add(
                f'<g style="mix-blend-mode:{self.t["blend"]}">'
                f'<circle cx="{x + dx:.1f}" cy="{y + dy:.1f}" r="{r}" {stroke}/>'
                f'<path d="M{x + dx - r - 7:.1f} {y + dy:.1f}h{2 * r + 14}M{x + dx:.1f} {y + dy - r - 7:.1f}v{2 * r + 14}" {stroke}/></g>'
            )

    def swatches(self, x, y, size=18, gap=6, labels=True):
        """Colour bar: plate A, plate B, and their overprint."""
        for i, ink in enumerate(("a", "b", "ab")):
            sx = x + i * (size + gap + (34 if labels else 0))
            self.add(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" fill="{self.t[ink]}"/>')
            if labels:
                self.fill(PIXEL.path(("A", "B", "A+B")[i], 12, sx + size + 6, y + size - 4), "ink")

    def finish(self, bottom):
        self.h = round(bottom)
        self.crops()

    def paper_grain(self):
        """A fine stochastic tooth, printed in both inks at low opacity.

        It stays inside the two-ink palette: every mark is plate A or B,
        only the amount of paper showing through changes. Kept tiny and
        deterministic so the SVGs stay diffable and light.
        """
        marks = [
            (4.2, 5.1, 0.9, "a", 0.12),
            (13.8, 2.4, 0.6, "b", 0.10),
            (21.5, 8.2, 1.0, "a", 0.10),
            (31.0, 4.6, 0.7, "b", 0.12),
            (38.4, 10.5, 0.8, "a", 0.09),
            (8.6, 16.8, 0.7, "b", 0.10),
            (17.2, 21.4, 1.1, "a", 0.11),
            (27.8, 17.0, 0.6, "a", 0.09),
            (35.2, 24.2, 0.9, "b", 0.11),
            (3.0, 28.4, 0.8, "a", 0.10),
            (11.4, 34.2, 0.6, "b", 0.09),
            (22.4, 30.1, 0.7, "a", 0.12),
            (30.6, 35.8, 0.8, "b", 0.10),
            (40.2, 30.6, 0.6, "a", 0.09),
            (15.0, 12.6, 0.5, "a", 0.08),
            (29.0, 28.0, 0.5, "b", 0.08),
        ]
        dots = "".join(
            f'<circle cx="{x}" cy="{y}" r="{r}" fill="{self.t[ink]}" opacity="{o}"/>'
            for x, y, r, ink, o in marks
        )
        return (
            f'<defs><pattern id="paper-grain" width="42" height="42" '
            f'patternUnits="userSpaceOnUse">{dots}</pattern></defs>\n'
            f'<rect width="{self.w}" height="{self.h}" fill="url(#paper-grain)"/>\n'
        )

    def halftone_wedge(self, x, y, cols, rows, cell, ink="a", corner="tr", max_r=3.0):
        """A halftone fade built from real dots, like a rolled print test."""
        dots = []
        for c in range(cols):
            for r in range(rows):
                fx = 1 - c / max(cols - 1, 1)
                fy = 1 - r / max(rows - 1, 1)
                if corner == "br":
                    fx, fy = 1 - fx, 1 - fy
                rad = max_r * (fx * fy) ** 0.55
                if rad < 0.45:
                    continue
                cx = x + c * cell + (cell / 2 if r % 2 else 0)
                cy = y + r * cell
                dots.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.2f}"/>')
        if dots:
            self.add(
                f'<g fill="{self.t[ink]}" opacity="0.62">' + "".join(dots) + "</g>"
            )

    def trend(self, x, y, w, h, up=True, ink="a", width=5, step=0.1):
        """A hand-plotted price romp: enough zigzag to read as a market, not a vector toy."""
        climb = [(0.0, 0.80), (0.10, 0.65), (0.17, 0.71), (0.28, 0.48),
                 (0.36, 0.55), (0.48, 0.36), (0.57, 0.43), (0.68, 0.25),
                 (0.76, 0.32), (0.87, 0.14), (0.95, 0.18), (1.0, 0.04)]
        fall = [(p, round(1 - q, 4)) for p, q in climb]
        pts = climb if up else fall
        d = " ".join(
            ("M" if i == 0 else "L") + f"{x + px * w:.1f} {y + py * h:.1f}"
            for i, (px, py) in enumerate(pts)
        )
        self.add(
            f'<path d="{d}" fill="none" stroke="{self.t[ink]}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
        )
        ex, ey = x + pts[-1][0] * w, y + pts[-1][1] * h
        if up:
            self.add(
                f'<path d="M{ex - width * 3.2:.1f} {ey + width * 0.4:.1f}'
                f'L{ex:.1f} {ey:.1f}L{ex - width * 0.4:.1f} {ey + width * 3.2:.1f}" '
                f'fill="none" stroke="{self.t[ink]}" stroke-width="{width}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )
        else:
            self.add(
                f'<path d="M{ex - width * 3.2:.1f} {ey - width * 0.4:.1f}'
                f'L{ex:.1f} {ey:.1f}L{ex - width * 0.4:.1f} {ey - width * 3.2:.1f}" '
                f'fill="none" stroke="{self.t[ink]}" stroke-width="{width}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )
        return pts

    def trend_plot(self, x, y, w, h, mobile=False):
        """Crossing blue-up / red-down market lines with sparse riso halftone and overprint reticle."""
        # Sparse two-ink riso halftone bands tucked in opposite corners
        step = 18 if not mobile else 16
        dots_a, dots_b = [], []
        cols = int(w // step)
        rows = int(h // step)
        for c in range(cols + 1):
            fx = c / max(cols, 1)
            for r in range(rows + 1):
                fy = r / max(rows, 1)
                cx = x + c * step + (step * 0.5 if r % 2 else 0)
                cy = y + r * step
                if cx > x + w:
                    continue
                # Blue dots sit beneath the rising half (right & lower-right)
                if fx > 0.34 and fy > (0.95 - fx * 0.85):
                    rad = 1.6 * min(1.0, (fx - 0.32) * 1.4)
                    if rad >= 0.5:
                        dots_a.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.2f}"/>')
                # Red dots sit above the falling half (left & lower-right tail)
                if fx < 0.62 and fy < (0.18 + fx * 0.72):
                    rad = 1.5 * min(1.0, (0.66 - fx) * 1.4)
                    if rad >= 0.5:
                        dots_b.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.2f}"/>')
        if dots_a:
            self.add(f'<g fill="{self.t["a"]}" opacity="0.22">{"".join(dots_a)}</g>')
        if dots_b:
            self.add(f'<g fill="{self.t["b"]}" opacity="0.22">{"".join(dots_b)}</g>')
        # Midline baseline
        self.rule(x, y + h * 0.5, x + w, y + h * 0.5, ink="rule", width=1, extra=' stroke-dasharray="2 6" opacity="0.55"')
        stroke_w = 5 if not mobile else 4.5
        self.trend(x, y, w, h, up=True, ink="a", width=stroke_w)
        self.trend(x, y, w, h, up=False, ink="b", width=stroke_w)
        # Overprint reticle where the two lines cross (~26% across, midpoint)
        kx, ky = x + w * 0.27, y + h * 0.5
        self.target(kx, ky, r=9)
        # Clear printed labels at the right end of each line
        lbl_size = 18 if not mobile else 20
        self.fill(PIXEL.path("BUYERS UP", lbl_size, x + w - 28, y + 6, "end"), "a")
        self.fill(PIXEL.path("SELLERS DOWN", lbl_size, x + w - 28, y + h + 8, "end"), "b")

    def press_ruler(self, x1, x2, y):
        """A fine printer's trim gauge along the slug rule."""
        ticks = []
        step = 16
        i = 0
        cx = x1
        while cx <= x2 + 0.1:
            th = 9 if i % 5 == 0 else 4.5
            ticks.append(f"M{cx:.1f} {y:.1f}v{th:.1f}")
            cx += step
            i += 1
        self.add(
            f'<path d="{"".join(ticks)}" stroke="{self.t["rule"]}" stroke-width="1" '
            f'fill="none" opacity="0.48"/>'
        )

    def svg(self):
        style = "".join(self.style)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{self.title}</title><desc id="desc">{self.desc}</desc>\n'
            + (f"<style>{style}</style>\n" if style else "")
            + f'<rect width="{self.w}" height="{self.h}" fill="{self.t["paper"]}"/>\n'
            + self.paper_grain()
            + "\n".join(self.body)
            + "\n</svg>\n"
        )


def write(directory, name, markup):
    (directory / name).write_text(markup, encoding="utf-8")


# ---------------------------------------------------------------- masthead

# The one animated moment: the two plates arrive from opposite sides and land
# a hair out of register. Reduced motion shows the landed state.
MOTION = (
    ".plate{animation:register 2s cubic-bezier(.16,1,.3,1) .22s both}"
    ".plate-b{animation-name:register-b}"
    "@keyframes register{from{transform:translate(-42px,-16px) rotate(-.8deg)}to{transform:translate(0,0) rotate(0)}}"
    "@keyframes register-b{from{transform:translate(42px,16px) rotate(.8deg)}to{transform:translate(0,0) rotate(0)}}"
    "@media (prefers-reduced-motion:reduce){.plate,.plate-b{animation:none}}"
)

MARGIN = 70


def slug(s, left, right=None, right_ink="ink"):
    """Printer's slug: what this sheet is (left) and its number (right)."""
    s.fill(PIXEL.path(left, s.slug, MARGIN, 92), "ink")
    if right:
        s.fill(PIXEL.path(right, s.slug, s.w - MARGIN, 92, "end"), right_ink)
    s.rule(MARGIN, 114, s.w - MARGIN, 114, width=1)
    return 114


def two_plates(s, d, offset=3, animate=False):
    """Print one outline on both plates, offset, overprinting where they meet."""
    for ink, cls, sign in (("a", "plate", -1), ("b", "plate plate-b", 1)):
        inner = f'<path d="{d}" fill="{s.t[ink]}" transform="translate({sign * offset} {sign * offset * 0.6:.1f})"/>'
        if animate:
            inner = f'<g class="{cls}">{inner}</g>'
        s.add(f'<g style="mix-blend-mode:{s.t["blend"]}">{inner}</g>')
    if s.t.get("key"):
        s.add(f'<path d="{d}" fill="{s.t["ab"]}"/>')


def colophon(s, y, items, mobile=False):
    """Three ruled columns of printer's notes at the foot of a sheet."""
    s.rule(MARGIN, y, s.w - MARGIN, y, ink="ink", width=1.5)
    if mobile:
        row = y + 44
        for i, (kicker, line) in enumerate(items):
            s.fill(PIXEL.path(kicker, 22, MARGIN, row), "b" if i % 2 else "a")
            row += 32
            s.fill(LABEL.path(line, 26, MARGIN, row), "ink")
            row += 48
        return row - 24
    n = len(items)
    col_w = (s.w - 2 * MARGIN) / n
    for i, (kicker, line) in enumerate(items):
        x = MARGIN + i * col_w
        if i:
            s.rule(x - 20, y + 18, x - 20, y + 90, width=1)
        s.fill(PIXEL.path(kicker, 22, x, y + 42), "b" if i == 1 else "a")
        s.fill(LABEL.path(line, 25, x, y + 84), "ink")
    return y + 92


def market_cards(s, x, y, scale):
    """Two hand-set word cards, sharing one chart reflected across the price axis."""
    paper, ink = s.t["paper"], s.t["ink"]
    s.add(f'<g transform="translate({x} {y}) scale({scale})">')
    for n, (word, plate, angle) in enumerate([("RALLY", "a", -13), ("SELLOFF", "b", 11)]):
        colour = s.t[plate]
        s.add(f'<g transform="translate({28 + n * 224} {24 + n * 24}) rotate({angle} 132 170)">')
        s.add(f'<rect x="10" y="12" width="264" height="340" rx="18" fill="{ink}"/>')
        s.add(f'<rect width="264" height="340" rx="18" fill="{paper}" stroke="{ink}" stroke-width="6"/>')
        s.add(f'<rect x="15" y="15" width="234" height="79" rx="8" fill="{colour}"/>')
        s.fill(LABEL.path(word, 51, 132, 73, "middle"), "paper")
        for k in range(5):
            s.rule(21, 122 + k * 37, 242, 122 + k * 37, plate, 1.4, ' opacity=".36"')
        for k, level in enumerate((0, 31, 17, 69, 57, 88, 114)):
            cx = 34 + k * 32
            cy = 139 + level if n else 253 - level
            s.rule(cx, cy - 26, cx, cy + 26, plate, 4)
            s.add(f'<rect x="{cx - 10}" y="{cy - 15}" width="20" height="30" fill="{colour}"/>')
        s.rule(15, 294, 249, 294, "ink", 2, ' stroke-dasharray="7 6"')
        s.fill(PIXEL.path("02 / DOWN" if n else "01 / UP", 21, 22, 324), "ink")
        s.add('</g>')
    # Coin with a milled edge and the same K as the game pass.
    for dx, dy, tone in [(5, 8, ink), (0, 0, paper)]:
        s.add(f'<circle cx="{229+dx}" cy="{333+dy}" r="63" fill="{tone}" stroke="{ink}" stroke-width="5"/>')
    s.add(f'<circle cx="229" cy="333" r="52" fill="none" stroke="{ink}" stroke-width="5" stroke-dasharray="5 5"/>')
    s.fill(DISPLAY.path("K", 78, 229, 361, "middle"), "ink")
    for px, py, r, tone in [(5, 11, 28, "b"), (348, 0, 21, "a"), (515, 349, 26, "a")]:
        s.fill(f"M{px} {py-r} q3 {r-3} {r} {r} q-{r-3} 3 -{r} {r} q-3 -{r-3} -{r} -{r} q{r-3} -3 {r} -{r}Z", tone)
    s.add('</g>')


def trading_floor(s, mobile):
    """An engraved radial fan behind the two cards and a punched ticket edge."""
    import math

    cx, cy = (400, 513) if mobile else (1237, 297)
    base = 566 if mobile else 446
    height = 892 if mobile else 665
    s.fill(f"M0 {base}H{s.w}V{height}H0Z", "ink")
    for n in range(64):
        angle = n * math.pi / 32
        radius = 257 if mobile else 279
        def point(a):
            return f"{cx + radius*math.cos(a):.1f} {cy + radius*math.sin(a):.1f}"
        s.fill(f"M{cx} {cy}L{point(angle)}L{point(angle+.053)}Z", "b" if n % 4 else "a",
               ' opacity=".36"')
    for x in range(20, s.w, 40):
        s.add(f'<circle cx="{x}" cy="{height}" r="9" fill="{s.t["paper"]}"/>')


def masthead(directory, theme, mobile=False):
    w = 800 if mobile else 1600
    s = Sheet(w, 0, theme, "cookabc — two ways to learn finance by doing",
              "Two words from the market, rally and selloff. A rising blue chart and a falling red "
              "chart overlap behind a Kachi coin, beside the two-colour cookabc print.")
    s.style.append(MOTION)
    trading_floor(s, mobile)
    s.fill(PIXEL.path("MARKET NOTES   /   01 + 02", 27, MARGIN, 64), "ink")
    s.rule(MARGIN, 85, 730 if mobile else 900, 85, "ink", 2)
    size = (650 if mobile else 832) / DISPLAY.width("cookabc", 1)
    baseline = 270 if mobile else 326
    two_plates(s, DISPLAY.path("cookabc", size, MARGIN, baseline), offset=3, animate=True)
    if mobile:
        market_cards(s, 143, 325, .97)
        s.fill(LABEL.path("LEARN FINANCE BY DOING.", 52, 400, 788, "middle"), "paper")
        s.fill(PIXEL.path("读懂涨跌 · 试下第一单", 33, 400, 848, "middle"), "paper")
        s.h = 896
    else:
        market_cards(s, 960, 111, 1.06)
        s.fill(LABEL.path("LEARN FINANCE BY DOING.", 66, MARGIN, 534), "paper")
        s.fill(PIXEL.path("读懂涨跌 · 试下第一单", 35, MARGIN, 600), "paper")
        s.fill(PIXEL.path("KACHI  /  TRADING STREET", 27, 1520, 622, "end"), "paper")
        s.h = 670
    write(directory, f"masthead{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


# ---------------------------------------------------------------- proof A: Kachi 交易街

KACHI_GAME_STOPS = [
    ("1", "ALLOCATION", "分配资金", "Broad ETF · single stock · cash"),
    ("2", "LIMIT ORDERS", "限价下单", "Limit · market · wait"),
    ("3", "EARNINGS", "财报估值", "Profit, EPS and P/E"),
    ("4", "OPTION EXPIRY", "期权到期", "Call option and break-even"),
    ("5", "LEVERAGE", "杠杆压力", "Margin, liquidation line and the coaster"),
    ("6", "WALLET SAFETY", "钱包安全", "Six stamps and the risk line"),
]


def route_node(s, x, y, label, r=21):
    """A route stop: paper-filled disc so the route line never crosses the numeral."""
    s.add(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="{s.t["paper"]}" '
        f'stroke="{s.t["a"]}" stroke-width="2.6"/>'
    )
    s.fill(PIXEL.path(label, r * 1.05, x, y + r * 0.38, "middle"), "a")


def register_stamp(s, x, y, n, r=18):
    """A stamp collected at a stop: two rings slightly out of register."""
    for ink, dx, dy in (("a", -1.1, -0.7), ("b", 1.1, 0.7)):
        s.add(
            f'<circle cx="{x + dx:.1f}" cy="{y + dy:.1f}" r="{r}" fill="none" '
            f'stroke="{s.t[ink]}" stroke-width="1.7" style="mix-blend-mode:{s.t["blend"]}"/>'
        )
    s.fill(PIXEL.path(str(n), r * 0.95, x, y + r * 0.36, "middle"), "ink")


def coaster(s, x, y, w, h, risk_y, label=True):
    """The leverage coaster: the line rides up, tips over and meets the red risk line."""
    pts = [(0.0, 0.86), (0.12, 0.68), (0.2, 0.74), (0.3, 0.44), (0.38, 0.52),
           (0.48, 0.12), (0.56, 0.24), (0.64, 0.08), (0.72, 0.58), (0.8, 0.46),
           (0.9, 0.84), (1.0, 0.90)]
    d = " ".join(
        ("M" if i == 0 else "L") + f"{x + px * w:.1f} {y + py * h:.1f}"
        for i, (px, py) in enumerate(pts)
    )
    s.add(
        f'<path d="M{x:.1f} {risk_y:.1f}H{x + w:.1f}" fill="none" stroke="{s.t["b"]}" '
        f'stroke-width="2" stroke-dasharray="9 7"/>'
    )
    s.add(
        f'<path d="{d}" fill="none" stroke="{s.t["a"]}" stroke-width="4.2" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
    )
    if label:
        s.fill(PIXEL.path("LEVERAGE COASTER", 19, x, y - 10), "a")
        tag = "RISK LINE"
        tw = PIXEL.width(tag, 19)
        tx = x + w - tw
        s.add(
            f'<rect x="{tx - 5:.1f}" y="{risk_y - 25:.1f}" width="{tw + 10:.1f}" height="24" '
            f'fill="{s.t["paper"]}"/>'
        )
        s.fill(PIXEL.path(tag, 19, tx, risk_y - 8), "b")


def kachi_game(directory, theme, mobile=False):
    desc = (
        "Kachi 交易街: six stops played for stamps with $10,000 of virtual money — "
        + "; ".join(f"{n}. {zh} ({en}): {note}" for n, en, zh, note in KACHI_GAME_STOPS)
        + ". Each stop offers three tickets; standard tier needs six stamps, 70 points and a $7,000 risk line. "
        "Night market, leverage coaster and post office letters. No account, no real money, no investment advice."
    )
    w = 800 if mobile else 1600
    s = Sheet(w, 0, theme, "Kachi 交易街 — play the street", desc)
    top = slug(s, "PLATE B · KACHI 交易街", None if mobile else "SIX STOPS · $10,000")
    s.fill(PIXEL.path("Kachi 交易街 · 六站投资冒险", 28, MARGIN, top + 52), "a")
    if mobile:
        size = (w - 2 * MARGIN) / DISPLAY.width("PLAY THE", 1)
        y = top + 70 + size * 0.74
        two_plates(s, DISPLAY.path("PLAY THE", size, MARGIN, y), 2)
        y += size * 0.86
        two_plates(s, DISPLAY.path("STREET.", size, MARGIN, y), 2)
    else:
        size = (w - 2 * MARGIN) / DISPLAY.width("PLAY THE STREET.", 1)
        y = top + 70 + size * 0.74
        two_plates(s, DISPLAY.path("PLAY THE STREET.", size, MARGIN, y), 3)
    y += size * 0.25 + 30
    s.rule(MARGIN, y, w - MARGIN, y, ink="ink", width=2)
    body = y + 40

    if mobile:
        # The route runs down the left; the notes wrap under each stop's names.
        route_x = MARGIN + 22
        x_text = MARGIN + 58
        geoms = []
        ry = body
        for n, en, zh, note in KACHI_GAME_STOPS:
            lines = TEXT.wrap(note, 27, w - MARGIN - x_text)
            h = 78 + (len(lines) - 1) * 32 + 10
            geoms.append((n, en, zh, lines, ry, ry + 28, h))
            ry += h
        s.rule(route_x, geoms[0][5], route_x, geoms[-1][5], ink="a", width=2.4)
        for n, en, zh, lines, row, cy, h in geoms:
            route_node(s, route_x, cy, n, r=18)
            s.fill(PIXEL.path(zh, 32, x_text, row + 38), "ink")
            s.fill(LABEL.path(en, 23, x_text + PIXEL.width(zh, 32) + 16, row + 36), "a")
            ty = row + 78
            for line in lines:
                s.fill(TEXT.path(line, 27, x_text, ty), "ink")
                ty += 32
            s.rule(MARGIN, row + h - 10, w - MARGIN, row + h - 10, width=1, extra=' stroke-dasharray="3 6"')
        route_end = ry - 6

        box_top = route_end + 18
        box_x, box_w = MARGIN, w - 2 * MARGIN
        s.rule(box_x, box_top, box_x + box_w, box_top, ink="ink", width=1.5)
        inner = box_x + 20
        s.fill(PIXEL.path("PLAY MONEY", 21, inner, box_top + 40), "a")
        s.fill(PAIR.path("$10,000", 48, inner, box_top + 96), "ink")
        s.fill(PIXEL.path("只用虚拟资金", 24, inner, box_top + 132), "ink")
        rows = [
            ("EVERY STOP", "three tickets", "ink"),
            ("STANDARD", "six stamps · 70 points", "ink"),
            ("RISK LINE", "$7,000", "b"),
        ]
        ry2 = box_top + 170
        for k, v, ink in rows:
            s.fill(LABEL.path(k, 21, inner, ry2), "ink")
            s.fill(TEXT.path(v, 23, inner + 160, ry2), ink)
            ry2 += 30
        # Coaster + stamps in the right half.
        cx0 = inner + 342
        coaster(s, cx0, box_top + 76, box_w - 382, 78, box_top + 130)
        for i in range(6):
            register_stamp(s, cx0 + 18 + i * 46, box_top + 250, i + 1, r=16)
        body_end = box_top + 294
    else:
        # Left: the six-stop route. Right: a play-money ledger with coaster & stamps.
        left_end = 1050
        right_x = 1100
        box_w = w - MARGIN - right_x
        route_x = MARGIN + 24
        row_h = 74
        geoms = []
        ry = body
        for n, en, zh, note in KACHI_GAME_STOPS:
            geoms.append((n, en, zh, note, ry, ry + 30))
            ry += row_h
        s.rule(route_x, geoms[0][5], route_x, geoms[-1][5], ink="a", width=3)
        for n, en, zh, note, row, cy in geoms:
            route_node(s, route_x, cy, n, r=20)
            x_text = MARGIN + 60
            s.fill(PIXEL.path(zh, 34, x_text, row + 38), "ink")
            s.fill(LABEL.path(en, 27, x_text + PIXEL.width(zh, 34) + 22, row + 37), "ink")
            s.fill(TEXT.path(note, 26, left_end, row + 36, "end"), "ink")
            s.rule(MARGIN, row + row_h - 12, left_end, row + row_h - 12, width=1, extra=' stroke-dasharray="3 6"')
        left_end_y = body + len(KACHI_GAME_STOPS) * row_h - 12

        bt = body - 8
        s.add(
            f'<rect x="{right_x}" y="{bt}" width="{box_w}" height="534" fill="none" '
            f'stroke="{s.t["ink"]}" stroke-width="1.5"/>'
        )
        inner = right_x + 24
        s.fill(PIXEL.path("PLAY MONEY", 21, inner, bt + 40), "a")
        s.fill(PAIR.path("$10,000", 58, inner, bt + 104), "ink")
        s.fill(PIXEL.path("只用虚拟资金 · VIRTUAL MONEY", 20, inner, bt + 132), "ink")
        s.rule(inner, bt + 150, right_x + box_w - 24, bt + 150, width=1)
        rows = [
            ("EVERY STOP", "three tickets · one receipt · one stamp"),
            ("STANDARD TIER", "six stamps · 70 points"),
            ("RISK LINE", "$7,000"),
        ]
        ry2 = bt + 184
        for k, v in rows:
            ink = "b" if k == "RISK LINE" else "ink"
            s.fill(LABEL.path(k, 20, inner, ry2), "b" if k == "RISK LINE" else "a")
            s.fill(TEXT.path(v, 23, inner, ry2 + 26), ink)
            ry2 += 58
        s.rule(inner, bt + 350, right_x + box_w - 24, bt + 350, width=1)
        coaster(s, inner, bt + 402, box_w - 48, 82, bt + 454)
        s.rule(inner, bt + 486, right_x + box_w - 24, bt + 486, width=1)
        for i in range(6):
            register_stamp(s, inner + 20 + i * 56, bt + 512, i + 1, r=17)
        body_end = max(left_end_y, bt + 534)

    footer = body_end + 28
    s.rule(MARGIN, footer, w - MARGIN, footer, ink="ink", width=1.5)
    stubs = [
        ("SIDE · 01", "NIGHT MARKET", "夜市 · 交易街支线", "a"),
        ("SIDE · 02", "LEVERAGE COASTER", "杠杆过山车 · 贴近风险线", "b"),
        ("SIDE · 03", "POST OFFICE LETTERS", "邮局来信 · 票据与印章", "a"),
    ]
    if mobile:
        ry3 = footer + 36
        for tag, en, zh, ink in stubs:
            s.fill(PIXEL.path(tag, 20, MARGIN, ry3), ink)
            s.fill(LABEL.path(en, 24, MARGIN + 130, ry3), "ink")
            s.fill(PIXEL.path(zh, 24, MARGIN, ry3 + 34), "ink")
            ry3 += 76
            s.rule(MARGIN, ry3 - 26, w - MARGIN, ry3 - 26, width=1, extra=' stroke-dasharray="3 6"')
        s.fill(PIXEL.path("新手 / 标准 / 严格 · 只用虚拟资金", 24, MARGIN, ry3 + 6), "a")
        end_y = ry3 + 12
    else:
        # Three perforated ticket stubs side by side + swatches tucked on the right
        stub_area = w - 2 * MARGIN - 236
        col_w = stub_area / 3
        for i, (tag, en, zh, ink) in enumerate(stubs):
            sx = MARGIN + i * col_w
            if i:
                s.rule(sx - 16, footer + 18, sx - 16, footer + 114, width=1, extra=' stroke-dasharray="4 5"')
            s.fill(PIXEL.path(tag, 19, sx, footer + 42), ink)
            s.fill(LABEL.path(en, 22, sx, footer + 78), "ink")
            s.fill(PIXEL.path(zh, 22, sx, footer + 110), "ink")
        s.rule(MARGIN + stub_area + 10, footer + 18, MARGIN + stub_area + 10, footer + 114, width=1)
        s.fill(PIXEL.path("新手 / 标准 / 严格", 21, w - MARGIN, footer + 44, "end"), "ink")
        s.swatches(w - MARGIN - 196, footer + 78)
        end_y = footer + 116
    s.finish(end_y + (50 if not mobile else 44))
    write(directory, f"kachi-game-proof{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


# ---------------------------------------------------------------- proof B: Kachi

KACHI_TRICK = "A rally is buyers pushing prices up; a selloff is sellers pushing them down."
KACHI_PAIRS = [
    ("slump", "rebound"),
    ("beat", "miss"),
    ("revenue", "earnings"),
    ("coupon", "yield"),
    ("hawkish", "dovish"),
    ("capex", "opex"),
    ("in-sample", "out-of-sample"),
    ("hedge", "pledge"),
]


def slash(s, x, base, size):
    """Kachi's own mark between twins: a red stroke leaning forward."""
    s.add(
        f'<path d="M{x:.1f} {base + size * 0.04:.1f}L{x + size * 0.2:.1f} {base - size * 0.66:.1f}" '
        f'stroke="{s.t["b"]}" stroke-width="{size * 0.085:.1f}" stroke-linecap="round" '
        f'style="mix-blend-mode:{s.t["blend"]}"/>'
    )


def fit_pair_size(pairs, width, start, index_gap=0):
    """Largest Bricolage size whose longest twin pair fits one column."""
    size = start
    while size > 20:
        widest = max(
            PAIR.width(a, size) + PAIR.width(" / ", size) + PAIR.width(b, size)
            for a, b in pairs
        )
        if widest + index_gap <= width:
            return size, widest
        size -= 1
    return size, widest


def kachi(directory, theme, mobile=False):
    desc = (
        "Kachi: the pair rally / selloff set large, rally in blue and selloff in red. "
        f"The trick: {KACHI_TRICK} More pairs from the course: "
        + ", ".join(f"{a} / {b}" for a, b in KACHI_PAIRS)
        + ". 8 packs, 281 entries (244 distinct meanings), 167 confusion pairs, 159 lessons, 2,032 prompts."
    )
    w = 800 if mobile else 1600
    s = Sheet(w, 0, theme, "Kachi — rally / selloff", desc)
    top = slug(s, "PLATE A · KACHI", "FIRST PAIR · OPPOSITES")
    if mobile:
        size = (w - 2 * MARGIN) / PAIR.width("selloff", 1)
        base = top + 20 + size * 0.74
        s.fill(PAIR.path("rally", size, MARGIN, base), "a")
        slash(s, MARGIN + PAIR.width("rally", size) + size * 0.1, base, size)
        base += size * 0.86
        s.fill(PAIR.path("selloff", size, MARGIN, base), "b")
    else:
        gap = 0.42
        size = (w - 2 * MARGIN) / (PAIR.width("rally", 1) + PAIR.width("selloff", 1) + gap)
        base = top + 20 + size * 0.74
        aw = PAIR.width("rally", size)
        s.fill(PAIR.path("rally", size, MARGIN, base), "a")
        slash(s, MARGIN + aw + size * gap * 0.25, base, size)
        s.fill(PAIR.path("selloff", size, w - MARGIN, base, "end"), "b")
    y = base + size * 0.25 + 14
    s.rule(MARGIN, y, w - MARGIN, y, ink="ink", width=2)
    body = y + 46

    if mobile:
        left_x, left_w = MARGIN, w - 2 * MARGIN
    else:
        left_x, left_w = MARGIN, 820
        right_x = 960
    # ── left: the trick as two colour-coded statements + a crossing price chart
    s.fill(PIXEL.path("THE TRICK", s.slug, left_x, body), "b")
    ly = body + 62
    s.fill(LABEL.path("A RALLY IS", 27, left_x, ly), "ink")
    ly += 54
    s.fill(TEXT.path("buyers pushing prices up.", 41, left_x, ly), "a")
    ly += 26
    s.rule(left_x, ly, left_x + left_w, ly, width=1, extra=' stroke-dasharray="3 6"')
    ly += 48
    s.fill(LABEL.path("A SELLOFF IS", 27, left_x, ly), "ink")
    ly += 54
    s.fill(TEXT.path("sellers pushing them down.", 41, left_x, ly), "b")
    ly += 24
    s.rule(left_x, ly, left_x + left_w, ly, width=1, extra=' stroke-dasharray="3 6"')
    chart_y = ly + 48
    chart_h = 138 if not mobile else 108
    s.trend_plot(left_x, chart_y, left_w, chart_h - 14, mobile=mobile)
    s.rule(left_x, chart_y + chart_h + 10, left_x + left_w, chart_y + chart_h + 10, ink="rule", width=1, extra=' stroke-dasharray="1 7"')
    left_bottom = chart_y + chart_h + 10

    if mobile:
        s.rule(MARGIN, left_bottom + 42, w - MARGIN, left_bottom + 42, ink="ink", width=1.5)
        body2 = left_bottom + 92
        s.fill(PIXEL.path("MORE PAIRS", s.slug, MARGIN, body2), "ink")
        s.fill(PIXEL.path("08", 21, MARGIN + left_w, body2, "end"), "ink")
        s.rule(MARGIN, body2 + 16, w - MARGIN, body2 + 16, width=1)
        size2, _ = fit_pair_size(KACHI_PAIRS, left_w - 44, 36, 44)
        row_h = round(size2 * 1.42)
        rx, ry = MARGIN, body2 + 76
        for i, (first, second) in enumerate(KACHI_PAIRS):
            s.fill(PIXEL.path(f"{i + 1:02d}", 19, rx, ry), "ink")
            s.fill(PAIR.path(first, size2, rx + 44, ry), "a")
            sx = rx + 44 + PAIR.width(first, size2)
            slash(s, sx + size2 * 0.12, ry, size2 * 0.78)
            s.fill(PAIR.path(second, size2, sx + size2 * 0.44, ry), "b")
            if i < len(KACHI_PAIRS) - 1:
                s.rule(rx, ry + size2 * 0.28, w - MARGIN, ry + size2 * 0.28, width=1, extra=' stroke-dasharray="3 6"')
            ry += row_h
        end_y = ry - row_h + 26
        s.rule(MARGIN, end_y, w - MARGIN, end_y, ink="ink", width=1.5)
        s.fill(PIXEL.path("8 PACKS · 281 ENTRIES · 167 PAIRS", s.slug, MARGIN, end_y + 54, tnum=True), "ink")
        s.fill(PIXEL.path("159 LESSONS · 2,032 PROMPTS", s.slug, MARGIN, end_y + 96, tnum=True), "ink")
        end_y += 96
    else:
        # ── right: an indexed specimen rack of the eight pairs
        right_w = w - MARGIN - right_x
        s.fill(PIXEL.path("MORE PAIRS", s.slug, right_x, body), "ink")
        s.fill(PIXEL.path("08", 21, right_x + right_w, body, "end"), "ink")
        s.rule(right_x, body + 16, right_x + right_w, body + 16, width=1)
        idx = 44
        size2, _ = fit_pair_size(KACHI_PAIRS, right_w - idx, 38, idx)
        row_h = round(size2 * 1.45)
        ry = body + 78
        for i, (first, second) in enumerate(KACHI_PAIRS):
            s.fill(PIXEL.path(f"{i + 1:02d}", 19, right_x, ry), "ink")
            s.fill(PAIR.path(first, size2, right_x + idx, ry), "a")
            sx = right_x + idx + PAIR.width(first, size2)
            slash(s, sx + size2 * 0.12, ry, size2 * 0.78)
            s.fill(PAIR.path(second, size2, sx + size2 * 0.44, ry), "b")
            if i < len(KACHI_PAIRS) - 1:
                s.rule(right_x, ry + size2 * 0.28, right_x + right_w, ry + size2 * 0.28, width=1, extra=' stroke-dasharray="3 6"')
            ry += row_h
        right_bottom = ry - row_h + 22
        body_end = max(left_bottom, right_bottom)
        end_y = body_end + 26
        s.rule(MARGIN, end_y, w - MARGIN, end_y, ink="ink", width=1.5)
        s.fill(PIXEL.path("8 PACKS · 281 ENTRIES · 167 PAIRS · 159 LESSONS · 2,032 PROMPTS", s.slug, MARGIN, end_y + 54, tnum=True), "ink")
        s.swatches(w - MARGIN - 196, end_y + 34)
        end_y += 54
    s.finish(end_y + (54 if not mobile else 44))
    write(directory, f"kachi-proof{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


# ---------------------------------------------------------------- screens (raster)


def pixel_font(size):
    return ImageFont.truetype(io.BytesIO(PIXEL.blob), size)


def plate_frame(canvas, box, theme, offset=5):
    """Two hairline frames, one per plate, out of register by a few pixels."""
    t = THEMES[theme]
    x0, y0, x1, y1 = box
    layer = Image.new("RGB", canvas.size, t["paper"])
    draw = ImageDraw.Draw(layer)
    draw.rectangle((x0 - offset, y0 - offset, x1 - offset, y1 - offset), outline=t["a"], width=3)
    draw.rectangle((x0 + offset, y0 + offset, x1 + offset, y1 + offset), outline=t["b"], width=3)
    blend = ImageChops.multiply if t["blend"] == "multiply" else ImageChops.screen
    paper = Image.new("RGB", canvas.size, t["paper"])
    # Composite only the frame strokes, keeping what is already on the canvas.
    mask = ImageChops.difference(layer, paper).convert("L").point(lambda v: 255 if v else 0)
    if t["blend"] == "multiply":
        mixed = blend(canvas, layer)
    else:
        mixed = blend(canvas, ImageChops.subtract(layer, paper))
    canvas.paste(mixed, mask=mask)


def crop_marks(draw, size, theme, inset=34, n=22):
    w, h = size
    ink = THEMES[theme]["rule"]
    for cx, sx in ((inset, -1), (w - inset, 1)):
        for cy, sy in ((inset, -1), (h - inset, 1)):
            draw.line((cx + sx * 6, cy, cx + sx * (6 + n), cy), fill=ink, width=1)
            draw.line((cx, cy + sy * 6, cx, cy + sy * (6 + n)), fill=ink, width=1)


def screens(directory, name, host, theme, mobile=False):
    """Unretouched captures, framed by both plates. Desktop and phone sit apart."""
    t = THEMES[theme]
    desktop = Image.open(CAPTURE / f"{name}-desktop.png").convert("RGB")
    phone = Image.open(CAPTURE / f"{name}-phone.png").convert("RGB")
    margin, top = 70, 136
    if mobile:
        W = 800
        font = pixel_font(24)
        ph_w = 440
        ph = phone.resize((ph_w, round(phone.height * ph_w / phone.width)), Image.LANCZOS)
        H = top + ph.height + 130
        canvas = Image.new("RGB", (W, H), t["paper"])
        x, y = (W - ph_w) // 2, top
        canvas.paste(ph, (x, y))
        plate_frame(canvas, (x, y, x + ph_w, y + ph.height), theme)
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 72), host.upper(), font=font, fill=t["ink"])
        draw.text((margin, y + ph.height + 44), "PHONE · 390 PX · 2026-12-22", font=font, fill=t["ink"])
    else:
        W = 1600
        font = pixel_font(24)
        gap = 64
        # Same height for both, filling the live width between the margins.
        ratio_d = desktop.width / desktop.height
        ratio_p = phone.width / phone.height
        h = round((W - 2 * margin - gap) / (ratio_d + ratio_p))
        dk = desktop.resize((round(h * ratio_d), h), Image.LANCZOS)
        ph = phone.resize((W - 2 * margin - gap - dk.width, h), Image.LANCZOS)
        H = top + h + 130
        canvas = Image.new("RGB", (W, H), t["paper"])
        canvas.paste(dk, (margin, top))
        plate_frame(canvas, (margin, top, margin + dk.width, top + h), theme)
        px = margin + dk.width + gap
        canvas.paste(ph, (px, top))
        plate_frame(canvas, (px, top, px + ph.width, top + h), theme)
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 72), host.upper(), font=font, fill=t["ink"])
        draw.text((margin, top + h + 44), "DESKTOP · 1440 PX", font=font, fill=t["ink"])
        label = "PHONE · 390 PX"
        draw.text((px, top + h + 44), label, font=font, fill=t["ink"])
        right = "UNRETOUCHED · 2026-12-22"
        draw.text((W - margin - draw.textlength(right, font=font), 72), right, font=font, fill=t["ink"])
    crop_marks(draw, canvas.size, theme)
    out = directory / f"{name}-screens{'-mobile' if mobile else ''}-{theme}.png"
    canvas.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
    return out


# ---------------------------------------------------------------- run


def challenge(directory, theme, mobile, order):
    """A strip of market data. Keep the question and answers in accessible Markdown."""
    width = 800 if mobile else 1600
    height = 374 if mobile else 336
    name = "order-book" if order else "news-tape"
    title = "Limit order" if order else "Read a headline"
    desc = ("Limit $100.50, 30 shares. Offers at $100.40 and $101." if order
            else "A six percent fall from 100 to 94, illustrated as a falling line.")
    s = Sheet(width, height, theme, title, desc)
    ink = s.t["ink"]
    paper = s.t["paper"]
    s.add(f'<rect width="{width}" height="{height}" rx="20" fill="{ink}"/>')
    s.fill(PIXEL.path("02  /  LIMIT ORDER" if order else "01  /  MARKET NEWS", 28, 46, 62), "paper")
    s.fill(LABEL.path("$100.50" if order else "-6%", 96 if mobile else 124, 40, 176 if mobile else 221), "paper")
    s.fill(PIXEL.path("30 SHARES" if order else "100  →  94", 29, 46, 224 if mobile else 283), "paper")
    start = 430 if mobile else 620
    right = width - 50
    if order:
        for i, (price, amount) in enumerate([("100.40", 10), ("101.00", 20)]):
            y = 119 + i * 87
            s.fill(LABEL.path(price, 43, start, y), "paper")
            s.fill(PIXEL.path(str(amount), 32, right, y, "end"), "paper")
            s.rule(start, y + 21, right, y + 21, "paper", 5, ' opacity=".22"')
            s.rule(start, y + 21, start + (right - start) * amount / 20, y + 21, "a" if i == 0 else "b", 12)
        s.fill(PIXEL.path("ASK / USD", 24, start, 60), "paper")
        s.fill(PIXEL.path("QTY", 24, right, 60, "end"), "paper")
    else:
        for i in range(5):
            s.rule(start, 70 + i * 44, right, 70 + i * 44, "paper", 1.5, ' opacity=".38" stroke-dasharray="6 6"')
        levels = [0, 28, 8, 58, 67, 42, 94, 130, 110, 166, 146, 176]
        path = " ".join(f"{start + (right-start)*i/(len(levels)-1):.1f},{70+y}" for i,y in enumerate(levels))
        s.add(f'<polygon points="{start},267 {path} {right},267" fill="{s.t["b"]}" opacity=".23"/>')
        s.add(f'<polyline points="{path}" stroke="{s.t["b"]}" stroke-width="10" stroke-linejoin="round" fill="none"/>')
        s.add(f'<circle cx="{right}" cy="246" r="12" fill="{paper}"/>')
    if mobile:
        s.rule(46, 293, right, 293, "paper", 1.5)
        s.fill(PIXEL.path("LIMIT / PRICE × QUANTITY" if order else "RALLY  /  SELLOFF", 28, 46, 344), "paper")
    write(directory, f"{name}{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def answer_slip(directory, theme, mobile, order):
    """A tear-off answer key. Only exposed when the matching answer is open."""
    width = 800 if mobile else 1600
    height = 312 if mobile else 230
    name = "fill-slip" if order else "word-slip"
    title = "Partial fill" if order else "Headline decoded"
    desc = ("10 shares filled at $100.40. 20 unfilled at the $100.50 limit." if order
            else "A rally sends prices up. A selloff sends prices down.")
    s = Sheet(width, height, theme, title, desc)
    split = width - (177 if mobile else 268)
    for x in range(0, width, 32):
        s.rule(x, 6, x+16, 6, "ink", 3)
        s.rule(x, height-6, x+16, height-6, "ink", 3)
    s.rule(split, 12, split, height-12, "ink", 2, ' stroke-dasharray="6 6"')
    x, y = (width+split)//2, height//2
    s.add(f'<g transform="rotate(-12 {x} {y})">')
    for r, line in [(70, 6), (60, 2)]:
        s.add(f'<circle cx="{x}" cy="{y}" r="{r}" stroke="{s.t["b"]}" stroke-width="{line}" fill="none"/>')
    s.fill(LABEL.path("02" if order else "01", 62, x, y+22, "middle"), "b")
    s.add("</g>")
    if order:
        entries = [("10 × $100.40", "$1,004"), ("20 × $101.00", "NO FILL")]
    else:
        entries = [("RALLY", "ROSE"), ("SELLOFF", "FELL")]
    for i, (label, result) in enumerate(entries):
        y = (103 if mobile else 86) + i*(133 if mobile else 95)
        start = 44 if order else 136
        size = 49 if mobile else 70
        s.fill(LABEL.path(label, size, start, y), "ink")
        s.fill(LABEL.path(result, size, split-38, y, "end"), "a" if not i else "b")
        if not order:
            s.add(f'<g transform="translate(79 {y-18}) scale(1 {1 if i else -1})">')
            s.fill("M-8 -30H8V5H32L0 34L-32 5H-8Z", "b" if i else "a")
            s.add("</g>")
    s.rule(36, height/2, split-36, height/2, "ink", 1.6)
    write(directory, f"{name}{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def render(directory):
    for theme in THEMES:
        for mobile in (False, True):
            masthead(directory, theme, mobile)
            challenge(directory, theme, mobile, False)
            challenge(directory, theme, mobile, True)
            answer_slip(directory, theme, mobile, False)
            answer_slip(directory, theme, mobile, True)
            kachi(directory, theme, mobile)
            kachi_game(directory, theme, mobile)
            screens(directory, "kachi", "kachi-duo.vercel.app", theme, mobile)
            screens(directory, "kachi-game", "kachi-game.vercel.app", theme, mobile)


def main():
    build_artwork(ROOT, OUT, render)
    summary = {p.name: p.stat().st_size for p in sorted(OUT.iterdir())}
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()

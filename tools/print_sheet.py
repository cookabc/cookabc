from lettering import PIXEL


def hexrgb(value):
    return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))


def rgbhex(rgb):
    return "#" + "".join(f"{round(c):02x}" for c in rgb)


def multiply(a, b):
    return rgbhex([x * y / 255 for x, y in zip(hexrgb(a), hexrgb(b))])


def screen(a, b):
    return rgbhex([255 - (255 - x) * (255 - y) / 255 for x, y in zip(hexrgb(a), hexrgb(b))])


THEMES = {
    "light": {"paper": "#f5f3ee", "a": "#0068b4", "b": "#f04e5e", "blend": "multiply"},
    "dark": {"paper": "#0f1114", "a": "#3f9bff", "b": "#ff5b6c", "blend": "screen"},
}
for t in THEMES.values():
    mix = multiply if t["blend"] == "multiply" else screen
    t["ab"] = mix(t["a"], t["b"])
    t["rule"] = t["ab"]
THEMES["light"]["ink"] = THEMES["light"]["ab"]
THEMES["dark"]["ink"] = "#ece6dc"
THEMES["dark"]["ab"] = "#ece6dc"
THEMES["dark"]["key"] = True
THEMES["dark"]["rule"] = "#5d5a63"


class Sheet:
    def __init__(self, width, height, theme, title, desc):
        self.w, self.h, self.t = width, height, THEMES[theme]
        self.title, self.desc = title, desc
        self.style, self.body = [], []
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
        w, h, i, n = self.w, self.h, inset, length
        for cx, sx in ((i, -1), (w - i, 1)):
            for cy, sy in ((i, -1), (h - i, 1)):
                self.rule(cx + sx * 6, cy, cx + sx * (6 + n), cy, width=1)
                self.rule(cx, cy + sy * 6, cx, cy + sy * (6 + n), width=1)

    def target(self, x, y, r=11):
        for ink, dx, dy in (("a", -1.2, -0.8), ("b", 1.2, 0.8)):
            stroke = f'stroke="{self.t[ink]}" stroke-width="1.4" fill="none"'
            self.add(
                f'<g style="mix-blend-mode:{self.t["blend"]}">'
                f'<circle cx="{x + dx:.1f}" cy="{y + dy:.1f}" r="{r}" {stroke}/>'
                f'<path d="M{x + dx - r - 7:.1f} {y + dy:.1f}h{2 * r + 14}M{x + dx:.1f} {y + dy - r - 7:.1f}v{2 * r + 14}" {stroke}/></g>'
            )

    def swatches(self, x, y, size=18, gap=6, labels=True):
        for i, ink in enumerate(("a", "b", "ab")):
            sx = x + i * (size + gap + (34 if labels else 0))
            self.add(f'<rect x="{sx}" y="{y}" width="{size}" height="{size}" fill="{self.t[ink]}"/>')
            if labels:
                self.fill(PIXEL.path(("A", "B", "A+B")[i], 12, sx + size + 6, y + size - 4), "ink")

    def finish(self, bottom):
        self.h = round(bottom)
        self.crops()

    def paper_grain(self):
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
                if fx > 0.34 and fy > (0.95 - fx * 0.85):
                    rad = 1.6 * min(1.0, (fx - 0.32) * 1.4)
                    if rad >= 0.5:
                        dots_a.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.2f}"/>')
                if fx < 0.62 and fy < (0.18 + fx * 0.72):
                    rad = 1.5 * min(1.0, (0.66 - fx) * 1.4)
                    if rad >= 0.5:
                        dots_b.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.2f}"/>')
        if dots_a:
            self.add(f'<g fill="{self.t["a"]}" opacity="0.22">{"".join(dots_a)}</g>')
        if dots_b:
            self.add(f'<g fill="{self.t["b"]}" opacity="0.22">{"".join(dots_b)}</g>')
        self.rule(x, y + h * 0.5, x + w, y + h * 0.5, ink="rule", width=1, extra=' stroke-dasharray="2 6" opacity="0.55"')
        stroke_w = 5 if not mobile else 4.5
        self.trend(x, y, w, h, up=True, ink="a", width=stroke_w)
        self.trend(x, y, w, h, up=False, ink="b", width=stroke_w)
        kx, ky = x + w * 0.27, y + h * 0.5
        self.target(kx, ky, r=9)
        lbl_size = 18 if not mobile else 20
        self.fill(PIXEL.path("BUYERS UP", lbl_size, x + w - 28, y + 6, "end"), "a")
        self.fill(PIXEL.path("SELLERS DOWN", lbl_size, x + w - 28, y + h + 8, "end"), "b")

    def press_ruler(self, x1, x2, y):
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

import math
from copy import copy


def spot(sheet, x, y, radius, ink, *, outline=0):
    stroke = f' stroke="{sheet.t["ink"]}" stroke-width="{outline}"' if outline else ""
    sheet.add(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{sheet.t[ink]}"{stroke}/>')


def brush(sheet, path, colour="ink", width=6):
    sheet.add(f'<path d="{path}" stroke="{sheet.t[colour]}" stroke-width="{width}" fill="none"/>')


def badge(sheet, x, y, radius, colour):
    sheet.add(f'<g transform="translate({x} {y}) scale({radius / 24:.3f})">')
    sheet.fill("M0 -24Q3 -3 24 0Q3 3 0 24Q-3 3 -24 0Q-3 -3 0 -24Z", colour)
    sheet.add("</g>")


def owl(s):
    s.fill("M19 178 Q-3 131 17 83 L-7 9 Q32 30 74 23 C113 -5 173 -3 213 22 L282 4 L258 85 Q279 138 258 189 Q281 203 287 267 L259 304 L230 281 L39 305 Q-17 278 -8 235 Q-2 198 19 178Z", "ink")
    s.fill("M36 69 L11 27 Q89 51 136 28 Q176 15 207 33 L261 20 L233 65 L250 145 Q249 213 143 232 Q35 222 21 155Z", "b")
    s.fill("M12 31 Q114 36 136 87 Q167 40 259 22 Q224 65 204 133 L127 188Z", "ink")
    for x in (76, 196):
        spot(s, x, 123, 65, "paper", outline=8)
        spot(s, x-5, 123, 39, "a", outline=6)
        spot(s, x-11, 125, 28, "ink")
        spot(s, x-19, 112, 10, "paper")
        spot(s, x-3, 133, 5, "paper")
    s.fill("M111 163 L136 141 L160 162 L136 198Z", "b", ' stroke="' + s.t["ink"] + '" stroke-width="7"')
    s.fill("M26 190 Q137 262 250 178 L232 242 Q201 300 94 291 Q42 271 26 190Z", "paper")
    s.fill("M80 204 L138 227 L198 202 L193 251 L139 235 L94 251Z", "a")
    spot(s, 138, 231, 15, "b", outline=5)
    for x in (53, 102, 176, 219):
        brush(s, f"M{x} 266q9 16 19 -1", "b", 5)
    s.fill("M-8 33 L123 -39 L282 13 L143 65Z", "a", f' stroke="{s.t["ink"]}" stroke-width="8"')
    brush(s, "M134 -4 L236 -6 L264 22 L278 86", "ink", 10)
    brush(s, "M134 -4 L236 -6 L264 22 L278 86", "paper", 4)
    spot(s, 134, -4, 11, "paper", outline=5)
    s.fill("M264 114 L271 78 Q277 66 285 76 L304 108Z", "b", f' stroke="{s.t["ink"]}" stroke-width="6"')


def hedgehog(s):
    ridge = []
    for j in range(25):
        a = math.radians(166 + j * 209 / 24)
        r = 174 if j % 2 == 0 else 129
        ridge.append(f"{150 + math.cos(a) * r:.1f} {154 + math.sin(a) * r:.1f}")
    shape = "M" + "L".join(ridge) + "Q315 289 149 290Q-20 286 -19 196Z"
    s.fill(shape, "a", f' stroke="{s.t["ink"]}" stroke-width="10"')
    for x in (55, 245):
        spot(s, x, 108, 31, "paper", outline=9)
        spot(s, x, 108, 15, "b")
    s.fill("M32 175 C31 99 98 57 150 97 C208 53 267 108 267 174 C271 222 221 263 149 261 C78 263 25 217 32 175Z", "paper", f' stroke="{s.t["ink"]}" stroke-width="9"')
    for x in (99, 201):
        spot(s, x, 147, 14, "ink")
        spot(s, x+4, 142, 4.5, "paper")
    for x in (71, 229):
        s.add(f'<ellipse cx="{x}" cy="181" rx="23" ry="11" fill="{s.t["b"]}"/>')
    s.add(f'<ellipse cx="150" cy="168" rx="20" ry="13" fill="{s.t["ink"]}"/>')
    brush(s, "M150 173V182 M125 184 Q135 201 150 182 Q162 199 176 184", width=6)
    brush(s, "M47 64L34 48 M88 38L83 19 M141 44L143 9 M211 45L224 21 M255 61L277 39", "paper", 6)


def newspaper(s, font):
    s.add('<g transform="translate(40 260) rotate(-8 155 55)">')
    edge = f' stroke="{s.t["ink"]}" stroke-width="8"'
    s.fill("M0 0 L156 15 L320 2 L296 144 L156 158 L28 143Z", "paper", edge)
    s.rule(156, 15, 156, 151, "ink", 6)
    s.fill(font.path("MARKETS", 25, 22, 39), "ink")
    for j, w in enumerate((95, 78, 92, 61)):
        s.rule(29+j*2, 56+16*j, 29+w, 56+16*j, "a", 7)
    brush(s, "M178 97 L201 67 L220 83 L253 42 L278 26 M251 25L279 25L279 54", "b", 10)
    s.rule(177, 121, 276, 121, "ink", 6)
    for x in (16, 299):
        spot(s, x, 79, 24, "paper", outline=7)
        s.rule(x-6, 62, x-6, 73, "ink", 4)
        s.rule(x+6, 62, x+6, 73, "ink", 4)
    s.add('</g>')


def exchange(s, font, x, y, scale):
    s.add(f'<g transform="translate({x} {y}) scale({scale})" stroke-linecap="round" stroke-linejoin="round">')
    s.add(f'<defs><pattern id="halftone" width="13" height="13" patternUnits="userSpaceOnUse" patternTransform="rotate(25)"><circle cx="5" cy="5" r="3" fill="{s.t["b"]}"/></pattern></defs>')
    s.add('<ellipse cx="350" cy="185" rx="298" ry="194" fill="url(#halftone)" opacity=".58"/>')
    for px, py, r, ink in [(52, 71, 25, "b"), (281, 0, 29, "a"), (659, 135, 31, "a"), (602, 27, 14, "b"), (15, 136, 12, "a")]:
        badge(s, px, py, r, ink)
    if s.t.get("key"):
        s = copy(s)
        s.t = {**s.t, "ink": s.t["paper"], "paper": s.t["ink"]}
        s.add(f'<path d="M12 232L61 169L58 133L98 133L91 84L129 98L153 51L182 82L202 20L231 82L282 55L272 99L323 91L313 117L357 101L356 74L369 52L346 -5L480 -37L651 38L651 158L627 160L607 198L655 217L699 407L49 407Z" fill="{s.t["paper"]}"/>')
    s.add('<g transform="translate(345 5) rotate(8 140 135)">')
    owl(s)
    s.add("</g>")
    s.add('<g transform="translate(36 51) rotate(-6 144 126)">')
    hedgehog(s)
    s.add("</g>")
    s.fill("M342 284Q465 248 636 227L681 407H329Z", "ink")
    for x in range(381, 636, 45):
        h = 304 + 25 * math.sin(x * 0.04)
        s.rule(x, h - 34, x, h + 62, "paper", 5)
        s.rule(x, h - 9, x, h + 27, "b" if x % 2 else "a", 21)
    newspaper(s, font)
    s.add('<g transform="translate(348 318) rotate(9)">')
    spot(s, 6, 7, 63, "ink")
    spot(s, 0, 0, 63, "b", outline=8)
    spot(s, 0, 0, 50, "paper", outline=5)
    s.fill(font.path("K", 85, 0, 31, "middle"), "ink")
    s.add("</g></g>")

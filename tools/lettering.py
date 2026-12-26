import io
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "tools" / "fonts"
PIXEL_FONT = ROOT / "assets" / "ark-pixel-12px-proportional-latin.woff2"


@lru_cache(maxsize=8)
def _face(path):
    font = TTFont(path)
    font.flavor = None
    data = io.BytesIO()
    font.save(data)
    return hb.Face(data.getvalue()), data.getvalue()


class Type:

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

    @lru_cache(maxsize=1024)
    def _shape(self, text, tnum=False):
        missing = [c for c in text if ord(c) not in self.cmap and not c.isspace()]
        if missing:
            raise SystemExit(f"glyphs missing for {missing!r} in {text!r}")
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        features = {"tnum": True} if tnum and self.has_tnum else None
        hb.shape(self.font, buf, features)
        return tuple(buf.glyph_infos), tuple(buf.glyph_positions)

    def width(self, text, size, tnum=False):
        _, pos = self._shape(text, tnum=tnum)
        adv = sum(p.x_advance for p in pos) + self.tracking * self.upem * len(pos)
        return adv * size / self.upem

    @lru_cache(maxsize=1024)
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

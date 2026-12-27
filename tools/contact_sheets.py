import io
import json
import shutil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from lettering import PIXEL
from print_sheet import THEMES

LAYOUT = json.loads(Path(__file__).with_name("capture-layout.json").read_text())
SITES = LAYOUT["sites"]
TOP, BOTTOM, MARGIN, GAP = 136, 130, 70, 64
WIDE, NARROW, PHONE = 1600, 800, 440


def capture_size(kind):
    viewport = LAYOUT[kind]
    scale = LAYOUT["deviceScaleFactor"]
    return viewport["width"] * scale, viewport["height"] * scale


def dimensions(mobile):
    wide, tall = capture_size("desktop")
    w, h = capture_size("phone")
    if mobile:
        return NARROW, TOP + round(h * PHONE / w) + BOTTOM
    height = round((WIDE - 2 * MARGIN - GAP) / (wide / tall + w / h))
    return WIDE, TOP + height + BOTTOM


def require_size(image, expected):
    if image.format != "PNG" or image.size != expected:
        raise ValueError(f"{Path(image.filename).name}: expected a PNG of size {expected}")
    image.load()


def pixel_font(size):
    return ImageFont.truetype(io.BytesIO(PIXEL.blob), size)


def plate_frame(canvas, box, theme, offset=5):
    t = THEMES[theme]
    x0, y0, x1, y1 = box
    layer = Image.new("RGB", canvas.size, t["paper"])
    draw = ImageDraw.Draw(layer)
    draw.rectangle((x0 - offset, y0 - offset, x1 - offset, y1 - offset), outline=t["a"], width=3)
    draw.rectangle((x0 + offset, y0 + offset, x1 + offset, y1 + offset), outline=t["b"], width=3)
    blend = ImageChops.multiply if t["blend"] == "multiply" else ImageChops.screen
    paper = Image.new("RGB", canvas.size, t["paper"])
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


def filename(name, theme, mobile):
    return f"{name}-screens{'-mobile' if mobile else ''}-{theme}.png"


def reuse_frames(source, directory):
    for name in SITES:
        for theme in THEMES:
            for mobile in (False, True):
                target = filename(name, theme, mobile)
                original = source / target
                if original.is_symlink():
                    raise ValueError(f"Linked capture: {target}")
                with Image.open(original) as image:
                    require_size(image, dimensions(mobile))
                shutil.copyfile(original, directory / target)


def resized(desktop, phone):
    height = dimensions(False)[1] - TOP - BOTTOM
    width = round(height * (desktop.width / desktop.height))
    return (
        desktop.resize((width, height), Image.LANCZOS),
        phone.resize((WIDE - 2 * MARGIN - GAP - width, height), Image.LANCZOS),
        phone.resize((PHONE, dimensions(True)[1] - TOP - BOTTOM), Image.LANCZOS),
    )


def render_frames(source, directory):
    for name in SITES:
        with Image.open(source / f"{name}-desktop.png") as desktop, Image.open(source / f"{name}-phone.png") as phone:
            require_size(desktop, capture_size("desktop"))
            require_size(phone, capture_size("phone"))
            desk, pair, mobile = resized(desktop.convert("RGB"), phone.convert("RGB"))
        for theme in THEMES:
            frame(directory, name, theme, None, mobile)
            frame(directory, name, theme, desk, pair)


def frame(directory, name, theme, dk, ph):
    host = SITES[name]
    top, margin, gap = TOP, MARGIN, GAP
    t = THEMES[theme]
    mobile = dk is None
    W, H = dimensions(mobile)
    font = pixel_font(24)
    if mobile:
        ph_w = ph.width
        canvas = Image.new("RGB", (W, H), t["paper"])
        x, y = (W - ph_w) // 2, top
        canvas.paste(ph, (x, y))
        plate_frame(canvas, (x, y, x + ph_w, y + ph.height), theme)
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 72), host.upper(), font=font, fill=t["ink"])
        draw.text((margin, y + ph.height + 44), f"PHONE · {LAYOUT['phone']['width']} PX", font=font, fill=t["ink"])
    else:
        h = dk.height
        canvas = Image.new("RGB", (W, H), t["paper"])
        canvas.paste(dk, (margin, top))
        plate_frame(canvas, (margin, top, margin + dk.width, top + h), theme)
        px = margin + dk.width + gap
        canvas.paste(ph, (px, top))
        plate_frame(canvas, (px, top, px + ph.width, top + h), theme)
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 72), host.upper(), font=font, fill=t["ink"])
        draw.text((margin, top + h + 44), f"DESKTOP · {LAYOUT['desktop']['width']} PX", font=font, fill=t["ink"])
        label = f"PHONE · {LAYOUT['phone']['width']} PX"
        draw.text((px, top + h + 44), label, font=font, fill=t["ink"])
        right = "CLASSIC + PRESS DASH" if name == "kachi" else "TRADING STREET"
        draw.text((W - margin - draw.textlength(right, font=font), 72), right, font=font, fill=t["ink"])
    crop_marks(draw, canvas.size, theme)
    out = directory / filename(name, theme, mobile)
    canvas.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
    return out

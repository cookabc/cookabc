#!/usr/bin/env python3

import argparse
import json

from contact_sheets import render_frames, reuse_frames
from inventory import ENGLISH, FIRST_LINE, SECOND_LINE
from lettering import DISPLAY, LABEL, PAIR, PIXEL, ROOT, TEXT
from print_sheet import Sheet, THEMES
from publish import build_artwork, restore_artwork
from street import BOOK, money

OUT = ROOT / "assets" / "proof-20261222"
CAPTURE = ROOT / ".capture"


def write(directory, name, markup):
    (directory / name).write_text(markup, encoding="utf-8")


MOTION = (
    ".plate{animation:register 2s cubic-bezier(.16,1,.3,1) .22s both}"
    ".plate-b{animation-name:register-b}"
    "@keyframes register{from{transform:translate(-5px,-2px) rotate(-.15deg)}to{transform:translate(0,0) rotate(0)}}"
    "@keyframes register-b{from{transform:translate(5px,2px) rotate(.15deg)}to{transform:translate(0,0) rotate(0)}}"
    "@media (prefers-reduced-motion:reduce){.plate,.plate-b{animation:none}}"
)

MARGIN = 70


def slug(s, left, right=None, right_ink="ink"):
    s.fill(PIXEL.path(left, s.slug, MARGIN, 92), "ink")
    if right:
        s.fill(PIXEL.path(right, s.slug, s.w - MARGIN, 92, "end"), right_ink)
    s.rule(MARGIN, 114, s.w - MARGIN, 114, width=1)
    return 114


def two_plates(s, d, offset=3, animate=False):
    for ink, cls, sign in (("a", "plate", -1), ("b", "plate plate-b", 1)):
        inner = f'<path d="{d}" fill="{s.t[ink]}" transform="translate({sign * offset} {sign * offset * 0.6:.1f})"/>'
        if animate:
            inner = f'<g class="{cls}">{inner}</g>'
        s.add(f'<g style="mix-blend-mode:{s.t["blend"]}">{inner}</g>')
    if s.t.get("key"):
        s.add(f'<path d="{d}" fill="{s.t["ab"]}"/>')


def colophon(s, y, items, mobile=False):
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


def masthead(directory, theme, mobile=False):
    from mascots import exchange

    w, h = (800, 735) if mobile else (1600, 543)
    s = Sheet(w, h, theme, "cookabc — learn finance by doing",
              "A hedgehog reads the markets and an owl checks the trading board.")
    s.style.append(MOTION)
    margin = 48 if mobile else 65
    s.fill(PIXEL.path("MARKET NOTES   /   01 + 02", 26, margin, 57), "ink")
    s.swatches((w if mobile else 920) - margin - 88, 31, 23, 8, labels=False)
    s.rule(margin, 78, (w if mobile else 920) - margin, 78, "ink", 2)
    size = (w - 2 * margin if mobile else 802) / DISPLAY.width("cookabc", 1)
    baseline = 270 if mobile else 314
    two_plates(s, DISPLAY.path("cookabc", size, margin-4, baseline), offset=4, animate=True)
    if mobile:
        exchange(s, LABEL, 94, 330, .90)
    else:
        s.fill(LABEL.path("LEARN FINANCE BY DOING.", 58, margin, 402), "ink")
        exchange(s, LABEL, 881, 75, 1)
    h0 = h - (96 if mobile else 78)
    s.fill(f"M0 {h0}H{w}V{h}H0Z", "ink")
    s.fill(PIXEL.path("读懂涨跌 · 试下第一单", 34 if mobile else 29, margin, h-36), "paper")
    s.fill(PIXEL.path("01 + 02" if mobile else "KACHI    +    TRADING STREET", 28, w-margin, h-36, "end"), "paper")
    for x in range(20, w, 40):
        s.add(f'<circle cx="{x}" cy="{h}" r="8" fill="{s.t["paper"]}"/>')
    write(directory, f"masthead{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def weekly_pass(directory, theme, mobile):
    from weekly import ISSUES

    w, h = (800, 176) if mobile else (1600, 164)
    s = Sheet(w, h, theme, "Kachi Weekly", "每周一题 · Open this week’s headline")
    s.rule(0, 3, w, 3, "ink", 6)
    s.rule(0, h-3, w, h-3, "ink", 6)
    s.add(f'<g transform="translate({28 if mobile else 46} {37 if mobile else 31}) rotate(-6 52 50)">')
    s.fill("M0 0H106V106H0Z", "a")
    s.fill("M6 28H100V100H6Z", "paper")
    for x in (22, 76):
        s.fill(f"M{x} -12h8v28h-8Z", "ink")
    s.fill(LABEL.path("MON", 43, 53, 80, "middle"), "ink")
    s.add("</g>")
    x = 164 if mobile else 192
    two_plates(s, DISPLAY.path("KACHI WEEKLY", 76 if mobile else 92, x, 82 if mobile else 114), offset=2)
    if mobile:
        s.fill(PIXEL.path("本周题   /   每周一更新", 34, x, 136), "ink")
    else:
        s.fill(PIXEL.path("每周一题", 46, 946, 75), "ink")
        s.fill(LABEL.path(f"{len(ISSUES)} PAIRS    /    NEW ON MONDAY", 32, 946, 122), "a")
    stop = w-148
    s.rule(stop, 7, stop, h-7, "ink", 3, ' stroke-dasharray="9 9"')
    s.add(f'<g transform="translate({w-73} {h//2})">')
    s.add(f'<circle r="52" fill="{s.t["b"]}"/>')
    s.fill("M-33 -7H9L-6 -22L4 -32L36 0L4 32L-6 22L9 7H-33Z", "paper" if theme == "dark" else "ink")
    s.add("</g>")
    write(directory, f"weekly{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def entry_pass(directory, theme, mobile, order):
    w, h = (590, 283) if mobile else (800, 170)
    name = "order-pass" if order else "headline-pass"
    label, number = ("LIMIT ORDER", "02") if order else ("MARKET NEWS", "01")
    text = "试下限价单" if order else "读一条新闻"
    s = Sheet(w, h, theme, label, text)
    tone = "b" if order else "a"
    stub = 133 if mobile else 150
    middle = h / 2
    s.fill(f"M0 0H{stub}V{h}H0Z", tone)
    s.rule(stub, 0, stub, h, "ink", 3, ' stroke-dasharray="10 7"')
    s.fill(DISPLAY.path(number, 112, stub/2, middle+40, "middle"), "paper" if not order or theme == "dark" else "ink")
    x = stub+32
    if mobile:
        s.fill(LABEL.path(label, 54, x, 96), "ink")
        s.fill(PIXEL.path(text, 52, x, 208), "ink")
    else:
        s.fill(LABEL.path(label, 54, x, 79), "ink")
        s.fill(PIXEL.path(text, 32, x, 132), "ink")
    cx, cy = (w-70, 188) if mobile else (w-85, middle)
    s.add(f'<g transform="translate({cx} {cy})">')
    s.fill("M-43 -8H14L-6 -28L6 -40L46 0L6 40L-6 28L14 8H-43Z", "ink")
    s.add('</g>')
    for corner in (0,h):
        s.add(f'<circle cx="{stub}" cy="{corner}" r="12" fill="{s.t["ink"]}"/>')
    write(directory, f"{name}{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


KACHI_GAME_STOPS = [
    ("1", "ALLOCATION", "分配资金", "Broad ETF · single stock · cash"),
    ("2", "LIMIT ORDERS", "限价下单", "Limit · market · wait"),
    ("3", "EARNINGS", "财报估值", "Profit, EPS and P/E"),
    ("4", "OPTION EXPIRY", "期权到期", "Call option and break-even"),
    ("5", "LEVERAGE", "杠杆压力", "Margin, liquidation line and the coaster"),
    ("6", "WALLET SAFETY", "钱包安全", "Six stamps and the risk line"),
]


def route_node(s, x, y, label, r=21):
    s.add(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="{s.t["paper"]}" '
        f'stroke="{s.t["a"]}" stroke-width="2.6"/>'
    )
    s.fill(PIXEL.path(label, r * 1.05, x, y + r * 0.38, "middle"), "a")


def register_stamp(s, x, y, n, r=18):
    for ink, dx, dy in (("a", -1.1, -0.7), ("b", 1.1, 0.7)):
        s.add(
            f'<circle cx="{x + dx:.1f}" cy="{y + dy:.1f}" r="{r}" fill="none" '
            f'stroke="{s.t[ink]}" stroke-width="1.7" style="mix-blend-mode:{s.t["blend"]}"/>'
        )
    s.fill(PIXEL.path(str(n), r * 0.95, x, y + r * 0.36, "middle"), "ink")


def coaster(s, x, y, w, h, risk_y, label=True):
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
        cx0 = inner + 342
        coaster(s, cx0, box_top + 76, box_w - 382, 78, box_top + 130)
        for i in range(6):
            register_stamp(s, cx0 + 18 + i * 46, box_top + 250, i + 1, r=16)
        body_end = box_top + 294
    else:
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
    s.add(
        f'<path d="M{x:.1f} {base + size * 0.04:.1f}L{x + size * 0.2:.1f} {base - size * 0.66:.1f}" '
        f'stroke="{s.t["b"]}" stroke-width="{size * 0.085:.1f}" stroke-linecap="round" '
        f'style="mix-blend-mode:{s.t["blend"]}"/>'
    )


def fit_pair_size(pairs, width, start, index_gap=0):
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
        + ". " + ENGLISH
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
        s.fill(PIXEL.path(FIRST_LINE, s.slug, MARGIN, end_y + 54, tnum=True), "ink")
        s.fill(PIXEL.path(SECOND_LINE, s.slug, MARGIN, end_y + 96, tnum=True), "ink")
        end_y += 96
    else:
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
        s.fill(PIXEL.path(FIRST_LINE + " · " + SECOND_LINE, s.slug, MARGIN, end_y + 54, tnum=True), "ink")
        s.swatches(w - MARGIN - 196, end_y + 34)
        end_y += 54
    s.finish(end_y + (54 if not mobile else 44))
    write(directory, f"kachi-proof{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def challenge(directory, theme, mobile, order):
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


def close_ticket(directory, theme, mobile, ticket):
    width, height = (820, 344) if mobile else (1600, 206)
    score = f"{ticket['points']} / {ticket['maxPoints']}"
    columns = [
        ("FILLED", str(ticket["filled"])),
        ("SPENT", money(ticket["spent"])),
        ("CASH AT CLOSE", money(ticket["cash"])),
        ("POINTS", score),
    ]
    s = Sheet(width, height, theme, ticket["id"], " · ".join(f"{name} {value}" for name, value in columns))
    tone = "a" if ticket["points"] == ticket["maxPoints"] else "b"
    s.rule(0, 6, width, 6, "ink", 5, ' stroke-dasharray="16 14"')
    s.rule(0, height-6, width, height-6, "ink", 5, ' stroke-dasharray="16 14"')
    if mobile:
        s.rule(398, 25, 398, height-25, "ink", 3)
        s.rule(32, 172, width-32, 172, "ink", 2)
    for i, (name, value) in enumerate(columns):
        x = 56 + (i % 2)*390 if mobile else [48, 335, 770, 1280][i]
        y = 66 + 151*(i//2) if mobile else 66
        if i and not mobile:
            s.rule(x-48, 34, x-48, height-34, "ink", 2)
        s.fill(LABEL.path(name, 35, x, y), "ink")
        s.fill(DISPLAY.path(value, 78 if mobile else 94, x, y+(73 if mobile else 91)), tone if i > 1 else "ink")
        if i == 0:
            for j in range(3):
                ink = tone if ticket["filled"] > j*10 else "rule"
                path = f"M{x+114+j*43} {y+19}h34v45h-34Z"
                if ticket["filled"] > j*10:
                    s.fill(path, ink)
                else:
                    s.add(f'<path d="{path}" stroke="{s.t[ink]}" stroke-width="2" fill="none"/>')
    write(directory, f"{ticket['id']}-close{'-mobile' if mobile else ''}-{theme}.svg", s.svg())


def render_vectors(directory):
    for theme in THEMES:
        for mobile in (False, True):
            masthead(directory, theme, mobile)
            weekly_pass(directory, theme, mobile)
            for order in (False, True):
                entry_pass(directory, theme, mobile, order)
            challenge(directory, theme, mobile, False)
            challenge(directory, theme, mobile, True)
            answer_slip(directory, theme, mobile, False)
            answer_slip(directory, theme, mobile, True)
            for ticket in BOOK["orders"]:
                close_ticket(directory, theme, mobile, ticket)
            kachi(directory, theme, mobile)
            kachi_game(directory, theme, mobile)


def render(directory, vectors_only=False):
    render_vectors(directory)
    if vectors_only:
        reuse_frames(OUT, directory)
    else:
        render_frames(CAPTURE, directory)


def main():
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--vectors", action="store_true", help="Rebuild vectors and reuse published contact sheets")
    mode.add_argument("--recover", action="store_true", help="Recover a missing release after checking the previous copy")
    options = cli.parse_args()
    if options.recover:
        changed = restore_artwork(ROOT, OUT)
    else:
        changed = build_artwork(ROOT, OUT, lambda directory: render(directory, options.vectors))
    summary = {p.name: p.stat().st_size for p in sorted(OUT.iterdir())}
    print(json.dumps({"changed": changed, "files": summary}, indent=1))


if __name__ == "__main__":
    main()

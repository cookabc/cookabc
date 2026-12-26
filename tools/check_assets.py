#!/usr/bin/env python3
"""Check published profile assets and SVG timelines without third-party packages."""

import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


def check_file(path):
    try:
        tree = ET.parse(path)
    except (ET.ParseError, OSError) as error:
        return [f"{path.name}: {error}"]
    errors = []
    for element in tree.iter():
        if element.tag in {SVG + "script", SVG + "foreignObject"}:
            errors.append(f"{path.name}: executable SVG content is not allowed")
        if any(name.lower().startswith("on") for name in element.attrib):
            errors.append(f"{path.name}: event handlers are not allowed")
        if element.tag not in {SVG + "animate", SVG + "animateTransform"}:
            continue
        values, times = element.get("values"), element.get("keyTimes")
        if values is None or times is None:
            errors.append(f"{path.name}: animation missing values or keyTimes")
            continue
        try:
            points = [float(value) for value in times.split(";")]
        except ValueError:
            errors.append(f"{path.name}: non-numeric keyTimes")
            continue
        if len(values.split(";")) != len(points) or len(points) < 2:
            errors.append(f"{path.name}: values and keyTimes need matching sequences")
        if not points or not all(math.isfinite(point) for point in points):
            errors.append(f"{path.name}: non-finite keyTimes")
        elif (
            points[0] != 0
            or points[-1] != 1
            or any(not 0 <= point <= 1 for point in points)
            or any(b <= a for a, b in zip(points, points[1:]))
        ):
            errors.append(f"{path.name}: keyTimes must increase from 0 to 1")
    return errors


def valid_png(path):
    # Verify every chunk, including the tail. A truncated file can still have
    # the right dimensions and signature.
    data = memoryview(path.read_bytes())
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos, pixels = 8, False
    while pos + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + length
        if end + 4 > len(data) or zlib.crc32(data[pos + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            return False
        if pos == 8 and (kind != b"IHDR" or length != 13 or not all(struct.unpack_from(">II", data, pos + 8))):
            return False
        if kind == b"IDAT" and length:
            pixels = True
        if kind == b"IEND":
            return pixels and length == 0 and end + 4 == len(data)
        pos = end + 4
    return False


MEDIA = [
    "(max-width: 600px) and (prefers-color-scheme: dark)",
    "(max-width: 600px)",
    "(prefers-color-scheme: dark)",
    "fallback",
]


class ProfileMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets, self.links, self.anchors, self.errors = [], [], set(), []
        self.pictures = []
        self.current = None
        self.href = None

    def handle_endtag(self, tag):
        if tag == "a":
            self.href = None
        if tag != "picture":
            return
        rows, self.current = self.current, None
        if not rows or [media for media, _ in rows] != MEDIA:
            self.errors.append("Expected three ordered media variants and an image fallback")
            return
        fallback = rows[-1][1]
        stem, sep, ext = fallback.rpartition("-light.")
        expected = [f"{stem}-{variant}.{ext}" for variant in ("mobile-dark", "mobile-light", "dark", "light")]
        if not sep or [src for _, src in rows] != expected:
            self.errors.append(f"Incorrect responsive artwork for {fallback}")
        self.pictures.append((self.href, rows))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "picture":
            if self.current is not None:
                self.errors.append("Nested picture")
            self.current = []
        if tag == "a":
            self.href = attrs.get("href")
        if tag in {"script", "iframe", "form"}:
            self.errors.append(f"<{tag}> is not supported in a GitHub profile")
        if attrs.get("id") or attrs.get("name"):
            self.anchors.add(attrs.get("id") or attrs["name"])
        if tag == "img":
            if not (attrs.get("alt") or "").strip():
                self.errors.append("Profile image needs descriptive alt text")
            src = attrs.get("src") or ""
            if src:
                self.assets.append(src)
            else:
                self.errors.append("Missing image src")
            if self.current is not None:
                self.current.append(("fallback", src))
        if tag == "source":
            srcset = attrs.get("srcset") or ""
            for value in srcset.split(","):
                parts = value.split()
                if parts:
                    self.assets.append(parts[0])
                else:
                    self.errors.append("Empty srcset candidate")
            if self.current is not None:
                self.current.append((attrs.get("media"), srcset))
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])


def profile_contract(path):
    text = path.read_text(encoding="utf-8")
    parser = ProfileMarkup()
    parser.feed(text)
    parser.close()
    if parser.current is not None:
        parser.errors.append("Unclosed picture")
    parser.links.extend(re.findall(r"(?<!!)\[[^\]]+\]\(([^\s)]+)\)", text))
    parser.assets.extend(re.findall(r"!\[[^\]]*\]\(([^\s)]+)\)", text))
    errors = list(parser.errors)
    for value in parser.assets + parser.links:
        url = urlsplit(value)
        if url.netloc and not url.scheme:
            errors.append(f"Missing explicit scheme: {value}")
            continue
        if url.scheme:
            if url.scheme not in {"https", "mailto"}:
                errors.append(f"Unsupported link scheme: {value}")
            continue
        target = (path.parent / unquote(url.path)).resolve()
        if url.path and (
            not target.is_relative_to(path.parent.resolve()) or not target.is_file()
        ):
            errors.append(f"Missing or external local reference: {value}")
        if not url.path and url.fragment and url.fragment not in parser.anchors:
            errors.append(f"Missing explicit profile anchor: {value}")
    local_assets = {
        (path.parent / unquote(urlsplit(value).path)).resolve()
        for value in parser.assets
        if not urlsplit(value).scheme and not urlsplit(value).netloc
    }
    return errors, parser, local_assets


def check(root=None):
    root = Path(root) if root is not None else ROOT
    errors, contracts = [], []
    for name in ["README.md", "README.zh-CN.md"]:
        result, parser, assets = profile_contract(root / name)
        errors.extend(f"{name}: {error}" for error in result)
        contracts.append((parser, assets))
    if contracts[0][0].pictures != contracts[1][0].pictures:
        errors.append("Bilingual picture order or click destinations differ")
    if contracts[0][1] != contracts[1][1]:
        errors.append("English and Chinese profiles must use the same artwork")
    if set(contracts[0][0].links) - {"README.zh-CN.md"} != set(
        contracts[1][0].links
    ) - {"README.md"}:
        errors.append("English and Chinese profile destinations have drifted")
    for path in sorted((root / "assets").rglob("*.svg")):
        errors.extend(check_file(path))
    for path in sorted(contracts[0][1] | contracts[1][1]):
        if path.is_relative_to(root.resolve()) and path.suffix == ".png" and path.is_file() and not valid_png(path):
            errors.append(f"Invalid PNG structure or checksum: {path.name}")
    return errors, len(contracts[0][1])


if __name__ == "__main__":
    issues, count = check()
    if issues:
        print("\n".join(issues), file=sys.stderr)
        raise SystemExit(1)
    print(f"PASS: {count} referenced images, bilingual links and SVG timelines")

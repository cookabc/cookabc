import ast
import functools
import importlib
import re
from pathlib import Path

from tree_sitter import Language, Parser

LANGUAGES = {
    **dict.fromkeys("js cjs mjs jsx".split(), "javascript"),
    **dict.fromkeys("ts cts mts".split(), "typescript"),
    "tsx": "tsx", "py": "python", "css": "css", "html": "html", "htm": "html", "svg": "html",
    "sh": "bash", "bash": "bash", "yaml": "yaml", "yml": "yaml",
    "service": "config", "conf": "config", "example": "config",
    "env": "config", "dockerfile": "config", "editorconfig": "config", "gitattributes": "config", "gitignore": "config",
}


@functools.cache
def parser(name):
    package = "typescript" if name == "tsx" else name
    make = "language_" + name if package == "typescript" else "language"
    module = importlib.import_module("tree_sitter_" + package)
    return Parser(Language(getattr(module, make)()))


def walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.named_children))


def comments(data, lang, base=0):
    if lang == "html" and not any(token in data.lower() for token in (b"<!--", b"<script", b"<style")):
        return
    if lang == "config":
        for m in re.finditer(rb"(?m)(?:^|(?<=[ \t]))#[^\n]*", data):
            yield base + m.start(), base + m.end()
        return
    root = parser(lang).parse(data).root_node
    for node in walk(root):
        if lang == "javascript" and node.type == "template_string" and node.text.startswith((b"`(async () => {", b"`(() => {")):
            yield from comments(node.text[1:-1], lang, base + node.start_byte + 1)
        if lang == "bash" and node.type == "raw_string" and b"\n" in node.text and node.parent.type == "command" and node.parent.text.startswith(b"awk "):
            for m in re.finditer(rb"(?m)^[ \t]*#[^\n]*", node.text):
                yield base + node.start_byte + m.start(), base + node.start_byte + m.end()
        if node.type == "raw_text" and lang == "html":
            kind = "css" if node.parent.type == "style_element" else "javascript"
            yield from comments(node.text, kind, base + node.start_byte)
        if node.type == "comment" or node.type == "html_comment":
            if node.start_byte == 0 and node.text.startswith(b"#!") and lang in ("bash", "python"):
                continue
            if node.parent.type == "jsx_expression" and node.parent.named_child_count == 1:
                node = node.parent
            yield base + node.start_byte, base + node.end_byte
        if lang == "python" and node.type == "expression_statement" and node.named_child_count == 1:
            if node.named_children[0].type == "string":
                yield base + node.start_byte, base + node.end_byte


def language(path):
    return LANGUAGES.get(Path(path).name.rsplit(".", 1)[-1].lower())

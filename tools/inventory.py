import json
from pathlib import Path


def captions(snapshot):
    packs, entries, meanings, pairs, lessons, prompts = (
        snapshot[key] for key in ("packs", "entries", "meanings", "pairs", "lessons", "prompts")
    )
    if not all(type(n) is int and n > 0 for n in snapshot.values()) or meanings > entries or lessons > prompts:
        raise ValueError("Invalid course inventory")
    return (
        f"{packs} packs, {entries} entries ({meanings} distinct meanings), {pairs} confusion pairs, "
        f"{lessons} lessons, {prompts:,} prompts.",
        f"{packs} 个内容包、{entries} 个条目（{meanings} 个不同词义）、{pairs} 组词对、"
        f"{lessons} 节课、{prompts:,} 道题。",
        f"{packs} PACKS · {entries} ENTRIES · {pairs} PAIRS",
        f"{lessons} LESSONS · {prompts:,} PROMPTS",
    )


SNAPSHOT = json.loads(Path(__file__).with_name("course-snapshot.json").read_text())
ENGLISH, CHINESE, FIRST_LINE, SECOND_LINE = captions(SNAPSHOT)

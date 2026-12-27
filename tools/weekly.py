import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://" + json.loads((ROOT / "tools/capture-layout.json").read_text())["sites"]["kachi"] + "/#weekly"
ISSUES = json.loads((ROOT / "tools/weekly-snapshot.json").read_text(encoding="utf8"))


def validate(issues):
    names = set()
    for row in issues:
        slug, terms, card = row["slug"], row["terms"], row["starter"]
        if not re.fullmatch("[a-z]+", slug) or slug in names:
            raise ValueError("Ambiguous weekly link")
        names.add(slug)
        if len(terms) != 2 or len(set(terms)) != 2 or any(not re.fullmatch("[a-z ]+", word) for word in terms):
            raise ValueError("Invalid word pair")
        if type(card["answer"]) is not int or card["answer"] not in (0, 1) or card["clue"].count("____") != 1:
            raise ValueError("Invalid starter")
        for field in (card["clue"], row["en"], row["zh"], card["en"], card["zh"]):
            if not field.strip() or any(char in field for char in "<>[]\n"):
                raise ValueError("Unsafe question")
    if not names or issues[0]["slug"] != "prices":
        raise ValueError("Missing opening ticket")


def banner(zh):
    src = "assets/proof-20261222/weekly"
    alt = "打开 Kachi 财经周刊，每周一换一组易混词" if zh else "Open Kachi Weekly for a fresh pair every Monday"
    return f"""<a href="{BASE}"><picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="{src}-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="{src}-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg">
  <img src="{src}-light.svg" width="1600" alt="{alt}">
</picture></a>"""


def more(row, zh):
    text = "再做两道同组新题 →" if zh else "Try two new stories with this pair →"
    return f"[{text}]({BASE}/{row['slug']}/practice)"


def quiz(row, n, zh):
    key = "zh" if zh else "en"
    card, terms = row["starter"], row["terms"]
    title = f"{n:02}　{row[key]} · {' / '.join(terms)}"
    parts = [f"<details>\n<summary>{title}</summary>", card["clue"].replace("____", "**_____**")]
    for i, choice in enumerate(terms):
        right = card["answer"]
        lead = (("答对了" if zh else "Correct") if right == i else ("再看一眼" if zh else "Look again"))
        parts.extend([f"<details>\n<summary>{'AB'[i]}　{choice}</summary>",
                      f"**{lead} · {terms[right]}**　{card[key]}", more(row, zh), "</details>"])
    return "\n\n".join([*parts, "</details>"])


def shelf(zh):
    validate(ISSUES)
    group = "换组词，直接在这里答题" if zh else "Pick another pair to play here"
    title = f"<details>\n<summary>{group} · {len(ISSUES)-1}</summary>"
    contents = [quiz(row, n, zh) for n, row in enumerate(ISSUES[1:], 2)]
    return "\n\n".join([title, *contents, "</details>"])


def verify(text, zh):
    validate(ISSUES)
    if text.count(banner(zh)) != 1 or text.count(shelf(zh)) != 1:
        raise ValueError("Weekly edition differs from the published starter cards")
    lead = text.split('<a name="kachi"></a>', 1)[1].split(shelf(zh), 1)[0]
    row = ISSUES[0]
    if row["starter"]["clue"].replace("____", "**_____**") not in lead:
        raise ValueError("The front-page headline changed")
    expected = [f"{'AB'[i]}　{term}" for i, term in enumerate(row["terms"])]
    if re.findall("<summary>(.*?)</summary>", lead) != expected:
        raise ValueError("Front-page answers drifted")
    if row["starter"]["answer"] != 1 or lead.count(more(row, zh)) != 2:
        raise ValueError("Wrong continuation from the price chart")


if __name__ == "__main__":
    for filename, chinese in [("README.md", False), ("README.zh-CN.md", True)]:
        verify((ROOT / filename).read_text(encoding="utf8"), chinese)

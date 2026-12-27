import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from weekly import BASE, ISSUES, validate, verify


class WeeklyTests(unittest.TestCase):
    def test_both_editions_have_identical_continuations_from_every_choice(self):
        self.assertEqual(len(ISSUES), 12)
        for name, zh in [("README.md", False), ("README.zh-CN.md", True)]:
            text = (ROOT / name).read_text()
            verify(text, zh)
            self.assertEqual(text.count("<details>"), text.count("</details>"))
            self.assertIn(f"]({BASE})", text.split('<a name="kachi">')[0])
            for row in ISSUES:
                deep = BASE + "/" + row["slug"] + "/practice"
                self.assertEqual(text.count(f"]({deep})"), 2)
                self.assertEqual(text.count(row["starter"]["clue"].replace("____", "**_____**")), 1)
                for wrong in (text.replace(deep, BASE, 1), text.replace(row["starter"]["clue"].replace("____", "**_____**"), "xxx", 1)):
                    with self.assertRaises(ValueError):
                        verify(wrong, zh)

    def test_invalid_starter_metadata_and_ambiguous_answers_stop_the_build(self):
        for field, value in [("slug", "../prices"), ("slug", "prices"), ("en", "No <script>"),
                             ("terms", ["buy", "buy"]), ("terms", ["buy", "sell", "hold"])]:
            data = deepcopy(ISSUES)
            data[1][field] = value
            with self.assertRaises(ValueError):
                validate(data)
        for key, bad in [("answer", True), ("answer", -1), ("answer", 2), ("clue", "No blank"),
                         ("clue", "____ and ____"), ("zh", ""), ("en", "Two\nlines")]:
            data = deepcopy(ISSUES)
            data[-1]["starter"][key] = bad
            with self.assertRaises(ValueError):
                validate(data)

    def test_public_link_and_source_match_the_approved_game(self):
        settings = json.loads((ROOT / "tools/capture-layout.json").read_text())
        self.assertEqual(BASE, "https://" + settings["sites"]["kachi"] + "/#weekly")
        self.assertNotEqual(settings["sites"]["kachi"], settings["sites"]["kachi-game"])

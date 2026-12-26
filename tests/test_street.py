import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class CounterTests(unittest.TestCase):
    def test_replay_matches_the_featured_book_and_each_ticket_settles(self):
        from street import BOOK, validate

        validate(BOOK)
        self.assertEqual(BOOK["offers"][:2], [[10040, 10], [10100, 20]])
        self.assertEqual(BOOK["limit"], 10050)
        self.assertEqual(BOOK["quantity"], 30)
        for field in ("cash", "spent", "points", "filled", "delta"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                corrupt = json.loads(json.dumps(BOOK))
                corrupt["orders"][0][field] += 1
                validate(corrupt)
        with self.assertRaises(ValueError):
            validate(dict(BOOK, orders=BOOK["orders"][:2]))

    def test_profiles_keep_all_three_outcomes_and_launch_the_verified_scenario(self):
        from street import story, link

        for chinese, file in [(True, "README.zh-CN.md"), (False, "README.md")]:
            text = (ROOT / file).read_text()
            self.assertIn(story(chinese), text)
            self.assertGreaterEqual(text.count(link()), 3)
            self.assertEqual(text.count("](#closing-bell)"), 3)
            self.assertNotIn("?seed=1042", text)

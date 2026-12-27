from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_assets
from check_assets import check_file, profile_contract
from unittest.mock import patch
import base64


class AssetTests(unittest.TestCase):
    def svg(self, body):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "sample.svg"
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg">{body}</svg>')
        return path

    def test_broken_and_nonfinite_timelines_fail(self):
        for times in ["0;NaN;1", "0;inf;1", "0;0.5;0.4", "0.1;0.5;1", "0;0.5;0.9"]:
            self.assertTrue(
                check_file(self.svg(f'<animate values="0;1;2" keyTimes="{times}"/>'))
            )
        self.assertTrue(
            check_file(self.svg('<animate values="0;1" keyTimes="0;0.5;1"/>'))
        )

    def test_static_svg_and_complete_animation_are_supported(self):
        self.assertEqual(check_file(self.svg('<rect width="10" height="10"/>')), [])
        self.assertEqual(
            check_file(self.svg('<animate values="0;1" keyTimes="0;1"/>')), []
        )

    def test_executable_svg_content_is_rejected(self):
        for body in ["<script/>", "<foreignObject/>", '<rect onclick="run()"/>']:
            self.assertTrue(check_file(self.svg(body)))

    def test_local_references_alt_text_and_explicit_anchors_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "README.md"
            path.write_text('<img src="missing.png"><a href="#missing">Jump</a>')
            errors, _, _ = profile_contract(path)
            self.assertTrue(any("alt text" in error for error in errors))
            self.assertTrue(any("local reference" in error for error in errors))
            self.assertTrue(any("anchor" in error for error in errors))

    def test_raster_only_profiles_do_not_require_an_svg(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "assets").mkdir()
            image = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
            )
            (root / "assets/image.png").write_bytes(image)
            for name, other in [
                ("README.md", "README.zh-CN.md"),
                ("README.zh-CN.md", "README.md"),
            ]:
                (root / name).write_text(
                    f'<img src="assets/image.png" alt="Sample"><a href="{other}">Language</a>'
                )
            with patch.object(check_assets, "ROOT", root):
                errors, count = check_assets.check()
            self.assertEqual(errors, [])
            self.assertEqual(count, 1)
            for bad in (image[:-1], image[:30], image[:42] + bytes([image[42] ^ 1]) + image[43:]):
                (root / "assets/image.png").write_bytes(bad)
                self.assertTrue(any("PNG" in error for error in check_assets.check(root)[0]))

    def test_responsive_order_and_bilingual_click_targets(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "README.md").read_text()
        for changed in (
            source.replace("masthead-mobile-dark", "masthead-mobile-light", 1),
            source.replace('media="(max-width: 600px)"', 'media="print"', 1),
            source.replace('srcset="assets/', 'srcset=",assets/', 1),
            source.replace("</picture>", "", 1),
        ):
            parser = check_assets.ProfileMarkup()
            parser.feed(changed)
            self.assertTrue(parser.errors)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name, target in [("README.md", "x"), ("README.zh-CN.md", "y")]:
                (folder / name).write_text(source.replace('<a href="https://kachi-duo', f'<a href="https://{target}', 1))
            self.assertTrue(any("click destinations" in e for e in check_assets.check(folder)[0]))



class InventoryTests(unittest.TestCase):
    def test_published_captions_match_the_render_input(self):
        from inventory import captions, SNAPSHOT, ENGLISH, CHINESE

        root = Path(__file__).resolve().parents[1]
        for file, text in [("README.md", ENGLISH), ("README.zh-CN.md", CHINESE)]:
            self.assertIn(text, (root / file).read_text())
        sheets = list((root / "assets").glob("proof-*/kachi-proof-*.svg"))
        self.assertTrue(sheets)
        for sheet in sheets:
            self.assertIn(ENGLISH, sheet.read_text(), sheet.name)
        for counts in [dict(SNAPSHOT, pairs=0), dict(SNAPSHOT, meanings=SNAPSHOT["entries"] + 1)]:
            with self.assertRaises(ValueError):
                captions(counts)


class TypographyContractTests(unittest.TestCase):

    def test_typography_has_distinct_roles_and_tabular_numerals(self):
        import ast

        renderer = Path(__file__).resolve().parents[1] / "tools" / "render.py"
        source = renderer.with_name("lettering.py").read_text() + "\n" + renderer.read_text()
        tree = ast.parse(source)
        roles = {
            stmt.targets[0].id: ast.literal_eval(stmt.value.args[1])
            for stmt in tree.body
            if isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call)
            and isinstance(stmt.value.func, ast.Name) and stmt.value.func.id == "Type" and len(stmt.value.args) > 1
        }
        self.assertGreater(roles["DISPLAY"]["wght"], roles["LABEL"]["wght"])
        self.assertGreater(roles["LABEL"]["wght"], roles["TEXT"]["wght"])
        widths = [roles[name]["wdth"] for name in ("DISPLAY", "LABEL", "PAIR", "TEXT")]
        self.assertEqual(widths, sorted(set(widths)))
        self.assertGreater(roles["PAIR"]["opsz"], 0)
        self.assertTrue(any(isinstance(n, ast.keyword) and n.arg == "tnum"
                            and isinstance(n.value, ast.Constant) and n.value.value is True
                            for n in ast.walk(tree)))
        self.assertTrue(any(isinstance(n, ast.Attribute) and n.attr == "has_tnum"
                            and isinstance(n.ctx, ast.Load) for n in ast.walk(tree)))


class PublishTests(unittest.TestCase):
    def test_failed_render_validation_and_install_preserve_previous_build(self):
        from publish import build_artwork

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "assets" / "proof"
            output.mkdir(parents=True)
            (output / "old").write_text("previous")
            for name in ("README.md", "README.zh-CN.md"):
                (root / name).write_text('<img src="assets/proof/x.svg" alt="Sample">')

            def render(folder):
                (folder / "x.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')

            def fail(folder):
                raise OSError("render interrupted")

            for builder in (fail, lambda folder: None):
                with self.assertRaises((OSError, ValueError)):
                    build_artwork(root, output, builder)
                self.assertEqual((output / "old").read_text(), "previous")

            rename = Path.rename
            def interrupt(path, target):
                if path.name == "proof" and target == output:
                    raise OSError("install interrupted")
                return rename(path, target)

            with patch.object(Path, "rename", interrupt), self.assertRaises(OSError):
                build_artwork(root, output, render)
            self.assertEqual((output / "old").read_text(), "previous")
            build_artwork(root, output, render)
            self.assertEqual([item.name for item in output.iterdir()], ["x.svg"])


class ProfileNavigationTests(unittest.TestCase):
    def test_both_profiles_offer_classic_and_dash_before_the_first_question(self):
        import json

        root = Path(__file__).resolve().parents[1]
        layout = json.loads((root / "tools/capture-layout.json").read_text())
        home = "https://" + layout["sites"]["kachi"] + "/"
        dash = home + "#press-dash"
        for name in ("README.md", "README.zh-CN.md"):
            text = (root / name).read_text()
            intro = text.split('<a name="kachi">', 1)[0]
            for link in (home, dash):
                self.assertIn("](" + link + ")", intro, name)
            _, page, _ = profile_contract(root / name)
            targets = {images[-1][1].split("/")[-1]: href for href, images in page.pictures if href}
            self.assertEqual(targets["kachi-proof-light.svg"], home)
            self.assertEqual(targets["kachi-screens-light.png"], dash)

    def test_each_challenge_has_a_direct_accessible_ticket(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("README.md", "README.zh-CN.md"):
            errors, page, _ = profile_contract(root / name)
            self.assertEqual(errors, [])
            tickets = [(href, images[-1][1]) for href, images in page.pictures if href and href.startswith("#")]
            self.assertEqual([href for href, _ in tickets], ["#kachi", "#kachi-game"])
            for (href, src), expected in zip(tickets, ("headline-pass", "order-pass")):
                self.assertIn(expected, src)
                self.assertIn(href[1:], page.anchors)
            self.assertLess((root / name).read_text().index("headline-pass"), (root / name).read_text().index("<details>"))

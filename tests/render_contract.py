import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import render
import verify_render


class RenderContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def test_proof_covers_every_published_vector_without_local_capture_inputs(self):
        shutil.copytree(render.OUT, self.out, dirs_exist_ok=True)
        with patch.object(verify_render, "OUT", self.out):
            self.assertEqual(verify_render.verify(), 48)
            target = self.out / "masthead-dark.svg"
            source = target.read_bytes()
            target.write_bytes(source + b" ")
            with self.assertRaisesRegex(ValueError, "masthead-dark.svg"):
                verify_render.verify()
            target.write_bytes(source)
            (self.out / "ghost.svg").write_bytes(source)
            with self.assertRaisesRegex(ValueError, "ghost.svg"):
                verify_render.verify()

    def test_reusing_original_captures_preserves_their_bytes_and_validates_the_set(self):
        cached = self.out / "saved"
        cached.mkdir()
        for name in render.OUT.glob("*.png"):
            shutil.copyfile(name, cached / name.name)
        destination = self.out / "new"
        destination.mkdir()
        render.reuse_frames(cached, destination)
        self.assertEqual(len(list(destination.iterdir())), 8)
        for name in cached.iterdir():
            self.assertEqual(name.read_bytes(), (destination / name.name).read_bytes())
        next(cached.iterdir()).unlink()
        with self.assertRaises(FileNotFoundError):
            render.reuse_frames(cached, destination)

    def test_mislabeled_screenshot_and_unrelated_images_are_rejected(self):
        from contact_sheets import render_frames
        from PIL import Image
        for name in ("kachi-desktop", "kachi-phone"):
            Image.new("RGB", (250, 250)).save(self.out / (name + ".png"))
        with self.assertRaisesRegex(ValueError, "kachi-desktop"):
            render_frames(self.out, self.out)
        shutil.copytree(render.OUT, self.out, dirs_exist_ok=True)
        shutil.copyfile(self.out / "kachi-screens-dark.png", self.out / "kachi-screens-mobile-dark.png")
        (self.out / "reused").mkdir()
        with self.assertRaisesRegex(ValueError, "kachi-screens-mobile-dark"):
            render.reuse_frames(self.out, self.out / "reused")

    def test_font_cache_separates_axes_tracking_and_tabular_features(self):
        import lettering
        self.assertIs(lettering.DISPLAY.face, lettering.LABEL.face)
        self.assertIsNot(lettering.DISPLAY.font, lettering.LABEL.font)
        text = "11.70 ORDERS"
        source = lettering.LABEL.path(text, 23, 10, 80, "middle", True)
        self.assertNotEqual(source, lettering.DISPLAY.path(text, 23, 10, 80, "middle", True))
        self.assertNotEqual(source, lettering.LABEL.path(text, 23, 10, 80, "start", True))
        with patch.object(lettering.hb, "shape", side_effect=AssertionError("duplicate shaping")):
            self.assertEqual(source, lettering.LABEL.path(text, 23, 10, 80, "middle", True))
            self.assertGreater(lettering.LABEL.width(text, 32, True), 0)
        with self.assertRaises(SystemExit):
            lettering.LABEL.width("\U0010ffff", 22)


if __name__ == "__main__":
    unittest.main()

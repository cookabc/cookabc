import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import publish


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "assets" / "proof"
        self.output.mkdir(parents=True)
        self.previous = self.output.with_name(".proof.previous")
        for name in ("README.md", "README.zh-CN.md"):
            (self.root / name).write_text('<img src="assets/proof/x.svg" alt="Sample">')
        self.draw(self.output)

    def draw(self, folder):
        (folder / "x.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')

    def test_verified_duplicate_build_never_replaces_the_published_directory(self):
        before = (self.output / "x.svg").stat()
        self.assertIs(publish.build_artwork(self.root, self.output, self.draw), False)
        self.assertEqual(before, (self.output / "x.svg").stat())
        self.assertFalse(self.previous.exists())

    def test_recovery_only_restores_a_complete_validated_backup_once(self):
        self.output.rename(self.previous)
        with self.assertRaises(FileExistsError):
            publish.build_artwork(self.root, self.output, self.draw)
        data = (self.previous / "x.svg").read_bytes()
        (self.previous / "x.svg").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            publish.restore_artwork(self.root, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual((self.previous / "x.svg").read_bytes(), b"corrupt")
        (self.previous / "x.svg").write_bytes(data)
        self.assertTrue(publish.restore_artwork(self.root, self.output))
        self.assertFalse(publish.restore_artwork(self.root, self.output))
        self.assertEqual((self.output / "x.svg").read_bytes(), data)
        self.assertFalse(self.previous.exists())

    def test_unrelated_well_formed_xml_cannot_be_installed_as_an_svg(self):
        self.output.rename(self.previous)
        (self.previous / "x.svg").write_text("<div/>")
        with self.assertRaisesRegex(ValueError, "SVG"):
            publish.restore_artwork(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_two_copies_are_never_overwritten_or_combined_by_recovery(self):
        self.previous.mkdir()
        (self.previous / "x.svg").write_text("copied")
        with self.assertRaises(FileExistsError):
            publish.restore_artwork(self.root, self.output)
        self.assertEqual((self.previous / "x.svg").read_text(), "copied")
        self.assertIn("<svg", (self.output / "x.svg").read_text())

    def test_linked_or_unreferenced_files_do_not_enter_a_release(self):
        for name in ("extra.svg", "extra"):
            def rogue(folder):
                self.draw(folder)
                (folder / name).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            with self.assertRaises(ValueError):
                publish.build_artwork(self.root, self.output, rogue)
        self.output.rename(self.previous)
        source = self.previous / "x.svg"
        copy = self.root / "original"
        source.rename(copy)
        source.symlink_to(copy)
        with self.assertRaises(ValueError):
            publish.restore_artwork(self.root, self.output)
        self.assertFalse(self.output.exists())
        self.assertTrue(source.is_symlink())

    def test_missing_inputs_do_not_fabricate_an_empty_release(self):
        self.output.rename(self.root / "moved")
        with self.assertRaises(FileNotFoundError):
            publish.restore_artwork(self.root, self.output)

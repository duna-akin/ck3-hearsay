"""The release build never replaces a folder that holds more than a release."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import release  # noqa: E402


class TestRelease(unittest.TestCase):
    def target(self, *names: str) -> pathlib.Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name in names:
            (pathlib.Path(tmp.name) / name).mkdir()
        return pathlib.Path(tmp.name)

    def test_accepts_a_new_or_earlier_release_folder(self):
        release.check_target(self.target() / "new")
        release.check_target(self.target())
        release.check_target(self.target("common", "gui", "descriptor.mod"))

    def test_refuses_the_repository_and_other_folders(self):
        for names in (("common", "descriptor.mod", ".git", "tools"), ("descriptor.mod", "notes"), ("music",)):
            with self.assertRaises(SystemExit):
                release.check_target(self.target(*names))

    def test_patch_holds_what_differs_and_nothing_else(self):
        root = self.target("mine", "plain", "mod", "patch")
        for rel, text in {"mine/gui/same.gui": "1", "plain/gui/same.gui": "1", "mine/gui/a.gui": "mod", "plain/gui/a.gui": "game",
                          "mine/gui/extra.gui": "mod", "plain/gui/knights.gui": "game", "mod/gui/knights.gui": "mod",
                          "mine/descriptor.mod": "x", "plain/common/none.txt": "game"}.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        release.write_patch(root / "mine", root / "plain", [root / "mod"], root / "patch")
        got = {p.relative_to(root / "patch").as_posix(): p.read_text() for p in (root / "patch").rglob("*") if p.is_file()}
        # A window only the plain version replaces gets the form of the collection back.
        self.assertEqual(got, {"gui/a.gui": "mod", "gui/extra.gui": "mod", "gui/knights.gui": "mod"})

    def test_one_mod_replaces_its_target_as_a_whole(self):
        root = self.target("work", "steam")
        (root / "work/descriptor.mod").write_text("new")
        (root / "work/tools").mkdir()
        (root / "steam/gui").mkdir()
        release.install(root / "work", root / "steam")
        self.assertEqual([p.name for p in (root / "steam").iterdir()], ["descriptor.mod"])

    def test_patch_descriptor(self):
        text = release.patch_descriptor((release.ROOT / "descriptor.mod").read_text())
        self.assertIn('name="Hearsay - IHC Patch"', text)
        self.assertIn('version="', text)
        self.assertRegex(text, r'dependencies=\{\n\t"Hearsay"\n\t"IHC - Mega Compatch"\n\}')


if __name__ == "__main__":
    unittest.main()

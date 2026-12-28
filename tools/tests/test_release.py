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


if __name__ == "__main__":
    unittest.main()

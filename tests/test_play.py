"""A new version replaces the old one in the play profile and leaves the player's own files alone."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from tools import play


def package(folder, release):
    archive = Path(folder) / f"{release}.zip"
    name = f"20th_Century_Wars_{release}"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(f"mod/{name}.mod", "x")
        z.writestr(f"mod/{name}/descriptor.mod", "x")
        z.writestr("Documentation/a.txt", "x")
    return archive


class PlayTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.profile = self.folder / "Profile"
        self.profile.mkdir()

    def test_saves_and_settings_stay(self):
        play.install(package(self.folder, "0.1.1"), self.profile, "0.1.1")
        (self.profile / "save games").mkdir()
        (self.profile / "save games/mine.ck3").write_text("campaign")
        (self.profile / "pdx_settings.txt").write_text("settings")
        play.install(package(self.folder, "0.1.2"), self.profile, "0.1.2")
        self.assertEqual("campaign", (self.profile / "save games/mine.ck3").read_text())
        self.assertEqual("settings", (self.profile / "pdx_settings.txt").read_text())
        self.assertEqual(["20th_Century_Wars_0.1.2", "20th_Century_Wars_0.1.2.mod"], sorted(p.name for p in (self.profile / "mod").iterdir()))
        self.assertEqual(["mod/20th_Century_Wars_0.1.2.mod"], json.loads((self.profile / "dlc_load.json").read_text())["enabled_mods"])
        self.assertFalse((self.profile / "Documentation").exists())

    def test_somebody_elses_mod_is_never_removed(self):
        play.install(package(self.folder, "0.1.1"), self.profile, "0.1.1")
        (self.profile / "mod/my_own_mod").mkdir()
        with self.assertRaises(ValueError):
            play.install(package(self.folder, "0.1.2"), self.profile, "0.1.2")
        self.assertTrue((self.profile / "mod/my_own_mod").is_dir())
        self.assertTrue((self.profile / "mod/20th_Century_Wars_0.1.1").is_dir())

    def test_a_wrong_package_changes_nothing(self):
        play.install(package(self.folder, "0.1.1"), self.profile, "0.1.1")
        with self.assertRaises(ValueError):
            play.install(package(self.folder, "0.1.3"), self.profile, "0.1.2")
        self.assertTrue((self.profile / "mod/20th_Century_Wars_0.1.1").is_dir())

    def test_only_older_versions_on_github_are_pruned(self):
        for release in ("0.1.8", "0.1.9", "0.1.10", "0.2.0"):
            (self.folder / f"20th_Century_Wars_v{release}.zip").write_text("x")
        self.assertEqual(["0.1.9"], play.prune(self.folder, "0.1.10", {"0.1.9", "0.1.10", "0.2.0"}))
        self.assertEqual(["0.1.10", "0.1.8", "0.2.0"], sorted(p.stem.rsplit("_v", 1)[1] for p in self.folder.glob("20th*.zip")))


if __name__ == "__main__":
    unittest.main()

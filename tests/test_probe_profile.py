"""Keep bookmark artwork in normal installs while limiting test disk use."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from tools import playtest


class ProbeProfileTests(unittest.TestCase):
    def test_disposable_profiles_keep_all_files_and_share_only_texture_bytes(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(playtest, "ROOT", Path(temp)):
            root = Path(temp)
            (root / "releases").mkdir()
            prefix = "mod/20th_Century_Wars_0.1.test/"
            entries = {"gfx/interface/bookmarks/portrait.dds", "gfx/interface/bookmarks/info.txt",
                       "gfx/interface/flags/arms.dds", "common/scripted_triggers/test.txt"}
            with zipfile.ZipFile(root/"releases/20th_Century_Wars_v0.1.test.zip", "w") as bundle:
                for item in entries:
                    bundle.writestr(prefix + item, item)
            full = playtest.prepare(root, 1929, "0.1.test", diagnostics=False)
            second = playtest.prepare(root, 1929, "0.1.test", diagnostics=False)
            self.assertNotEqual(full, second)
            for item in entries:
                self.assertEqual((full/prefix/item).read_text(), item)
                self.assertEqual((second/prefix/item).read_text(), item)
                if item != "gfx/interface/bookmarks/portrait.dds":
                    self.assertFalse((second/prefix/item).samefile(full/prefix/item))
            pool = list((root/"build/probe-textures").glob("*.dds"))
            self.assertEqual(len(pool), 1)
            pool[0].write_bytes(b"corrupt cache fixture")
            third = playtest.prepare(root, 1929, "0.1.test", diagnostics=False)
            texture = "gfx/interface/bookmarks/portrait.dds"
            self.assertEqual((third/prefix/texture).read_text(), texture)
            self.assertFalse((third/prefix/texture).samefile(pool[0]))

    def test_fallback_copy_and_out_of_directory_protection(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(Path,"hardlink_to",side_effect=OSError):
            profile = Path(temp)/"profile"
            profile.mkdir()
            playtest.stage_bookmark(profile, "icon.dds", b"data")
            self.assertEqual((profile/"icon.dds").read_bytes(), b"data")
            with self.assertRaises(ValueError):
                playtest.stage_bookmark(profile, "../other.dds", b"other")

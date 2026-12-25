"""The 1929 page and the direct starts must refer to the same six people."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import shutil
import unittest

from tools import bookmarks, government, play, premier, westminster
from tools.build import MOD, PEOPLE
from tools import westminster_portraits as portraits
from tools.script import blocks, read, scalar


class WestminsterStartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = dict(bookmarks._entries(MOD, "bookmarks"))
        cls.page = cls.pages[bookmarks.WESTMINSTER]
        cls.cards = bookmarks._cards(cls.page)

    def test_same_date_and_unrestricted_picker(self):
        self.assertEqual(bookmarks.WESTMINSTER, "bm_w20c_" + premier.BOOKMARK)
        for key, expected in (("start_date", "1929.1.1"), ("group", "bm_group_w20c_1929"),
                              ("is_playable", "yes"), ("recommended", "yes"),
                              ("requires_dlc_flag", "roads_to_power")):
            self.assertEqual(scalar(self.page, key), expected)
        self.assertNotRegex(self.page, r"character_design_type|target_title")
        self.assertEqual(len(bookmarks._cards(self.pages["bm_w20c_1929_europe_09"])), 4)
        self.assertFalse((MOD / "gui/frontend_bookmarks.gui").exists())
        # One shortcut, straight to the main menu. The player picks the year and the character.
        words = play.arguments(play.PROFILE)
        self.assertNotRegex(words, r"-(bookmark|play|skip|continuelastsave)")
        self.assertIn(str(play.PROFILE), words)

    def test_each_career_has_a_history_family_and_first_move(self):
        names = {person: scalar(body, "name") for path in PEOPLE
                 for person, body in blocks(read(MOD / path))}
        roster = westminster.seats()
        families = government.titles()
        labels = {key: value for path in (MOD / "localization/english").glob("*.yml")
                  for key, value in re.findall(r'(?m)^\s*(bookmark_w20c_1929_\w+):0 "(.+)"', read(path))}
        self.assertEqual(len(self.cards), 6)
        for seat, card in zip((1, 22, 3, 28, 30, 39), self.cards):
            person = scalar(card, "history_id")
            key = scalar(card, "name")
            row = roster[seat - 1]
            self.assertEqual(person, row["character_id"])
            self.assertEqual(names[person], row["name"])
            self.assertEqual(labels[key], row["name"])
            self.assertLessEqual(len(labels[key + "_subheading"]), 40)
            self.assertIn("Open Westminster", labels[key + "_desc"])
            self.assertEqual(scalar(card, "title"), families[seat - 1])
            self.assertEqual(scalar(card, "government"), "administrative_government")
            self.assertEqual(scalar(card, "type"), "female" if seat == 28 else "male")

    def test_two_rows_with_space_for_the_selector_sidebars(self):
        points = {tuple(map(int, dict(blocks(card))["position"].split())) for card in self.cards}
        self.assertEqual(len(points), 6)
        for x, y in points:
            self.assertTrue(470 <= x <= 1310 and 200 <= y <= 810)
            for u, v in points - {(x, y)}:
                self.assertTrue(abs(x-u) >= 320 or abs(y-v) >= 340)

    def test_skip_the_shared_background_when_dedicated_art_exists(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shared = folder / "gfx/interface/bookmarks/bm_w20c_1929_europe_09.dds"
            shared.parent.mkdir(parents=True)
            shared.write_bytes(b"shared")
            name = f"gfx/interface/bookmarks/{bookmarks.WESTMINSTER}.dds"
            self.assertEqual(dict(bookmarks.shared_backgrounds(folder)), {name: b"shared"})
            (folder / name).write_bytes(b"own")
            self.assertEqual(list(bookmarks.shared_backgrounds(folder)), [])
            self.assertEqual(bookmarks.background_source(folder, bookmarks.WESTMINSTER).read_bytes(), b"own")

    def test_portrait_import_is_all_or_nothing_and_never_overwrites(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            mod = folder / "mod"
            scripts = "common/bookmarks/bookmarks"
            shutil.copytree(MOD / scripts, mod / scripts)
            for card in self.cards:
                key = scalar(card, "name")
                person = scalar(card, "history_id")
                kind = scalar(card, "type")
                file = folder / f"{key}.txt"
                file.write_text(f"# History database id:{person}\n{key}={{ type={kind} genes={{ sample=1 }} }}", encoding="utf-8-sig")
            destination = mod / "common/bookmark_portraits"
            last = file.read_bytes()
            for old, new in ((person,"1"), (key,"other"), (kind,"female"), ("genes","none")):
                file.write_bytes(last.replace(old.encode(), new.encode()))
                with self.assertRaises(ValueError):
                    portraits.install(folder, mod)
                self.assertFalse(destination.exists())
            file.write_bytes(last)
            (folder / "unrelated.txt").write_text("unrelated = {}", encoding="utf8")
            self.assertEqual(len(portraits.collect(folder, mod)), 6)
            self.assertFalse(destination.exists())
            installed = portraits.install(folder, mod)
            self.assertEqual(len(list(blocks(read(installed)))), 6)
            saved = installed.read_bytes()
            with self.assertRaisesRegex(ValueError, "already exist"):
                portraits.install(folder, mod)
            self.assertEqual(saved, installed.read_bytes())

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.script import blocks
from tools.switch_check import generate, parse, targets


class SwitchCheckTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.mod = Path(temp.name)
        self.history = self.mod / "history/titles/test.txt"
        self.history.parent.mkdir(parents=True)
        self.history.write_text("""
            e_east = { 1901.1.1 = { holder = 1300000001 } 1929.1.1 = { holder = 0 } }
            e_west = { 1901.1.1 = { holder = 1300000001 } 1929.1.1 = { holder = 1300000002 } }
            h_united = { 1901.1.1 = { holder = 1300000001 } 1929.1.1 = { holder = 0 } }
            k_a = { 1901.1.1 = { holder = 1300000003 } 1929.1.1 = { holder = 1300000002 } }
            k_b = { 1901.1.1 = { holder = 1300000003 } 1929.1.1 = { holder = 0 } }
            d_extra = { 1901.1.1 = { holder = 1300000004 } 1929.1.1 = { holder = 0 } }
            c_extra = { 1901.1.1 = { holder = 1300000004 } 1929.1.1 = { holder = 1300000005 } }
            c_nf_family = { 1901.1.1 = { holder = 1300000006 } }
            c_placeholder = { 1901.1.1 = { holder = 1100000001 } }
            b_town = { 1901.1.1 = { holder = 1300000007 } }
        """, encoding="utf-8-sig")
        cards = self.mod / "common/bookmarks/bookmarks/test.txt"
        cards.parent.mkdir(parents=True)
        cards.write_text("""
            bm_one = {
                start_date = 1901.1.1
                character = { title = e_east history_id = 1300000001 }
                character = { title = k_b history_id = 1300000003 }
                character = { title = c_nf_family history_id = 1300000006 }
            }
        """, encoding="utf-8-sig")

    def test_target_selection_by_holder_rank_and_start(self):
        self.assertEqual(targets(self.mod, 1901), {
            "e_east": "1300000001", "e_west": "1300000001", "h_united": "1300000001",
            "k_b": "1300000003", "d_extra": "1300000004",
        })
        self.assertEqual(targets(self.mod, 1929), {"e_west": "1300000002", "c_extra": "1300000005"})
        with self.assertRaisesRegex(ValueError, "bookmark"):
            generate(self.mod, 1066)

    def test_missing_card_holder_cannot_silently_reduce_coverage(self):
        self.history.write_text("", encoding="utf-8-sig")
        with self.assertRaisesRegex(ValueError, "e_east"):
            generate(self.mod, 1901)

    def test_probe_checks_engine_predicate_for_actual_holder_and_handles_vacancy(self):
        for year in (1901, 1929):
            hooks = dict(blocks(generate(self.mod, year)))
            self.assertIn("w20c_switch", hooks["on_game_start"])
            action = dict(blocks(hooks["w20c_switch"]))
            self.assertEqual(action["trigger"].strip(), f"game_start_date = {year}.1.1")
            cases = list(blocks(action["effect"]))
            expected = targets(self.mod, year)
            self.assertEqual([key for key, _ in cases], ["if", "else"] * len(expected))
            for (title, holder), (_, held), (_, vacant) in zip(expected.items(), cases[::2], cases[1::2]):
                self.assertIn(f"exists = title:{title}.holder", held)
                checks = dict(blocks(held))[f"title:{title}.holder"]
                self.assertIn(f"this = character:{holder}", checks)
                self.assertIn("is_playable_character = yes", checks)
                self.assertIn("is_noble_family_title = yes", checks)
                self.assertIn("this = capital_province.barony.holder", checks)
                self.assertIn(f"W20C_SWITCH {title} unplayable", checks)
                self.assertIn(f"W20C_SWITCH {title} vacant", vacant)

    def test_parse_debug_log_groups_by_title(self):
        log = ("[D] file: probe line: 7 (w20c_switch): W20C_SWITCH e_one matched\r\n"
               "[D] W20C_COUNTY c_two vacant\n"
               "[D] W20C_SWITCH e_two vacant\n"
               "[D] W20C_SWITCH e_one playable\n")
        self.assertEqual(parse(log), {"e_one": {"matched", "playable"}, "e_two": {"vacant"}})

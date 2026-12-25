import unittest

from tools.bookmarks import _cards, _entries
from tools.build import MOD, TITLES
from tools.premier import BALDWIN, BOOKMARK, check
from tools.script import blocks, read, scalar
from tools.validate import dated_titles


class PremierTests(unittest.TestCase):
    def test_shortcut_matches_a_real_selectable_card_and_office_is_separate(self):
        bookmark = dict(_entries(MOD, "bookmarks"))["bm_w20c_" + BOOKMARK]
        self.assertEqual(scalar(bookmark, "start_date"), "1929.1.1")
        self.assertEqual(scalar(bookmark, "is_playable"), "yes")
        cards = [card for card in _cards(bookmark) if scalar(card, "history_id") == "1300000373"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(scalar(cards[0], "title"), BALDWIN)
        titles = dated_titles(dict(blocks(read(MOD / TITLES))), [])[1929]
        for family, person in ((BALDWIN, "1300000373"), ("c_nf_w20c_1929_139", "1300000339")):
            self.assertEqual(titles[family]["holder"], person)
            self.assertEqual(titles[family]["liege"], "e_britannia")
            self.assertEqual(titles[family]["government"], "administrative_government")
        self.assertEqual(titles["e_britannia"]["holder"], "1300000259")

    def test_no_runtime_player_handoff_or_selector_overrides(self):
        # The direct player changes in the test profile simulate manual switches.
        # The release must leave them to the player.
        for folder in ("common/decisions", "common/scripted_effects", "common/on_action", "events"):
            for p in (MOD / folder).rglob("*.txt"):
                if p.name != "07_w20c_succession.txt":          # a death only, see test_succession
                    self.assertNotRegex(read(p), r"\bset_player_character\s*=", str(p))
        for key in ("common/scripted_rules/00_rules.txt", "gui/window_character_selection.gui",
                    "gui/window_game_menu.gui", "gui/window_bookmarks.gui"):
            self.assertFalse((MOD / key).exists(), key)
        self.assertNotRegex(read(MOD / "descriptor.mod"), r'replace_path\s*=\s*"(gui|common/scripted_rules)')

    def test_handover_needs_evidence_before_and_after_manual_switch(self):
        for loss in (False, True):
            for disabled in (False, True):
                trace = [
                    "scheduled", "date 2 January, 1929", "silk off" if disabled else "silk on",
                    "Baldwin in office",
                    *(["Crown settled bill", "contested", "lost confidence"] if loss else ["resigned before supply"]),
                    "still Baldwin", "next 3 January, 1929", "office only", "switched to Chamberlain",
                    "deadline held" if loss else "successor proposed", "switched back", "END",
                ]
                log = "\n".join("test: W20C_PM " + t for t in trace).replace(
                    "scheduled", "scheduled\nSavegame time\nSetting idler 'Load Save'\n"
                    "CGameState::InitPostRead\nSetting idler 'In Game'")
                options = dict(confidence=loss, without_silk=disabled)
                self.assertFalse(check(log, "", **options))
                for key in trace + ["InitPostRead"]:
                    self.assertTrue(check(log.replace(key, ""), "", **options), key)
                self.assertTrue(check(log, "file: events/w20c_parliament_events.txt", **options))

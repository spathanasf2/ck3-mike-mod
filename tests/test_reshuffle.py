"""Check the four appointment routes and the live Assembly strip."""
import unittest

from tools import westminster
from tools.build import MOD
from tools.script import blocks, read


class CabinetTests(unittest.TestCase):
    def test_menu_and_rechecks(self):
        event = dict(blocks(read(MOD/"events/w20c_reshuffle.txt")))["w20ccabinet.1"]
        labels = read(MOD/"localization/english/w20c_reshuffle_l_english.yml")
        guards = read(MOD/"common/scripted_triggers/w20c_reshuffle.txt")
        effects = dict(blocks(read(MOD/"common/scripted_effects/w20c_reshuffle.txt")))
        self.assertEqual(len([k for k, _ in blocks(event) if k == "option"]), 5)
        for post in ("steward", "chancellor", "marshal", "spymaster"):
            self.assertIn(f"w20ccabinet.1.{post}.hint:0", labels)
            self.assertEqual(event.count(f"POST = {post} "), 2)
            self.assertIn(f"POST = {post}", effects["w20c_restore_cabinet_effect"])
            self.assertIn(f"can_be_{post}_trigger", guards)
        for rule in ("w20c_confidence_pending", "w20c_parliament_same_term_trigger",
                     "w20c_parliament_premier_trigger", "c_nf_w20c_westminster_33"):
            self.assertIn(rule, guards)
        self.assertIn("w20c_reshuffle_choice_trigger", effects["w20c_reshuffle_effect"])
        self.assertIn("w20c_saved_councillor_$POST$", effects["w20c_restore_portfolio_effect"])

    def test_live_assembly_has_separate_status_and_a_guard(self):
        panel, _, labels = [s.decode("utf8") for _,s in westminster.generate()]
        scripts = read(MOD/"common/scripted_guis/w20c_house.txt")
        self.assertIn("GetActiveLawInGroupWithFlag('w20c_public_accounts')", labels)
        self.assertIn("w20c_house_native_vote", panel)
        for key in ("is_voting_for", "is_voting_against", "is_forced_voter"):
            self.assertIn(key+" = yes", scripts)
        for n in range(1,41):
            self.assertIn(f"w20c_house_session_{n:02}:0", labels)

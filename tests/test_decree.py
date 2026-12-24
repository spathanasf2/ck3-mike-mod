"""Check the native voting and succession safeguards for London relief."""
import re
import unittest
from pathlib import Path

from tools.script import blocks, read, scalar


MOD = Path(__file__).resolve().parents[1] / "src/mod"
KEY = "w20c_london_relief_decree_decision"


class DecreeTests(unittest.TestCase):
    def setUp(self):
        decision = dict(blocks(read(MOD / "common/decisions/w20c_decree.txt")))[KEY]
        self.decision = dict(blocks(decision))

    def test_native_approval_uses_the_sovereigns_assembly(self):
        shown = self.decision["is_shown"]
        self.assertEqual(scalar(shown, "game_start_date"), "1929.1.1")
        self.assertEqual(scalar(shown, "has_dlc_feature"), "silk_and_silver")
        self.assertEqual(scalar(shown, "w20c_parliament_crown_trigger"), "yes")
        self.assertEqual(scalar(shown, "government_has_flag"), "w20c_british_constitution")
        valid = self.decision["is_valid"]
        self.assertIn("any_full_assembly_member = { count > 0 }", valid)
        self.assertIn("has_realm_law = w20c_parliamentary_majority", valid)
        self.assertEqual(scalar(self.decision["requires_approve"], "always"), "yes")
        self.assertIn("ai_decree_approval_opinion_value", self.decision["ai_approval"])
        self.assertIn("has_realm_law = w20c_select_committee", self.decision["ai_approval"])
        laws = dict(blocks(read(MOD / "common/laws/w20c_constitution.txt")))
        threshold = dict(blocks(laws["w20c_parliamentary_majority"]))["assembly_voting_thresholds"]
        self.assertEqual(scalar(dict(blocks(threshold))["decree_votes"], "value"), "0.51")

    def test_grant_is_limited_by_title_even_after_succession(self):
        valid = self.decision["is_valid"]
        for flag in ("w20c_confidence_pending", "w20c_london_relief_closed"):
            self.assertIn("NOT = { title:e_britannia = { has_variable = " + flag + " } }", valid)
        self.assertIn("holder.top_liege = title:e_britannia.holder", valid)
        effects = dict(blocks(self.decision["effect"]))
        self.assertEqual(scalar(self.decision["cost"], "gold"), "25")
        self.assertEqual(scalar(effects["title:c_middlesex"], "add_popular_opinion"), "15")
        title = dict(blocks(effects["hidden_effect"]))["title:e_britannia"]
        timer = dict(blocks(title))["set_variable"]
        self.assertEqual(scalar(timer, "name"), "w20c_london_relief_closed")
        self.assertEqual(scalar(timer, "years"), "1")
        english = read(MOD / "localization/english/w20c_decree_l_english.yml")
        names = set(re.findall(r"(?m)^ (\w+):", english))
        required = {KEY + suffix for suffix in ("", "_desc", "_tooltip", "_confirm")}
        required.update(re.findall(r"\btext = (w20c_\w+)", valid))
        self.assertFalse(required - names)

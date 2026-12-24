"""Static checks for the Road Improvement Bill and the order it authorises."""
import codecs
import csv
import re
import unittest
from pathlib import Path

from tests.test_return_ballots import active_calls
from tools.script import blocks, read, scalar
from tools.westminster_laws import MP


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"
EFFECTS = MOD / "common/scripted_effects/w20c_statute.txt"
TRIGGERS = MOD / "common/scripted_triggers/w20c_statute.txt"
MODIFIERS = MOD / "common/modifiers/w20c_statute.txt"
ENGLISH = MOD / "localization/english/w20c_statute_l_english.yml"


class StatuteTests(unittest.TestCase):
    def setUp(self):
        self.effects = dict(blocks(read(EFFECTS)))
        self.triggers = dict(blocks(read(TRIGGERS)))

    def test_independent_intervals_and_guarded_actions(self):
        for action, gate in (("bill_vote", "bill"), ("roads_order", "order")):
            trigger = f"w20c_{gate}_open_trigger"
            guard = self.triggers[trigger]
            self.assertIn("game_start_date = 1929.1.1", guard)
            self.assertIn("w20c_parliament_premier_trigger = yes", guard)
            title = dict(blocks(guard))["title:e_britannia"]
            self.assertIn("NOT = { has_variable = w20c_confidence_pending }", title)
            self.assertEqual([f"w20c_{gate}_closed"], re.findall(r"has_variable = (\w+_closed)", title))
            effect = self.effects[f"w20c_{action}_effect"]
            self.assertEqual(["if"], [k for k, _ in blocks(effect)])
            if action == "bill_vote":
                trigger = "w20c_can_call_bill_trigger"
            self.assertIn(f"limit = {{ {trigger} = yes }}", effect)
        self.assertNotRegex(read(EFFECTS), r"w20c_(supply|confidence|vote_|motion_|division_)|add_gold|add_prestige")
        vote = dict(blocks(self.effects["w20c_bill_vote_effect"]))["if"]
        title = dict(blocks(vote))["title:e_britannia"]
        self.assertEqual(["commons", "lords", "return"], re.findall(r"w20c_bill_(\w+)_effect = yes", title))

    def test_actual_ballots_match_roster_and_ministry(self):
        roster = list(csv.DictReader(read(ROOT / "data/westminster_1929.csv").splitlines()))
        commons = self.effects["w20c_bill_commons_effect"]
        self.assertIn("name = w20c_bill_ayes value = 1", commons)
        for pm in ("01", "02"):
            with self.subTest(pm=pm):
                self.check_opening_commons(commons, roster, pm)
        lords = dict(blocks(self.effects["w20c_bill_lords_effect"]))["if"]
        self.assertIn("var:w20c_bill_ayes > 16", dict(blocks(lords))["limit"])
        self.assertEqual([r["seat"] for r in roster[33:]],
                         re.findall(r"SEAT = w20c_bill_(\d+) TALLY = w20c_bill_contents", lords))

    def check_opening_commons(self, commons, roster, pm):
        bench = None
        bases = None
        parties = {"Conservative": ("1300000394", "68"), "Labour": ("1300000358", "20"),
                   "Liberal": ("1300000240", "34")}
        seats = []
        fixed = []
        for key, body in active_calls(commons, pm, returned=False):
            if key == "w20c_bill_bench_effect":
                bench = scalar(body, "MEMBER")
                bases = (scalar(body, "BASE"), scalar(body, "REPEAL"))
            elif key == "set_variable" and scalar(body, "name") != "w20c_bill_ayes":
                fixed.append((scalar(body, "name"), scalar(body, "value")))
            elif key in ("w20c_bill_ballot_effect", "w20c_bill_pledge_effect"):
                seat = scalar(body, "SEAT").removeprefix("w20c_bill_")
                member = roster[int(seat)-1]
                if seat in MP:
                    self.assertEqual(member["character_id"], bench)
                    self.assertNotEqual(*bases)
                    self.assertEqual("w20c_bill_pledge_effect", key)
                    self.assertEqual("w20c_pledge_" + seat, scalar(body, "PLEDGE"))
                else:
                    representative, base = parties[member["group"]]
                    self.assertEqual(representative, bench)
                    self.assertEqual((base, base), bases)
                    self.assertEqual("w20c_bill_ayes", scalar(body, "TALLY"))
                seats.append(seat)
        self.assertEqual([("w20c_bill_" + pm, "1")], fixed)
        self.assertEqual([r["seat"] for r in roster[:32] if r["seat"] != pm], seats)

    def test_one_declaration_draw_or_pledge(self):
        bench = self.effects["w20c_bill_bench_effect"]
        self.assertIn("name = w20c_bill_base value = $BASE$", bench)
        override = next(b for k, b in blocks(bench) if k == "if")
        self.assertIn("has_variable = w20c_roads_act", override)
        self.assertIn("name = w20c_bill_base value = $REPEAL$", override)
        ballot = dict(blocks(self.effects["w20c_bill_ballot_effect"]))
        self.assertEqual(list(ballot), ["if", "else_if", "else"])
        for branch, side, code in (("if", "ayes", "1"), ("else_if", "noes", "2")):
            declared = ballot[branch]
            self.assertIn(f"LIST = w20c_declared_{side} FAMILY = $FAMILY$", declared)
            self.assertIn(f"name = $SEAT$ value = {code}", declared)
            self.assertEqual(declared.count("name = $TALLY$ add = 1"), int(code == "1"))
            self.assertNotIn("random", declared)
        draw = dict(blocks(ballot["else"]))
        self.assertIn("name = $SEAT$ value = 2", draw["set_variable"])
        self.assertIn("chance = scope:w20c_bill_support", draw["random"])
        self.assertIn("name = $SEAT$ value = 1", draw["random"])
        self.assertIn("name = $TALLY$ add = 1", draw["random"])
        pledge = dict(blocks(self.effects["w20c_bill_pledge_effect"]))
        self.assertIn("has_variable = $PLEDGE$", pledge["if"])
        self.assertIn("name = $SEAT$ value = 1", pledge["if"])
        self.assertIn("name = w20c_bill_ayes add = 1", pledge["if"])
        self.assertNotIn("w20c_bill_ballot_effect", pledge["if"])
        self.assertIn("SEAT = $SEAT$ TALLY = w20c_bill_ayes FAMILY = $FAMILY$", pledge["else"])
        for part, value in (("bench", "ai_law_approval_opinion_value"),
                            ("vote", "republic_assembly_preparation_skill_value")):
            effect = self.effects[f"w20c_bill_{part}_effect"]
            self.assertIn("has_dlc_feature = silk_and_silver", effect)
            self.assertIn("w20c_premier_found_trigger = yes", effect)
            self.assertIn(value, effect)

    def test_both_houses_must_approve_enactment_and_repeal(self):
        result = self.effects["w20c_bill_return_effect"]
        self.assertIn("name = w20c_bill_closed value = 1 years = 1", result)
        self.assertIn("value = 32 subtract = var:w20c_bill_ayes", result)
        tie, peers, repeal, passed = [b for k, b in blocks(result) if k == "if"]
        self.assertIn("var:w20c_bill_ayes = 16", tie)
        self.assertIn("name = w20c_bill_33 value = 2", tie)
        self.assertIn("name = w20c_bill_noes add = 1", tie)
        self.assertIn("var:w20c_bill_ayes > 16", peers)
        self.assertIn("value = 7 subtract = var:w20c_bill_contents", peers)
        skipped = dict(blocks(result))["else"]
        self.assertEqual(["contents", "not_contents", *map(str, range(34, 41))],
                         re.findall(r"name = w20c_bill_(\w+) value = 0", skipped))
        self.assertIn("has_variable = w20c_roads_act", repeal)
        self.assertIn("name = w20c_bill_repeal value = 1", repeal)
        self.assertIn("var:w20c_bill_ayes > 16 var:w20c_bill_contents > 3", dict(blocks(passed))["limit"])
        self.assertIn("name = w20c_bill_passed value = 1", passed)
        self.assertIn("var:w20c_bill_repeal = 1", dict(blocks(passed))["if"])
        self.assertIn("remove_variable = w20c_roads_act", dict(blocks(passed))["if"])
        self.assertIn("name = w20c_roads_act value = 1", dict(blocks(passed))["else"])
        self.assertTrue(result.strip().endswith("w20c_whips_clear_effect = yes"))
        self.assertNotRegex(result, r"order_closed|county_modifier|gold")

    def test_paid_county_order_requires_the_act(self):
        guard = dict(blocks(self.triggers["w20c_order_open_trigger"]))
        title = guard["title:e_britannia"]
        self.assertIn("has_variable = w20c_roads_act", title)
        self.assertIn("gold >= 20", dict(blocks(title))["holder"])
        county = guard["title:c_middlesex"]
        self.assertIn("holder.top_liege = title:e_britannia.holder", county)
        self.assertIn("NOT = { has_county_modifier = w20c_roads_modifier }", county)
        action = dict(blocks(dict(blocks(self.effects["w20c_roads_order_effect"]))["if"]))
        state = action["title:e_britannia"]
        self.assertIn("remove_short_term_gold = 20", dict(blocks(state))["holder"])
        self.assertIn("name = w20c_order_closed value = 1 years = 1", state)
        self.assertIn("modifier = w20c_roads_modifier years = 1", action["title:c_middlesex"])
        modifier = dict(blocks(read(MODIFIERS)))["w20c_roads_modifier"]
        self.assertEqual("0.2", scalar(modifier, "prosperity_growth_factor"))
        self.assertEqual(["w20c_roads_modifier", "w20c_roads_modifier_desc"],
                         re.findall(r'^ (\w+):0 "[^"\n]+"$', read(ENGLISH), re.M))
        for path in (TRIGGERS, EFFECTS, MODIFIERS, ENGLISH):
            self.assertTrue(path.read_bytes().startswith(codecs.BOM_UTF8), path)


if __name__ == "__main__":
    unittest.main()

"""Exercise the local hiring contract against the Roads scripts and base table."""
from pathlib import Path
import re
import unittest

from tests.test_return_ballots import active_calls
from tools.script import blocks, read, scalar
from tools.westminster_laws import MP


MOD = Path(__file__).resolve().parents[1] / "src/mod"


def script(folder, name="hiring"):
    return dict(blocks(read(MOD / "common" / folder / f"w20c_{name}.txt")))


class LocalHiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gates = script("scripted_triggers")
        cls.actions = script("scripted_guis")
        cls.hiring = script("scripted_effects")
        cls.roads = script("scripted_effects", "statute")

    def test_human_macdonald_or_premier_and_one_answer(self):
        who = self.gates["w20c_hiring_macdonald_trigger"]
        for rule in ("elector", "mp_22", "parliament_member"):
            self.assertIn(f"w20c_{rule}_trigger = yes", who)
        offer = self.gates["w20c_can_offer_hiring_trigger"]
        self.assertIn("character:1300000358 ?= { w20c_hiring_macdonald_trigger = yes }", offer)
        self.assertIn("NOT = { has_variable = w20c_hiring_offer }", offer)
        actors = dict(blocks(offer))["OR"]
        self.assertIn("this = character:1300000358", actors)
        request = dict(blocks(actors))["AND"]
        self.assertIn("w20c_parliament_premier_trigger = yes", request)
        self.assertIn("character:1300000358 = { is_ai = yes }", request)
        answer = self.gates["w20c_can_answer_hiring_trigger"]
        self.assertIn("var:w20c_hiring_offer = 1", answer)
        for action in ("accept", "reject"):
            self.assertIn("w20c_can_answer_hiring_trigger = yes", self.gates[f"w20c_can_{action}_hiring_trigger"])
        for gate in (offer, answer):
            self.assertIn("is_ai = no", gate)
            self.assertIn("w20c_bill_open_trigger = yes", gate)
            self.assertIn("NOT = { has_variable = w20c_roads_act }", gate)

    def test_actions_revalidate_without_spending_or_voting(self):
        for value, verb in enumerate(("offer", "accept", "reject"), 1):
            button = dict(blocks(self.actions[f"w20c_house_hiring_{verb}"]))
            key = f"w20c_hiring_{verb}_effect"
            guard = f"w20c_can_{verb}_hiring_trigger = yes"
            self.assertIn(guard, button["is_valid"])
            self.assertEqual(scalar(button["effect"], key), "yes")
            action = dict(blocks(dict(blocks(self.hiring[key]))["if"]))
            self.assertIn(guard, action["limit"])
            self.assertIn(f"name = w20c_hiring_offer value = {value}", action["title:e_britannia"])
        self.assertNotRegex(str(self.hiring), "pledge|declared|hook|prestige|gold|bill_vote|trigger_event")
        for key in ("pending", "accepted", "rejected", "last", "due", "active", "macdonald"):
            self.assertIn("is_shown", dict(blocks(self.actions["w20c_house_hiring_" + key])))

    def test_only_uncommitted_members_get_new_enactment_odds(self):
        commons = list(active_calls(self.roads["w20c_bill_commons_effect"], "01", returned=False))
        changes = {}
        for pos, (name, args) in enumerate(commons):
            if name != "w20c_bill_pledge_effect":
                continue
            seat = scalar(args, "SEAT").removeprefix("w20c_bill_")
            self.assertEqual(commons[pos-1][0], "w20c_bill_bench_effect")
            self.assertEqual(int(scalar(commons[pos-1][1], "BASE")), MP[seat][0])
            changes[seat] = int(scalar(args, "HIRING")) - MP[seat][0]
            # The next group starts afresh, including the wider Conservative bench.
            self.assertEqual(commons[pos+1][0], "w20c_bill_bench_effect")
        self.assertEqual(changes, {"03": -15, "22": 30, "23": 25, "24": 0,
                                   "25": 25, "26": -5, "27": 0, "30": 0})
        pledge = dict(blocks(self.roads["w20c_bill_pledge_effect"]))
        self.assertNotIn("hiring", pledge["if"])
        adjustment = dict(blocks(pledge["else"]))["if"]
        self.assertIn("w20c_hiring_accepted_trigger = yes", adjustment)
        self.assertIn("NOT = { w20c_declared_seat_trigger = { FAMILY = $FAMILY$ } }", adjustment)
        self.assertIn("w20c_bill_support_effect = { BASE = $HIRING$ }", adjustment)
        gate = self.gates["w20c_hiring_accepted_trigger"]
        self.assertIn("NOT = { has_variable = w20c_roads_act }", gate)
        self.assertIn("var:w20c_hiring_offer = 2", gate)
        self.assertNotIn("hiring", self.roads["w20c_bill_lords_effect"])
        for adjustment in ("preparation", "opinion"):
            self.assertIn("add = scope:w20c_bill_" + adjustment, self.roads["w20c_bill_support_effect"])

    def test_offer_roll_and_funding_have_distinct_lifetimes(self):
        clear = script("scripted_effects", "whips")["w20c_whips_clear_effect"]
        self.assertIn("remove_variable = w20c_hiring_offer", clear)
        self.assertNotRegex(clear, "w20c_hiring_(due|last)")
        result = self.roads["w20c_bill_return_effect"]
        self.assertLess(result.index("w20c_hiring_record_effect"), result.index("w20c_whips_clear_effect"))
        reset, repeal, enact = [body for _, body in blocks(self.hiring["w20c_hiring_record_effect"])]
        self.assertIn("remove_variable = w20c_hiring_last", reset)
        self.assertIn("var:w20c_bill_repeal = 1", repeal)
        repeal_if = dict(blocks(dict(blocks(repeal))["if"]))
        self.assertIn("var:w20c_bill_passed = 1", repeal_if["limit"])
        self.assertIn("remove_variable = w20c_hiring_due", repeal)
        self.assertIn("var:w20c_hiring_offer = 2", dict(blocks(enact))["limit"])
        self.assertIn("name = w20c_hiring_last value = 1", dict(blocks(enact))["set_variable"])
        passed = dict(blocks(enact))["if"]
        self.assertIn("var:w20c_bill_passed = 1", dict(blocks(passed))["limit"])
        self.assertIn("name = w20c_hiring_due value = 1", passed)

    def test_exactly_one_premium_order_and_two_county_benefits(self):
        gate = script("scripted_triggers", "statute")["w20c_order_open_trigger"]
        funds = dict(blocks(dict(blocks(gate))["title:e_britannia"]))["holder"]
        self.assertIn("has_variable = w20c_hiring_due", dict(blocks(funds))["trigger_if"])
        self.assertIn("gold >= 25", dict(blocks(funds))["trigger_if"])
        self.assertIn("gold >= 20", dict(blocks(funds))["trigger_else"])
        order = dict(blocks(self.roads["w20c_roads_order_effect"]))["if"]
        self.assertIn("w20c_order_open_trigger = yes", dict(blocks(order))["limit"])
        payer = dict(blocks(dict(blocks(order))["title:e_britannia"]))["holder"]
        self.assertCountEqual(re.findall(r"remove_short_term_gold = (\d+)", order), ["25", "20"])
        payment = dict(blocks(payer))
        self.assertIn("has_variable = w20c_hiring_due", dict(blocks(payment["if"]))["limit"])
        self.assertIn("remove_short_term_gold = 25", payment["if"])
        self.assertIn("remove_variable = w20c_hiring_due", payment["if"])
        self.assertIn("remove_short_term_gold = 20", payment["else"])
        for branch, name in ((payment["if"], "hiring"), (order, "roads")):
            county = dict(blocks(branch))["title:c_middlesex"]
            self.assertIn(f"modifier = w20c_{name}_modifier years = 1", county)
        self.assertEqual(scalar(script("modifiers")["w20c_hiring_modifier"], "popular_opinion_add"), "10")
        labels = MOD / "localization/english/w20c_hiring_l_english.yml"
        self.assertTrue(labels.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertIn("w20c_hiring_modifier_desc:0", read(labels))

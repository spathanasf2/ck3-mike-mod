"""Check the right-click paths against the Laws tab roster and parliamentary rules."""
import re
import unittest

from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.westminster import seats
from tools.westminster_laws import MP


class MinistryInteractionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        common = MOD / "common"
        cls.actions = dict(blocks(read(common / "character_interactions/w20c_ministry.txt")))
        cls.rules = dict(blocks(read(common / "scripted_triggers/w20c_interactions.txt")))
        cls.effects = dict(blocks(read(common / "scripted_effects/w20c_interactions.txt")))

    def test_human_actions_only_with_localized_confirmation(self):
        loc = MOD / "localization/english/w20c_interactions_l_english.yml"
        self.assertTrue(loc.read_bytes().startswith(b"\xef\xbb\xbf"))
        keys = set(re.findall(r"(?m)^ (\w+):", read(loc)))
        self.assertCountEqual(self.actions, ["w20c_accept_resignation_interaction",
                                             "w20c_lobby_interaction", "w20c_whip_interaction"])
        for name, body in self.actions.items():
            sections = dict(blocks(body))
            self.assertIn("is_ai = no", sections["is_available"])
            self.assertNotIn("ai_frequency", body)
            self.assertEqual(scalar(body, "auto_accept"), "yes")
            self.assertNotIn("needs_confirmation", body)
            self.assertTrue({name, scalar(body, "desc"),
                             scalar(sections["on_accept"], "custom_tooltip")} <= keys)
            if "is_valid_showing_failures_only" in sections:
                self.assertIn(scalar(sections["is_valid_showing_failures_only"], "text"), keys)

    def test_only_crown_can_accept_incumbent_resignation_during_challenge(self):
        diarchies = dict(blocks(read(MOD / "common/diarchies/diarchy_types/w20c_cabinet.txt")))
        self.assertEqual(scalar(diarchies["w20c_premiership"], "end_interaction"),
                         "w20c_accept_resignation_interaction")
        gate = self.rules["w20c_accept_resignation_trigger"]
        for guard in ("is_ai = no", "w20c_parliament_crown_trigger = yes",
                      "w20c_parliament_challenge_trigger = yes", "has_diarchy_type = w20c_premiership",
                      "diarch = scope:recipient", "scope:recipient = { w20c_parliament_premier_trigger = yes }"):
            self.assertIn(guard, gate)
        action = self.actions["w20c_accept_resignation_interaction"]
        for stage in ("is_shown", "on_accept"):
            self.assertIn("w20c_accept_resignation_trigger = yes", dict(blocks(action))[stage])
        self.assertIn("w20c_parliament_resignation_effect = yes", dict(blocks(action))["on_accept"])
        self.assertNotRegex(action, "end_diarchy|set_variable|remove_variable|change_title_holder")

    def test_laws_tab_and_portraits_reach_the_same_eight_seats(self):
        expected = [(row["seat"], row["character_id"]) for row in seats() if row["seat"] in MP]
        gate = self.rules["w20c_interaction_pledge_trigger"]
        self.assertIn("is_ai = no", gate)
        self.assertIn("w20c_parliament_premier_trigger = yes", gate)
        seat = self.rules["w20c_interaction_seat_trigger"]
        self.assertIn("scope:recipient = { w20c_mp_$SEAT$_trigger = yes }", seat)
        self.assertIn("w20c_$RULE$_trigger = { SEAT = $SEAT$ MEMBER = $MEMBER$ }", seat)
        checked = [(scalar(args, "SEAT"), scalar(args, "MEMBER"))
                   for name, args in blocks(dict(blocks(gate))["OR"])
                   if name == "w20c_interaction_seat_trigger" and scalar(args, "RULE") == "$RULE$"]
        self.assertCountEqual(checked, expected)
        dispatched = []
        effect = self.effects["w20c_interaction_pledge_effect"]
        for _, branch in blocks(effect):
            fields = dict(blocks(branch))
            args = fields["w20c_$ACTION$_effect"]
            seat = scalar(args, "SEAT")
            self.assertIn(f"scope:recipient = {{ w20c_mp_{seat}_trigger = yes }}", fields["limit"])
            dispatched.append((seat, scalar(args, "MEMBER")))
        self.assertCountEqual(dispatched, expected)

    def test_both_paths_recheck_cost_then_use_one_existing_effect(self):
        for kind in ("lobby", "whip"):
            action = self.actions[f"w20c_{kind}_interaction"]
            sections = dict(blocks(action))
            self.assertIn("assembly_interaction", sections["filter_tags"])
            self.assertIn("RULE = pledge_available", sections["is_shown"])
            for stage in ("is_valid_showing_failures_only", "on_accept"):
                self.assertIn(f"RULE = can_{kind}", sections[stage])
            self.assertEqual(sections["on_accept"].count(f"ACTION = {kind}"), 1)
            self.assertNotRegex(action + str(self.effects),
                                r"\bcost\s*=|add_prestige|use_hook|set_variable|special_interaction")

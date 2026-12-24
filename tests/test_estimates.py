"""Static checks for the two member-requested Westminster divisions."""

import re
import unittest
from pathlib import Path

from tools.script import blocks, read


MOD = Path(__file__).resolve().parents[1] / "src/mod"


def definitions(folder):
    return dict(blocks(read(MOD / folder / "w20c_estimates.txt")))


class EstimatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = definitions("common/scripted_triggers")
        cls.effects = definitions("common/scripted_effects")
        cls.gui = definitions("common/scripted_guis")
        cls.events = definitions("events")
        cls.start = cls.effects["w20c_schedule_estimates_effect"]
        cls.active = cls.rules["w20c_estimates_active_trigger"]

    def test_only_an_explicit_member_request_books_the_matching_vote(self):
        for kind, name in enumerate(("supply", "confidence"), 1):
            auth = f"w20c_can_request_{name}_trigger"
            effect = f"w20c_request_{name}_effect"
            schedule = f"w20c_can_schedule_{name}_trigger"
            button = dict(blocks(self.gui[f"w20c_house_request_{name}"]))
            self.assertIn(auth + " = yes", button["is_valid"])
            self.assertIn(effect + " = yes", button["effect"])
            self.assertIn("is_ai = no", self.rules[auth])
            self.assertIn(schedule + " = yes", self.rules[auth])
            self.assertIn("w20c_can_schedule_estimates_trigger = yes", self.rules[schedule])
            self.assertIn(f"limit = {{ {auth} = yes }}", self.effects[effect])
            self.assertIn(f"w20c_schedule_estimates_effect = {{ KIND = {kind} }}", self.effects[effect])
            self.assertIn(f"scope:w20c_estimates_request = {kind} {schedule} = yes", self.start)
        submit = self.rules["w20c_can_schedule_supply_trigger"]
        closed = dict(blocks(dict(blocks(submit))["title:e_britannia"]))["NOR"]
        self.assertIn("has_variable = w20c_supply_closed", closed)
        self.assertIn("has_variable = w20c_confidence_pending", closed)
        challenge = self.rules["w20c_can_schedule_confidence_trigger"]
        self.assertIn("has_variable = w20c_confidence_pending", challenge)
        self.assertNotIn("w20c_supply_closed", challenge)

    def test_elected_seat_and_two_computer_controlled_offices(self):
        member = self.rules["w20c_estimates_member_trigger"]
        self.assertIn("game_start_date = 1929.1.1", member)
        self.assertIn("w20c_elector_trigger = yes", member)
        self.assertIn("w20c_parliament_member_trigger = yes", member)
        self.assertIn("w20c_parliament_executive_trigger = no", member)
        self.assertNotRegex(member, r"w20c_(commons|lords|speaker|mp_|member_free|parliament_reader)")
        premier = self.rules["w20c_estimates_premier_trigger"]
        self.assertIn("is_ai = yes", premier)
        self.assertIn("w20c_parliament_premier_trigger = yes", premier)
        floor = self.rules["w20c_estimates_floor_trigger"]
        self.assertRegex(floor, r"holder \?= \{\s+is_ai = yes\s+w20c_parliament_crown_trigger = yes")
        booking = self.rules["w20c_can_schedule_estimates_trigger"]
        self.assertIn("w20c_estimates_member_trigger = yes", booking)
        self.assertIn("w20c_estimates_active_trigger = no", booking)
        for person in ("1300000373", "1300000339", "1300000358"):
            self.assertIn(f"character:{person} ?= {{ w20c_estimates_premier_trigger = yes }}", booking)
        self.assertIn("w20c_parliament_ministry_effect = yes", self.start)
        self.assertIn("limit = { w20c_estimates_premier_trigger = yes }", self.start)

    def test_early_spring_divisions_can_finish_before_formation(self):
        floor = self.rules["w20c_estimates_floor_trigger"]
        self.assertIn("NOT = { has_variable = w20c_debate_id }", floor)
        booking = self.rules["w20c_can_schedule_estimates_trigger"]
        for trigger in (booking, self.active):
            self.assertIn("w20c_estimates_floor_trigger = yes", trigger)
        for guard, cutoff in [(booking, "1929.5.28"), (floor, "1929.6.5")]:
            self.assertIn("NOT = { has_variable = w20c_election_requested }", guard)
            self.assertIn("current_date < " + cutoff, guard)
            self.assertIn("current_date >= 1930.1.1", guard)

    def test_expiring_timers_and_unique_saved_session(self):
        self.assertIn("name = w20c_estimates_sequence add = 1", self.start)
        self.assertIn("name = w20c_estimates_session value = var:w20c_estimates_sequence", self.start)
        self.assertIn("name = w20c_estimates_id value = scope:w20c_estimates_session", self.start)
        timers = re.findall(r"set_variable = \{ name = w20c_estimates_(\w+) value = \S+ days = (\d+)", self.start)
        expected = {key: "8" for key in ("id", "kind", "term", "premier", "requester", "crown", "labour")}
        expected["vote_day"] = "7"
        self.assertEqual(expected, dict(timers))
        cleanup = self.effects["w20c_end_estimates_effect"]
        self.assertCountEqual(list(expected), re.findall(r"remove_variable = w20c_estimates_(\w+)", cleanup))
        self.assertNotIn("w20c_estimates_sequence", cleanup)
        self.assertIn("var:w20c_estimates_id = scope:w20c_estimates_session",
                      self.rules["w20c_estimates_session_trigger"])
        recipient = self.rules["w20c_estimates_recipient_trigger"]
        self.assertIn("w20c_estimates_session_trigger = yes", recipient)
        self.assertIn("var:w20c_estimates_premier = prev", recipient)
        self.assertIn("w20c_estimates_active_trigger = yes", self.gui["w20c_house_estimates_active"])
        self.assertIn("var:w20c_estimates_kind = 2", self.gui["w20c_house_estimates_confidence"])

    def test_watch_ends_an_ineligible_sitting_without_voting(self):
        self.assertIn("var:w20c_estimates_crown = title:e_britannia.holder", self.active)
        self.assertIn("var:w20c_estimates_premier ?= { w20c_estimates_premier_trigger = yes }", self.active)
        self.assertIn("var:w20c_estimates_requester ?= { w20c_estimates_member_trigger = yes }", self.active)
        self.assertIn("var:w20c_estimates_term = var:w20c_ministry_term", self.active)
        self.assertIn("has_variable = w20c_labour_ministry", self.active)
        self.assertIn("NOT = { has_variable = w20c_estimates_labour }", self.active)
        self.assertIn("w20c_parliament_open_trigger = yes", self.active)
        self.assertIn("w20c_parliament_challenge_trigger = yes", self.active)
        self.assertIn("holder = { trigger_event = { id = w20cestimates.2 days = 1 } }", self.start)
        watch = self.events["w20cestimates.2"]
        self.assertIn("w20c_estimates_session_trigger = yes", dict(blocks(watch))["trigger"])
        self.assertIn("w20c_estimates_active_trigger = no", watch)
        self.assertIn("w20c_end_estimates_effect = yes", watch)
        self.assertIn("has_variable = w20c_estimates_vote_day", watch)
        self.assertNotIn("w20c_parliament_", watch)

    def test_one_day_seven_callback_uses_the_production_vote(self):
        self.assertEqual(1, self.start.count("id = w20cestimates.1 days = 7"))
        event = dict(blocks(self.events["w20cestimates.1"]))
        self.assertIn("w20c_estimates_recipient_trigger = yes", event["trigger"])
        branches = dict(blocks(event["immediate"]))
        for kind, key, call in [(1, "if", "w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }"),
                                (2, "else_if", "w20c_parliament_challenge_effect = yes")]:
            branch = branches[key]
            limit = dict(blocks(branch))["limit"]
            self.assertIn("w20c_estimates_active_trigger = yes", limit)
            self.assertIn(f"var:w20c_estimates_kind = {kind}", limit)
            self.assertLess(branch.index("w20c_end_estimates_effect = yes"), branch.index(call))
        self.assertIn("w20c_end_estimates_effect = yes", branches["else"])
        code = "\n".join((*self.effects.values(), *self.events.values(), *self.gui.values()))
        self.assertEqual(1, code.count("w20c_parliament_vote_effect"))
        self.assertEqual(1, code.count("w20c_parliament_challenge_effect"))
        self.assertNotRegex(code, r"GRANT = 75|add_gold|remove_short_term_gold|add_prestige|random =|"
                                  r"set_player_character|resignation_effect|w20c_parliament_ballots_effect")

"""Check the optional Roads timetable and its links to the ordinary division."""
from pathlib import Path
import re
import unittest

from tools.script import blocks, read


MOD = Path(__file__).resolve().parents[1] / "src/mod"


def definitions(folder, name="debate"):
    return dict(blocks(read(MOD / folder / f"w20c_{name}.txt")))


class DebateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = definitions("common/scripted_triggers")
        cls.effects = definitions("common/scripted_effects")
        cls.events = definitions("events")
        cls.gui = definitions("common/scripted_guis")

    def test_only_a_player_can_schedule_an_eligible_premier(self):
        auth = self.rules["w20c_can_start_debate_trigger"]
        self.assertIn("is_ai = no", auth)
        self.assertIn("w20c_can_schedule_division_trigger = yes", auth)
        start = self.rules["w20c_can_schedule_division_trigger"]
        for guard in ("w20c_elector_trigger = yes", "w20c_parliament_member_trigger = yes",
                      "w20c_debate_active_trigger = no"):
            self.assertIn(guard, start)
        self.assertNotIn("w20c_member_free_trigger", start)
        candidates = dict(blocks(start))["OR"]
        self.assertIn("w20c_debate_leader_trigger = yes", candidates)
        for person in ("1300000373", "1300000339"):
            self.assertIn(f"character:{person} ?= {{ is_ai = yes w20c_debate_leader_trigger = yes }}", candidates)
        self.assertIn("w20c_bill_open_trigger = yes", self.rules["w20c_debate_leader_trigger"])
        button = self.gui["w20c_house_debate_start"]
        self.assertIn("w20c_can_start_debate_trigger = yes", dict(blocks(button))["is_valid"])
        self.assertIn("w20c_start_debate_effect = yes", dict(blocks(button))["effect"])
        self.assertIn("limit = { w20c_can_start_debate_trigger = yes }", self.effects["w20c_start_debate_effect"])
        self.assertIn("w20c_schedule_division_effect = yes", self.effects["w20c_start_debate_effect"])
        self.assertIn("limit = { w20c_can_schedule_division_trigger = yes }", self.effects["w20c_schedule_division_effect"])

    def test_separate_deadlines_and_expiring_session(self):
        start = self.effects["w20c_schedule_division_effect"]
        self.assertIn("w20c_parliament_ministry_effect = yes", start)
        self.assertIn("scope:proposer ?=", start)
        for n, role, days in ((1, "reply", 7), (2, "vote", 14)):
            self.assertIn(f"id = w20cdebate.{n} days = {days}", start)
            self.assertIn(f"name = w20c_debate_{role}_day value = 1 days = {days}", start)
            event = self.events[f"w20cdebate.{n}"]
            self.assertIn("w20c_debate_recipient_trigger = yes", dict(blocks(event))["trigger"])
            self.assertIn("w20c_debate_active_trigger = yes", dict(blocks(event))["immediate"])
        self.assertNotIn("trigger_event", self.events["w20cdebate.1"])
        timers = re.findall(r"set_variable = \{ name = w20c_debate_(\w+) value = \S+ days = (\d+)", start)
        self.assertEqual({key for key, days in timers if days == "15"}, {"id", "term", "premier"})
        clear = self.effects["w20c_end_debate_effect"]
        self.assertNotIn("w20c_debate_sequence", clear)
        self.assertCountEqual(re.findall(r"remove_variable = w20c_debate_(\w+)", clear),
                              ["id", "term", "premier", "reply_day", "vote_day"])

    def test_stale_callbacks_and_confidence_interruptions(self):
        start = self.effects["w20c_schedule_division_effect"]
        self.assertIn("name = w20c_debate_sequence add = 1", start)
        self.assertIn("name = w20c_debate_session value = var:w20c_debate_sequence", start)
        self.assertIn("name = w20c_debate_id value = scope:w20c_debate_session", start)
        self.assertIn("var:w20c_debate_id = scope:w20c_debate_session", self.rules["w20c_debate_session_trigger"])
        recipient = self.rules["w20c_debate_recipient_trigger"]
        self.assertIn("w20c_debate_session_trigger = yes", recipient)
        self.assertIn("var:w20c_debate_premier = prev", recipient)
        active = self.rules["w20c_debate_active_trigger"]
        self.assertIn("var:w20c_debate_term = var:w20c_ministry_term", active)
        self.assertIn("var:w20c_debate_premier ?= { w20c_debate_leader_trigger = yes }", active)
        watch = self.events["w20cdebate.3"]
        self.assertIn("w20c_debate_session_trigger = yes", dict(blocks(watch))["trigger"])
        self.assertIn("w20c_debate_active_trigger = no", watch)
        self.assertIn("w20c_end_debate_effect = yes", watch)
        parliament = definitions("common/scripted_effects", "parliament_effects")
        for action in ("check_defeat", "replace"):
            self.assertIn("w20c_end_debate_effect = yes", parliament[f"w20c_parliament_{action}_effect"])

    def test_hiring_window_and_ai_reply(self):
        offer = definitions("common/scripted_triggers", "hiring")["w20c_can_offer_hiring_trigger"]
        self.assertIn("w20c_debate_first_week_trigger = yes", offer)
        self.assertIn("var:w20c_debate_premier ?= { is_ai = yes }", offer)
        self.assertIn("has_variable = w20c_debate_reply_day", self.rules["w20c_debate_first_week_trigger"])
        reply = dict(blocks(dict(blocks(self.effects["w20c_debate_reply_effect"]))["if"]))
        for check in ("is_ai = yes", "var:w20c_hiring_offer = 1", "NOT = { has_variable = w20c_roads_act }"):
            self.assertIn(check, reply["limit"])
        self.assertIn("this = character:1300000373", reply["if"])
        self.assertIn("title:e_britannia.holder = { gold >= 25 }", reply["if"])
        self.assertIn("name = w20c_hiring_offer value = 2", reply["if"])
        self.assertIn("name = w20c_hiring_offer value = 3", reply["else"])

    def test_exactly_one_call_and_no_funding(self):
        guard = self.rules["w20c_can_call_bill_trigger"]
        self.assertIn("w20c_bill_open_trigger = yes", guard)
        self.assertIn("w20c_debate_active_trigger = no", guard)
        vote = definitions("common/scripted_effects", "statute")["w20c_bill_vote_effect"]
        self.assertIn("limit = { w20c_can_call_bill_trigger = yes }", vote)
        final = dict(blocks(dict(blocks(self.events["w20cdebate.2"]))["immediate"]))["if"]
        self.assertLess(final.index("w20c_end_debate_effect"), final.index("w20c_bill_vote_effect"))
        combined = str(self.events) + str(self.effects)
        self.assertEqual(combined.count("w20c_bill_vote_effect = yes"), 1)
        self.assertNotRegex(combined, "w20c_roads_order_effect|remove_short_term_gold|add_gold|set_player_character")

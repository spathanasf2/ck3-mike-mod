"""Validate the historical opt-in and distinguish archived ballots from current seats."""
from datetime import date
import unittest

from tools import election, westminster
from tools.build import MOD
from tools.script import blocks, read


class ElectionTests(unittest.TestCase):
    def test_schedule_is_optional_and_uses_the_real_calendar(self):
        start = read(MOD / "common/on_action/02_w20c_election.txt")
        days = (date(1929,6,5) - date(1929,1,1)).days
        self.assertIn("game_start_date = 1929.1.1", start)
        self.assertIn(f"w20celection.1 days = {days}", start)
        event = read(MOD / "events/w20c_election.txt")
        self.assertIn("has_variable = w20c_election_requested", event)
        self.assertIn("w20c_election_transfer_effect = yes", event)
        rules = dict(blocks(read(MOD / "common/scripted_triggers/w20c_election.txt")))
        for guard in ("w20c_new_house", "w20c_confidence_pending", "w20c_debate_id",
                      "ongoing_voting_session = no", "has_diarchy_type = w20c_premiership"):
            self.assertIn(guard, rules["w20c_election_clear_trigger"])
        self.assertIn("current_date >= 1929.6.5",rules["w20c_election_ready_trigger"])
        self.assertIn("current_date < 1930.1.1",rules["w20c_election_ready_trigger"])
        self.assertIn("is_ai = no",rules["w20c_election_player_trigger"])
        # Only the three returned ministers are needed. The other four seats
        # vote through their family titles.
        for seat in election.new_members():
            check = self.assertIn if seat in ("10", "11", "12") else self.assertNotIn
            check("has_title = title:c_nf_w20c_return_"+seat,rules["w20c_election_candidates_trigger"])
        # The opening callback, every booking and every accession share one retry.
        retry = dict(blocks(event))["w20celection.2"]
        self.assertIn("this = title:e_britannia.holder", retry)
        self.assertIn("current_date < 1930.1.1", retry)
        self.assertIn("w20celection.2 days = 1", retry)
        for path in ("w20c_election.txt", "w20c_constitution.txt"):
            self.assertIn("w20celection.2 days = 1", read(MOD / "common/scripted_effects" / path))
        debate = dict(blocks(read(MOD / "common/scripted_triggers/w20c_debate.txt")))
        self.assertIn("current_date < 1929.5.21", debate["w20c_can_schedule_division_trigger"])

    def test_transfer_never_spends_or_reopens_a_division(self):
        effects = read(MOD / "common/scripted_effects/w20c_election.txt")
        self.assertNotRegex(effects, "add_gold|set_player_character|w20c_(bill|order|supply)_closed|set_title_holder")
        self.assertIn("limit = { w20c_election_ready_trigger = yes }", effects)
        self.assertIn("w20c_whips_clear_effect = yes", effects)
        self.assertLess(effects.index("w20c_return_members_effect"), effects.index("w20c_change_party_cabinet_effect"))
        self.assertIn("name = w20c_ministry_term add = 1", effects)

    def test_current_and_archived_names_use_different_rolls(self):
        panel, bindings, labels = [blob.decode("utf-8-sig") for _,blob in westminster.generate()]
        commands = dict(blocks(bindings))
        for seat, row in election.new_members().items():
            self.assertIn(f'w20c_house_elected_name_{seat}:0 "#high {row["name"]}#!"', labels)
            for vote in ("ayes", "noes"):
                action = commands["w20c_house_"+vote+"_"+seat]
                self.assertIn("has_variable = w20c_new_house", action)
                for family in ("return", "westminster"):
                    self.assertIn("title:c_nf_w20c_"+family+"_"+seat, action)
        for old in (True, False):
            self.assertIn(election.register(old), panel)
        for key in ("schedule_election", "cancel_election", "form"):
            self.assertEqual(panel.count(westminster.gui(key,"Execute")), 2 if key == "cancel_election" else 1)
        self.assertIn("GetVariableSystem.Clear('w20c_election_review')", panel)

"""Check the six elected Cabinet appointments and their succession rules."""
import csv
from pathlib import Path
import re
import unittest

from tools.script import blocks, read, scalar
from tools.westminster import ROSTER, seats


MOD = Path(__file__).resolve().parents[1] / "src/mod"
POSTS = {"steward", "chancellor", "marshal", "spymaster"}


def definitions(directory, filename):
    return dict(blocks(read(MOD / directory / filename)))


def appointments(script):
    return [(scalar(body, "OFFICE"), scalar(body, "MEMBER"))
            for key, body in blocks(script) if key in ("w20c_appoint_minister_effect", "w20c_fill_portfolio_effect")]


class LabourMinistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = definitions("common/scripted_effects", "w20c_ministers.txt")
        cls.guards = definitions("common/scripted_triggers", "w20c_ministers.txt")
        cls.changes = definitions("common/scripted_effects", "w20c_reshuffle.txt")
        cls.eligibility = definitions("common/scripted_triggers", "w20c_reshuffle.txt")
        cls.members = {row["seat"]: row["character_id"] for row in seats()}
        with ROSTER.with_name("westminster_return_1929.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.members.update({row["seat"]: row["character_id"] for row in csv.DictReader(f)})

    def test_labour_needs_both_the_new_house_and_the_commission(self):
        gate = self.guards["w20c_labour_cabinet_trigger"]
        self.assertIn("game_start_date = 1929.1.1", gate)
        self.assertIn("has_variable = w20c_new_house", gate)
        self.assertIn("has_variable = w20c_labour_ministry", gate)
        cabinet = []
        for key in ("w20c_install_prime_minister_effect", "w20c_ministers_install_effect"):
            branches = dict(blocks(self.effects[key]))
            self.assertIn("w20c_labour_cabinet_trigger = no", dict(blocks(branches["if"]))["limit"])
            self.assertIn("w20c_labour_cabinet_trigger = yes", dict(blocks(branches["else_if"]))["limit"])
            cabinet.extend(appointments(branches["else_if"]))
        self.assertCountEqual(cabinet, [
            ("w20c_councillor_prime_minister", self.members["22"]),
            ("councillor_steward", self.members["26"]),
            ("councillor_chancellor", self.members["23"]),
            ("councillor_spymaster", self.members["10"]),
            ("councillor_marshal", self.members["11"]),
            ("w20c_councillor_health", self.members["12"]),
        ])
        self.assertNotRegex(str(self.effects) + str(self.changes), "set_player_character|change_title_holder")

    def test_party_transfer_requires_a_full_incoming_cabinet_and_vacates_outgoing_posts(self):
        election = definitions("common/scripted_triggers", "w20c_election.txt")
        gate = election["w20c_election_candidates_trigger"]
        for seat in ("22", "26", "23", "10", "11", "12"):
            self.assertIn("exists = character:" + self.members[seat], gate)
        for seat in ("16", "17", "20", "21"):
            self.assertNotIn(self.members[seat], gate)
        self.assertEqual(gate.count("w20c_transition_candidate_trigger = yes"), 6)
        self.assertIn("can_be_councillor_basics_trigger = yes", election["w20c_transition_candidate_trigger"])
        change = self.effects["w20c_change_party_cabinet_effect"]
        self.assertLess(change.index("w20c_retire_cabinet_effect"), change.index("w20c_refresh_elected_cabinet_effect"))
        retire = self.effects["w20c_retire_cabinet_effect"]
        self.assertCountEqual(re.findall(r"always_fire_councillor = cp:(\w+)", retire),
                              ["councillor_" + post for post in POSTS] +
                              ["w20c_councillor_prime_minister", "w20c_councillor_health"])

    def test_conservative_return_and_health_reservation(self):
        main = dict(blocks(self.effects["w20c_ministers_install_effect"]))["if"]
        elected = dict(blocks(main))["if"]
        self.assertIn("has_variable = w20c_new_house", elected)
        self.assertEqual(appointments(elected), [("councillor_marshal", self.members["05"])])
        fallback = dict(blocks(elected))["if"]
        self.assertIn("NOT = { exists = cp:councillor_marshal }", fallback)
        self.assertEqual(appointments(fallback), [("councillor_marshal", self.members["08"])])
        self.assertIn("w20c_elector_trigger = yes", self.guards["w20c_minister_available_trigger"])
        rules = definitions("common/council_positions", "w20c_ministers.txt")
        health = dict(blocks(rules["w20c_councillor_health"]))["valid_character"]
        self.assertIn("this = character:" + self.members["12"], health)
        self.assertIn("has_title = title:c_nf_w20c_return_12", health)
        self.assertIn("w20c_parliament_backbench_trigger = yes", health)

    def test_poll_prunes_ineligible_members_and_party_change_resets_posts(self):
        for branch in dict(blocks(self.effects["w20c_ministers_install_effect"])).values():
            self.assertLess(branch.index("w20c_prune_cabinet_effect"), branch.index("w20c_install_prime_minister_effect"))
        prune = self.changes["w20c_prune_portfolio_effect"]
        self.assertIn("w20c_saved_portfolio_valid_trigger", prune)
        self.assertIn("w20c_elector_trigger = no", prune)
        self.assertIn("always_fire_councillor = cp:councillor_$POST$", prune)
        refresh = self.effects["w20c_refresh_elected_cabinet_effect"]
        self.assertIn("w20c_restore_cabinet_effect = yes", refresh)
        self.assertIn("w20c_commission_premier_effect = yes", refresh)
        self.assertNotIn("w20c_forget_portfolio_effect", refresh)
        change = self.effects["w20c_change_party_cabinet_effect"]
        self.assertLess(change.rindex("w20c_forget_portfolio_effect"), change.index("w20c_refresh_elected_cabinet_effect"))
        for body in (change, self.changes["w20c_prune_cabinet_effect"],
                     self.changes["w20c_restore_cabinet_effect"], self.changes["w20c_reshuffle_effect"]):
            self.assertCountEqual(re.findall(r"POST = ([a-z]+)", body), POSTS)

    def test_nominee_and_saved_office_are_rechecked(self):
        rule = self.eligibility["w20c_eligible_minister_trigger"]
        self.assertIn("w20c_elector_trigger = yes", rule)
        self.assertIn("w20c_parliament_premier_trigger = no", rule)
        self.assertIn("this = character:" + self.members["12"], rule)
        self.assertLess(rule.index("is_alive = yes"), rule.index("exists = liege"))
        choice = self.eligibility["w20c_reshuffle_choice_trigger"]
        self.assertIn("w20c_parliament_same_term_trigger = yes", choice)
        for house in (1, 2):
            self.assertIn(f"scope:w20c_review_house = {house}", choice)
            self.assertIn(f"name = w20c_review_house value = {house}", self.changes["w20c_review_minister_effect"])
        restore = self.eligibility["w20c_saved_portfolio_valid_trigger"]
        self.assertIn("w20c_eligible_minister_trigger = yes", restore)
        self.assertIn("can_be_$POST$_trigger", restore)
        self.assertIn("w20c_has_saved_portfolio_trigger = no", self.effects["w20c_appoint_minister_effect"])
        self.assertIn("w20c_saved_portfolio_valid_trigger", self.changes["w20c_restore_portfolio_effect"])

    def test_vacancy_review_does_not_assume_a_dead_premier_has_a_liege(self):
        actions = definitions("common/on_action", "01_w20c_ministry.txt")
        for key in ("on_death", "on_imprison", "on_release_from_prison"):
            self.assertIn("w20c_notify_ministry", actions[key])
        notify = actions["w20c_notify_ministry"]
        self.assertIn("this = character:" + self.members["22"], notify)
        self.assertIn("w20c_labour_cabinet_trigger = yes", notify)
        self.assertIn("id = w20cministry.1 days = 1", notify)
        event = definitions("events", "w20c_ministry_events.txt")["w20cministry.1"]
        found, vacant, assembly = [body for _, body in blocks(dict(blocks(event))["immediate"])]
        self.assertIn("w20c_premier_found_trigger = yes", found)
        self.assertNotIn("w20c_parliament_replace_effect", found)
        self.assertIn("limit = { w20c_any_leader_ready_trigger = yes }", vacant)
        self.assertIn("w20c_parliament_replace_effect = yes", vacant)
        self.assertIn("game_start_date = 1929.1.1", assembly)
        # A dead character has no liege. Check life first for every leader.
        rules = definitions("common/scripted_triggers", "w20c_parliament_triggers.txt")
        for leader, people in (("original", 2), ("economy", 2), ("labour", 1)):
            rule = rules[f"w20c_{leader}_leader_ready_trigger"]
            self.assertEqual(len(re.findall(r"is_alive = yes\s+exists = liege", rule)), people)
            self.assertIn(f"w20c_{leader}_leader_ready_trigger = yes", rules["w20c_any_leader_ready_trigger"])

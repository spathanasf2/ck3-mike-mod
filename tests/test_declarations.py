"""Cross-check the historic seat titles, personal votes and lobbying locks."""
import re
import unittest

from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.government import titles
from tools.return_probe import CONTESTED
from tools.westminster import seats
from tools.westminster_laws import MP


def script(folder, name):
    return dict(blocks(read(MOD / "common" / folder / f"w20c_{name}.txt")))


class DeclarationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui = script("scripted_guis", "declarations")
        cls.rules = script("scripted_triggers", "declarations")
        cls.effects = script("scripted_effects", "declarations")
        cls.statute = script("scripted_effects", "statute")
        # Resolve seats independently from the title history. The same title
        # identifies a vote even if a player later inherits the family.
        members = {row["character_id"]: row["seat"] for row in seats()}
        cls.titles = {}
        for source in (MOD / "history/titles").glob("*.txt"):
            for title, body in blocks(read(source)):
                if not title.startswith("c_nf_w20c_"):
                    continue
                holder = scalar(dict(blocks(body)).get("1929.1.1", ""), "holder")
                if holder in members:
                    cls.titles[members[holder]] = "title:" + title

    def test_portraits_and_start_shortcuts_follow_their_seats(self):
        self.assertEqual(["title:" + title for title in titles()],
                         [self.titles[row["seat"]] for row in seats()])

    def test_family_titles_match_the_roll_and_every_voting_branch(self):
        self.assertEqual(len(self.titles), 40)
        rolls = script("scripted_triggers", "constitution")
        for house, first, last in (("commons", 1, 33), ("lords", 34, 40)):
            members = re.findall(r"has_title = (title:\w+)", rolls[f"w20c_{house}_seat_trigger"])
            self.assertCountEqual(members, [self.titles[f"{i:02}"] for i in range(first, last+1)])
        ballots = self.statute["w20c_bill_commons_effect"] + self.statute["w20c_bill_lords_effect"]
        calls = re.findall(r"SEAT = w20c_bill_(\d+) [^{}]*FAMILY = (title:\w+)", ballots)
        # Both Conservatives also have an ordinary call under a Labour premier.
        expected = [(n, title) for n, title in self.titles.items() if n != "33"]
        expected.extend((n, self.titles[n]) for n in ("01", "02"))
        expected.extend((n, "title:c_nf_w20c_return_" + n) for n in CONTESTED)
        self.assertCountEqual(calls, expected)
        gate = self.rules["w20c_member_free_trigger"]
        branches = dict(blocks(gate))
        self.assertIn("has_variable = w20c_alternate_ministry", branches["trigger_if"])
        self.assertIn("NOT = { has_title = " + self.titles["02"] + " }", branches["trigger_if"])
        self.assertIn("has_variable = w20c_labour_ministry", branches["trigger_else_if"])
        self.assertIn("NOT = { has_title = " + self.titles["22"] + " }", branches["trigger_else_if"])
        self.assertIn("NOT = { has_title = " + self.titles["01"] + " }", branches["trigger_else"])
        self.assertEqual(scalar(branches["NOT"], "has_title"), self.titles["33"])

    def test_both_buttons_recheck_a_single_player_seat_on_execution(self):
        gate = self.rules["w20c_member_free_trigger"]
        for check in ("is_ai = no", "w20c_elector_trigger = yes", "w20c_parliament_premier_trigger = no",
                      "count = 1 is_noble_family_title = yes", "w20c_member_declared_trigger = no",
                      "NOT = { has_variable = w20c_confidence_pending }",
                      "NOT = { has_variable = w20c_bill_closed }"):
            self.assertIn(check, gate)
        for button, state, votes in (("aye", "supports", "ayes"), ("no", "opposes", "noes")):
            sections = dict(blocks(self.gui["w20c_house_member_" + button]))
            self.assertIn("w20c_member_free_trigger = yes", sections["is_valid"])
            self.assertIn("w20c_member_declare_effect", sections["effect"])
            self.assertIn("LIST = w20c_declared_" + votes, sections["effect"])
            shown = dict(blocks(self.gui["w20c_house_member_" + state]))["is_shown"]
            self.assertIn("LIST = w20c_declared_" + votes, shown)
        self.assertIn("w20c_member_free_trigger = yes", self.gui["w20c_house_member_free"])
        self.assertIn("w20c_lords_seat_trigger = yes", self.gui["w20c_house_member_peer"])
        action = self.effects["w20c_member_declare_effect"]
        self.assertIn("limit = { w20c_member_free_trigger = yes }", action)
        title = dict(blocks(dict(blocks(action))["if"]))["every_held_title"]
        self.assertIn("limit = { is_noble_family_title = yes }", title)
        self.assertIn("add_to_variable_list = { name = $LIST$ target = prev }",
                      dict(blocks(title))["title:e_britannia"])
        self.assertNotRegex(action, "prestige|hook|paid_count|pledge_count|character:")

    def test_laws_rows_and_pledges_share_the_personal_vote_lock(self):
        whips = script("scripted_triggers", "whips")
        self.assertIn("w20c_member_declared_trigger = no", whips["w20c_pledge_available_trigger"])
        self.assertIn("w20c_declared_seat_trigger = { FAMILY = prev }",
                      self.rules["w20c_member_declared_trigger"])
        lock = self.rules["w20c_holds_pledged_seat_trigger"]
        self.assertIn("has_title = $FAMILY$", lock)
        self.assertIn("has_variable = w20c_pledge_$SEAT$", lock)
        nor = dict(blocks(self.rules["w20c_member_free_trigger"]))["NOR"]
        self.assertCountEqual([(scalar(b, "SEAT"), scalar(b, "FAMILY")) for k, b in blocks(nor)
                               if k == "w20c_holds_pledged_seat_trigger"],
                              [(n, self.titles[n]) for n in MP])
        for n in MP:
            self.assertEqual(scalar(whips[f"w20c_mp_{n}_trigger"], "has_title"), self.titles[n])
            row = self.gui["w20c_house_declared_" + n]
            self.assertIn("w20c_declared_seat_trigger", row)
            self.assertEqual(scalar(row, "FAMILY"), self.titles[n])

    def test_vote_lists_clear_at_division_or_handover(self):
        gate = self.rules["w20c_declared_vote_trigger"]
        self.assertIn("is_target_in_variable_list = { name = $LIST$ target = $FAMILY$ }", gate)
        clear = script("scripted_effects", "whips")["w20c_whips_clear_effect"]
        for name in ("w20c_declared_ayes", "w20c_declared_noes"):
            self.assertIn("LIST = " + name, self.rules["w20c_declared_seat_trigger"])
            self.assertIn("clear_variable_list = " + name, clear)
        replacement = script("scripted_effects", "parliament_effects")["w20c_parliament_replace_effect"]
        for action in (self.statute["w20c_bill_return_effect"], replacement):
            self.assertEqual(action.count("w20c_whips_clear_effect = yes"), 1)

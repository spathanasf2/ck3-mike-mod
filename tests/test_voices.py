"""Check personal Supply and Confidence commitments against the live roll."""
import unittest

from tests.test_return_ballots import active_calls
from tools.build import MOD
from tools.return_probe import CONTESTED, families
from tools.script import blocks, read, scalar


def script(folder, name="voices"):
    return dict(blocks(read(MOD / "common" / folder / f"w20c_{name}.txt")))


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = script("scripted_triggers")
        cls.actions = script("scripted_effects")
        cls.gui = script("scripted_guis")
        cls.parliament = script("scripted_effects", "parliament_effects")
        cls.roll = script("scripted_effects", "division_effects")

    def test_only_the_player_can_commit_a_current_unreserved_seat(self):
        member = self.rules["w20c_voice_member_trigger"]
        for check in ("game_start_date = 1929.1.1", "is_ai = no", "w20c_elector_trigger = yes",
                      "count = 1 is_noble_family_title = yes", "w20c_parliament_premier_trigger = no",
                      "NOT = { has_title = title:c_nf_w20c_westminster_33 }"):
            self.assertIn(check, member)
        branches = dict(blocks(member))
        for branch, flag, seat in (("trigger_if", "labour", "158"), ("trigger_else_if", "alternate", "139"),
                                   ("trigger_else", None, "173")):
            if flag:
                self.assertIn(f"has_variable = w20c_{flag}_ministry", dict(blocks(branches[branch]))["limit"])
            self.assertIn(f"NOT = {{ has_title = title:c_nf_w20c_1929_{seat} }}", branches[branch])
        supply = self.rules["w20c_can_declare_supply_trigger"]
        windows = dict(blocks(dict(blocks(supply))["title:e_britannia"]))["NOR"]
        self.assertIn("has_variable = w20c_supply_closed", windows)
        self.assertIn("has_variable = w20c_confidence_pending", windows)
        self.assertNotIn("w20c_commons_seat_trigger", supply)
        self.assertNotIn("w20c_supply_grant", supply)
        confidence = self.rules["w20c_can_declare_confidence_trigger"]
        self.assertIn("w20c_commons_seat_trigger = yes", confidence)
        self.assertIn("title:e_britannia = { has_variable = w20c_confidence_pending }", confidence)
        self.assertNotIn("w20c_supply_closed", confidence)

    def test_both_buttons_recheck_and_lock_their_own_family(self):
        for kind in ("supply", "confidence"):
            guard = f"w20c_can_declare_{kind}_trigger"
            self.assertIn("w20c_voice_member_trigger = yes", self.rules[guard])
            lock = dict(blocks(self.rules[guard]))["NOR"]
            free = dict(blocks(self.gui[f"w20c_house_{kind}_free"]))
            self.assertEqual(f"{guard} = yes", free["is_shown"].strip())
            effect = f"w20c_declare_{kind}_effect"
            check = dict(blocks(dict(blocks(self.actions[effect]))["if"]))
            self.assertEqual(f"{guard} = yes", check["limit"].strip())
            title = check["every_held_title"]
            self.assertIn("limit = { is_noble_family_title = yes }", title)
            self.assertIn("title:e_britannia = { add_to_variable_list = { name = $LIST$ target = prev } }", title)
            for button, side in (("yes", "ayes"), ("no", "noes")):
                fields = dict(blocks(self.gui[f"w20c_house_{kind}_{button}"]))
                args = f"{{ LIST = w20c_{kind}_voice_{side} }}"
                status = "w20c_member_vote_trigger = " + args
                self.assertIn(status, lock)
                self.assertEqual(status, fields["is_shown"].strip())
                self.assertEqual(f"{guard} = yes", fields["is_valid"].strip())
                self.assertEqual(f"{effect} = {args}", fields["effect"].strip())

    def test_cursor_reads_the_family_that_receives_the_recorded_vote(self):
        lookup = dict(blocks(self.actions["w20c_voice_family_effect"]))["switch"]
        store = dict(blocks(self.roll["w20c_division_store_effect"]))["switch"]
        self.assertEqual(scalar(lookup, "trigger"), "scope:w20c_division_cursor")
        cases = dict(blocks(lookup))
        records = dict(blocks(store))
        self.assertEqual(list(cases), list(records))
        for returned, pm in ((False, "01"), (False, "02"), (True, "22"), (True, "01"), (True, "02")):
            with self.subTest(returned=returned, premier=pm):
                expected = {seat: "title:" + family for seat, _, family, incoming in families()
                            if (seat not in CONTESTED or incoming == returned) and seat not in ("33", pm)}
                seen = {}
                for cursor, body in cases.items():
                    if (cursor == "1" and pm != "22") or (cursor == "22" and pm == "22"):
                        continue
                    (_, stored), = active_calls(records[cursor], pm, returned=returned)
                    seat = scalar(stored, "name").split("_")[-1]
                    (key, args), = active_calls(body, pm, returned=returned)
                    if key == "w20c_voice_constituency_effect":
                        route = self.actions[key].replace("$SEAT$", scalar(args, "SEAT"))
                        (key, args), = active_calls(route, pm, returned=returned)
                    self.assertEqual(args.strip(), "save_scope_as = w20c_voice_family")
                    self.assertNotIn(seat, seen)
                    seen[seat] = key
                self.assertEqual(seen, expected)

    def test_aye_and_no_are_preserved_when_the_loyal_side_changes(self):
        reader = dict(blocks(self.actions["w20c_read_division_voice_effect"]))
        self.assertIn("scope:w20c_division_loyal = 1", dict(blocks(reader["if"]))["limit"])
        for branch, kind in (("if", "supply"), ("else", "confidence")):
            values = dict(blocks(reader[branch]))["w20c_read_voice_lists_effect"]
            for side in ("ayes", "noes"):
                self.assertEqual(scalar(values, side.upper()), f"w20c_{kind}_voice_{side}")
        check = dict(blocks(self.actions["w20c_read_voice_lists_effect"]))["if"]
        self.assertIn("w20c_voice_family_effect = yes", check)
        family = dict(blocks(check))["if"]
        self.assertIn("clear_saved_scope = w20c_voice_family", family)
        for branch, name, code in (("if", "AYES", 1), ("else_if", "NOES", 2)):
            choice = dict(blocks(family))[branch]
            self.assertIn("w20c_declared_vote_trigger = { LIST = $" + name + "$ FAMILY = scope:w20c_voice_family }",
                          dict(blocks(choice))["limit"])
            self.assertIn(f"name = w20c_voice_choice value = {code}", choice)

    def test_expiry_on_return_or_change_of_ministry(self):
        supply = self.parliament["w20c_parliament_vote_effect"]
        confidence = self.parliament["w20c_parliament_confidence_return_effect"]
        replacement = self.parliament["w20c_parliament_replace_effect"]
        transfer = script("scripted_effects", "election")["w20c_election_transfer_effect"]
        for kind, current, other in (("supply", supply, confidence), ("confidence", confidence, supply)):
            clear = f"w20c_clear_{kind}_voices_effect"
            for outcome in (current, replacement, transfer):
                self.assertIn(clear + " = yes", outcome)
            self.assertNotIn(clear, other)
            for side in ("ayes", "noes"):
                self.assertIn(f"clear_variable_list = w20c_{kind}_voice_{side}", self.actions[clear])
        self.assertLess(supply.index("w20c_parliament_return_effect"), supply.index("w20c_clear_supply_voices_effect"))

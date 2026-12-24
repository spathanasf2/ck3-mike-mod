"""Check the two Assembly rolls against the family titles CK3 will load."""
import re
import unittest

from tools.build import MOD
from tools.government import titles
from tools.return_probe import CONTESTED, families
from tools.script import blocks, read, scalar
from tools.validate import definitions


def script(folder, name):
    return dict(blocks(read(MOD / "common" / folder / f"w20c_{name}.txt")))


class ReturnMembersTests(unittest.TestCase):
    def test_contested_groups_replace_only_their_own_seats(self):
        commons = script("scripted_triggers", "constitution")["w20c_commons_seat_trigger"]
        direct = re.findall(r"has_title = title:(\w+)", commons)
        self.assertEqual(direct, titles()[:33])
        pairings = []
        for key, group in blocks(dict(blocks(commons))["OR"]):
            self.assertEqual(key, "AND")
            branches = dict(blocks(group))
            incoming = branches["trigger_if"]
            test = dict(blocks(incoming))["limit"]
            self.assertIn("title:e_britannia = { has_variable = w20c_new_house }", test)
            before = re.findall(r"has_title = title:c_nf_w20c_westminster_(\d+)", branches["trigger_else"])
            after = [scalar(body, "FAMILY") for name, body in blocks(dict(blocks(incoming))["OR"])
                     if name == "w20c_return_family_trigger"]
            pairings.extend(zip(before, after, strict=True))
        self.assertEqual(pairings, [(n, f"title:c_nf_w20c_return_{n}")
                                    for n in ("10", "11", "12", "16", "17", "20", "21")])

    def test_probe_covers_both_rolls_and_all_families(self):
        records = dict(definitions(MOD / "history/titles"))
        roster = list(families())
        self.assertEqual(len(roster), 47)
        self.assertEqual(len({family for _, _, family, _ in roster}), 47)
        self.assertEqual(len({person for _, person, _, _ in roster}), 47)
        for seat, person, family, incoming in roster:
            start = dict(blocks(records[family]))["1929.1.1"]
            self.assertEqual(scalar(start, "holder"), person, family)
            self.assertEqual(scalar(start, "liege"), "e_britannia", family)
            if incoming:
                self.assertEqual(family, "c_nf_w20c_return_" + seat)
        for returned in (False, True):
            active = sorted(seat for seat, _, _, incoming in roster
                            if seat not in CONTESTED or incoming == returned)
            self.assertEqual(active, [f"{i:02}" for i in range(1, 41)])

    def test_switch_precedes_sovereign_refresh(self):
        effect = script("scripted_effects", "return_members")["w20c_return_members_effect"]
        guarded = dict(blocks(effect))["if"]
        limit = dict(blocks(guarded))["limit"]
        self.assertIn("game_start_date = 1929.1.1", limit)
        self.assertIn("this = title:e_britannia", limit)
        self.assertIn("holder = { ongoing_voting_session = no }", limit)
        self.assertIn("NOT = { has_variable = w20c_new_house }", limit)
        self.assertLess(guarded.index("name = w20c_new_house"),
                        guarded.index("holder = { update_assembly = yes }"))

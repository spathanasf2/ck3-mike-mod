"""Follow each 1929 ballot through the scripted branches without running CK3."""
import csv
import re
import unittest
from collections import Counter

from tools.build import MOD, ROOT
from tools.return_probe import CONTESTED, families
from tools.script import blocks, read, scalar
from tools.westminster import seats


def active_calls(body, pm, *, returned=True):
    """Select consecutive if/else chains in the seat scripts, retaining call order."""
    flags = {"w20c_new_house": returned, "w20c_labour_ministry": pm == "22",
             "w20c_alternate_ministry": pm == "02"}
    taken = False
    for key, args in blocks(body):
        if key not in ("if", "else_if", "else"):
            if key != "limit":
                yield key, args
            continue
        if key == "if":
            taken = False
        if taken:
            continue
        if key != "else":
            limit = dict(blocks(args))["limit"].strip()
            invert = limit.startswith("NOT")
            if invert:
                limit = dict(blocks(limit))["NOT"].strip()
            if not re.fullmatch(r"has_variable = \w+", limit):
                raise AssertionError("Unexpected seat condition " + limit)
            if flags[scalar(limit, "has_variable")] == invert:
                continue
        taken = True
        yield from active_calls(args, pm, returned=returned)


def effects(name):
    return dict(blocks(read(MOD / "common/scripted_effects" / f"w20c_{name}.txt")))


class ReturnedBallotsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roll = effects("division_effects")
        cls.parliament = effects("parliament_effects")
        cls.benches = effects("return_benches")["w20c_return_benches_effect"]
        cls.bill = effects("statute")
        cls.members = {r["seat"]: r for r in seats()}
        incoming = list(csv.DictReader(read(ROOT / "data/westminster_return_1929.csv").splitlines()))
        cls.members.update((r["seat"], r) for r in incoming)
        cls.titles = {n: "title:" + title for n, person, title, _ in families()
                      if person == cls.members[n]["character_id"]}
        cls.commons = [f"{i:02}" for i in range(1, 33)]
        cls.peers = [f"{i:02}" for i in range(34, 41)]

    def test_returned_members(self):
        self.assertCountEqual(self.titles, [*self.commons, "33", *self.peers])
        self.assertEqual(len(set(self.titles.values())), 40)
        self.assertCountEqual([n for n, t in self.titles.items() if "_return_" in t], CONTESTED)
        self.assertEqual(Counter(r["group"] for r in self.members.values()),
                         {"Conservative": 14, "Labour": 15, "Liberal": 3, "Speaker": 1, "Lords": 7})

    def test_supply_and_confidence(self):
        for pm in ("22", "01", "02"):
            for vote in ("vote", "challenge"):
                with self.subTest(pm=pm, vote=vote):
                    self.check_division(pm, vote)

    def check_division(self, pm, vote):
        supply = vote == "vote"
        prefix = "w20c_vote" if supply else "w20c_motion"
        effect = self.parliament[f"w20c_parliament_{vote}_effect"]
        title = dict(blocks(dict(blocks(effect))["if"]))["title:e_britannia"]
        late = dict(blocks(title))["else_if" if supply else "else"]
        returned = late if supply else next(b for k, b in blocks(late) if k == "if")
        self.assertEqual("has_variable = w20c_new_house", dict(blocks(returned))["limit"].strip())
        self.assertIn(f"name = {prefix}_new_house value = 1", returned)
        begin, = [b for k, b in blocks(late) if k == "w20c_division_begin_effect"]
        self.assertEqual((prefix, "1", "2") if supply else (prefix, "2", "1"),
                         tuple(scalar(begin, key) for key in ("PREFIX", "LOYAL", "DISSENT")))
        fixed = "w20c_government_ayes" if supply else "w20c_confidence_noes"
        self.assertEqual([f"name = {fixed} add = 1"], [b.strip() for k, b in blocks(late) if k == "change_variable"])
        self.assertNotIn("w20c_parliament_bench_effect", returned)
        party = dict(blocks(returned))
        self.assertEqual("has_variable = w20c_labour_ministry", dict(blocks(party["if"]))["limit"].strip())
        branch = party["if" if pm == "22" else "else"]
        args, = [b for k, b in blocks(branch) if k == "w20c_return_benches_effect"]
        gov = self.members[pm]["group"]
        tallies = {"Conservative": "w20c_opposition_ayes", "Labour": "w20c_opposition_ayes",
                   "Liberal": "w20c_other_ayes"}
        tallies[gov] = fixed
        start = list(active_calls(self.roll["w20c_division_begin_effect"], pm))
        self.assertCountEqual([b.strip() for k, b in start if k == "set_variable"],
                              ["name = $PREFIX$_33 value = 0", f"name = $PREFIX$_{pm} value = $LOYAL$"])
        cursor = [int(scalar(b, "value")) for k, b in start if scalar(b, "name") == "w20c_division_cursor"][-1]
        switch = dict(blocks(dict(blocks(self.roll["w20c_division_store_effect"]))["switch"]))
        draws = []
        for key, body in active_calls(self.benches, pm):
            if key == "save_scope_value_as":
                self.assertEqual("w20c_division_cursor", scalar(body, "name"))
                cursor = int(scalar(body, "value"))
                continue
            self.assertEqual("w20c_parliament_bench_effect", key)
            for _ in range(int(scalar(body, "SEATS"))):
                stored, = [b for k, b in active_calls(switch[str(cursor)], pm) if k == "set_variable"]
                seat = scalar(stored, "name").removeprefix("$PREFIX$_")
                draws.append(seat)
                group = self.members[seat]["group"]
                self.assertEqual("$" + group[:3].upper() + "$", scalar(body, "TALLY"))
                self.assertEqual(tallies[group] if supply else fixed, scalar(args, group[:3].upper()))
                cursor += 1
        self.assertEqual([n for n in self.commons if n != pm], draws)
        if supply:
            peers = [b for k, b in blocks(title) if k == "if"][-1]
            self.assertIn("var:w20c_ayes > 16", dict(blocks(peers))["limit"])
            count = int(scalar(dict(blocks(peers))["else"], "SEATS"))
            self.assertEqual(self.peers, [scalar(switch[str(c)], "name").removeprefix("w20c_vote_")
                                          for c in range(34, 34 + count)])
        else:
            self.assertNotIn("w20c_contents", title)
            self.assertNotRegex(title, r"w20c_motion_(3[4-9]|40)")

    def test_roads_uses_one_family_per_seat(self):
        lords = dict(blocks(self.bill["w20c_bill_lords_effect"]))["if"]
        self.assertIn("var:w20c_bill_ayes > 16", dict(blocks(lords))["limit"])
        result = self.bill["w20c_bill_return_effect"]
        self.assertIn("name = w20c_bill_33 value = 0", result)
        self.assertRegex(result, r"var:w20c_bill_ayes = 16\s*}\s*set_variable = { name = w20c_bill_33 value = 2")
        for pm in ("22", "01", "02"):
            with self.subTest(pm=pm):
                commons = list(active_calls(self.bill["w20c_bill_commons_effect"], pm))
                self.assertEqual(["name = w20c_bill_ayes value = 1", f"name = w20c_bill_{pm} value = 1"],
                                 [b.strip() for k, b in commons if k == "set_variable"])
                for calls, seats_ in ((commons, self.commons), (blocks(lords), self.peers)):
                    actual = [(scalar(b, "SEAT"), scalar(b, "FAMILY")) for k, b in calls
                              if k in ("w20c_bill_ballot_effect", "w20c_bill_pledge_effect")]
                    self.assertEqual([("w20c_bill_" + n, self.titles[n]) for n in seats_ if n != pm], actual)

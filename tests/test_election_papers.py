"""Parliamentary papers distinguish a recorded vote from the current ministry."""

import re
import unittest
from pathlib import Path

from tools.script import blocks, read, scalar


MOD = Path(__file__).resolve().parents[1] / "src/mod"


class ElectionPapersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        events = read(MOD / "events/w20c_parliament_events.txt")
        english = read(MOD / "localization/english/w20c_parliament_l_english.yml")
        cls.text = dict(re.findall(r'^\s*w20c_parliament\.([\w.]+):0 "(.*)"$', english, re.M))
        cls.events = {int(name.split(".")[-1]): body for name, body in blocks(events)}
        cls.desc = {n: dict(blocks(body))["desc"] for n, body in cls.events.items()}

    def routes(self, n):
        """Collect directly triggered descriptions, including first_valid priority."""
        routes = {}
        for key, body in blocks(self.desc[n]):
            parts = blocks(body) if key == "first_valid" else [(key, body)]
            for part, clause in parts:
                if part == "triggered_desc":
                    label = scalar(clause, "desc").removeprefix("w20c_parliament.")
                    routes[label] = dict(blocks(clause))["trigger"]
        return routes

    def test_family_access_does_not_imply_a_vote(self):
        session = self.routes(1)
        for family, member in [("0001.family", "0001.reader"), ("0001.family_acting", "0001.reader_acting")]:
            self.assertLess(list(session).index(family), list(session).index(member))
            self.assertIn("w20c_parliament_observer_trigger = yes", session[family])
            self.assertIn("w20c_elector_trigger = no", session[family])
            self.assertIn("no seat", self.text[family])
        self.assertIn("w20c_premier_found_trigger = yes", session["0001.family"])
        self.assertNotIn("proposer.", self.text["0001.family_acting"])
        self.assertNotIn("As a member", self.text["0001.reader.tt"])
        self.assertIn("w20c_elector_trigger = yes", self.routes(4)["0004.backbench"])
        self.assertIn("w20c_elector_trigger = no", self.routes(4)["0004.family"])

    def test_live_minority_precedes_opening_majority(self):
        session = self.routes(1)
        for current, opening in [("minority", "economy"), ("elected_crown", "alternate")]:
            self.assertLess(list(session).index("0001." + current), list(session).index("0001." + opening))
            self.assertIn("has_variable = w20c_new_house", session["0001." + current])
        self.assertIn("w20c_parliament_premier_trigger = yes", session["0001.minority"])
        self.assertIn("15 Labour, 14 Conservatives, 3 Liberals and the Speaker", self.text["0001.elected"])
        self.assertIn("21 Conservatives, 8 Labour", self.text["0001.late"])
        self.assertIn("19 Unionists", self.text["0001.early"])
        for n in (1, 4):
            routes = self.routes(n)
            self.assertIn("w20c_labour_ministry", routes["0001.labour"])
            self.assertIn("w20c_alternate_ministry", routes["0001.restored_economy"])
            self.assertIn("w20c_new_house", routes["0001.restored"])
            for key, seat in [("labour", "22"), ("restored_economy", "02"), ("restored", "01")]:
                self.assertIn("seat " + seat, self.text["0001." + key])
        self.assertIn("Current ministry", self.text["0004.term"])

    def test_supply_uses_the_recorded_house_and_government(self):
        routes = self.routes(2)
        self.assertIn("NOT = { has_variable = w20c_vote_new_house }", routes["0002.previous"])
        self.assertIn("w20c_vote_labour", routes["0002.labour"])
        self.assertLess(list(routes).index("0002.labour"), list(routes).index("0002.conservative"))
        self.assertNotIn("w20c_labour_ministry", self.desc[2])
        for key, government, opposition in [
            ("0002.labour", ("Labour", "15"), ("Conservatives", "14")),
            ("0002.conservative", ("Conservatives", "14"), ("Labour", "15")),
        ]:
            self.assertIn("has_variable = w20c_vote_new_house", routes[key])
            line = self.text[key].replace(r"\n", " ")
            totals = re.findall(r"(\w+) \[[^\]]*Var\('w20c_(\w+)_ayes'\)[^\]]*\]/(\d+)", line)
            self.assertEqual([(government[0], "government", government[1]),
                              (opposition[0], "opposition", opposition[1]), ("Liberals", "other", "3")], totals)
        self.assertIn("/21", self.text["0002.late"])
        self.assertIn("/19", self.text["0002.early"])

    def test_confidence_labels_only_apply_to_divisions(self):
        routes = self.routes(4)
        for label in ("0004.elected", "0004.previous"):
            self.assertIn("var:w20c_confidence_result < 3", routes[label])
            self.assertIn("has_variable = w20c_motion_new_house", routes[label])
        self.assertIn("NOT = { has_variable = w20c_motion_new_house }", routes["0004.previous"])
        self.assertNotIn("w20c_vote_new_house", self.desc[4])
        for n in (2, 4):
            self.assertNotRegex(self.events[n], r"set_variable|remove_variable|change_variable|add_gold|add_prestige")

    def test_successor_on_both_routes_matches_the_minority_handover(self):
        for n in (3, 5):
            routes = self.routes(n)
            # The House sends for Labour first. A voluntary departure tries the
            # premier's own party first.
            order = ["0003.elected_baldwin", "0003.elected_chamberlain"]
            order.insert(0 if n == 3 else 2, "0003.elected_macdonald")
            self.assertEqual(order + ["0003.elected_acting" if n == 3 else "0005.acting"], list(routes)[:4])
            labour = routes["0003.elected_macdonald"]
            self.assertIn("NOT = { has_variable = w20c_labour_ministry }", labour)
            self.assertIn("w20c_labour_leader_ready_trigger = yes", labour)
            candidates = [(key, routes[key]) for key in order if "macdonald" not in key]
            for key, trigger in candidates:
                self.assertIn("has_variable = w20c_new_house", trigger)
                self.assertIn("Conservative minority", self.text[key])
            for (_, trigger), person in zip(candidates, ("1300000373", "1300000339")):
                self.assertIn("character:" + person, trigger)
                self.assertIn("w20c_parliament_conservative_trigger = yes", trigger)
            self.assertIn("OR = { has_variable = w20c_labour_ministry has_variable = w20c_alternate_ministry }",
                          candidates[0][1])
            self.assertIn("NOT = { has_variable = w20c_alternate_ministry }", candidates[1][1])
        for key in ("0003.resign.tt", "0004.lost", "0004.transition"):
            self.assertNotIn("majority", self.text[key])

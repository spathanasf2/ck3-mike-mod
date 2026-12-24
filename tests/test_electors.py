"""Cross-check the Westminster roster against the opening family records."""
import re
import unittest
from collections import defaultdict

from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.validate import definitions
from tools.westminster import seats


class ElectorFamilies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.members = seats()
        cls.people = {key: person for key, person in definitions(MOD / "history/characters")
                      if re.fullmatch(r"13\d{8}", key)}

    def test_identities(self):
        self.assertEqual(len({row["character_id"] for row in self.members}), 40)
        for row in self.members:
            with self.subTest(seat=row["seat"]):
                person = self.people[row["character_id"]]
                self.assertEqual(scalar(person, "name").casefold(), row["name"].casefold())
                self.assertEqual(scalar(person, "female") == "yes", row["seat"] in {"13", "14", "28"})
        self.assertEqual(scalar(self.people["1300019204"], "father"), "1300000116")
        self.assertEqual(scalar(self.people["1300019235"], "father"), "1300000174")

    def test_separate_families(self):
        houses = dict(definitions(MOD / "common/dynasty_houses"))
        dynasties = dict(definitions(MOD / "common/dynasties"))
        used = set()
        for row in self.members:
            house = scalar(self.people[row["character_id"]], "dynasty_house")
            dynasty = scalar(houses[house], "dynasty")
            self.assertIn(dynasty, dynasties)
            self.assertNotIn(dynasty, used, row["name"])
            used.add(dynasty)

    def test_new_dynasties_have_distinct_arms(self):
        dynasties = dict(blocks(read(MOD / "common/dynasties/02_w20c_electors.txt")))
        arms = list(blocks(read(MOD / "common/coat_of_arms/coat_of_arms/92_w20c_electors.txt")))
        self.assertCountEqual([key for key, _ in arms], dynasties.keys())
        symbols = set()
        for key, body in arms:
            with self.subTest(dynasty=key):
                self.assertRegex(scalar(body, "pattern"), r"^pattern_\w+\.dds$")
                emblem = dict(blocks(body))["colored_emblem"]
                texture = scalar(emblem, "texture")
                self.assertRegex(texture, r"^ce_\w+\.dds$")
                self.assertNotIn(texture, symbols)
                symbols.add(texture)

    def test_family_titles(self):
        titles = dict(definitions(MOD / "common/landed_titles"))
        held = defaultdict(list)
        for key, body in definitions(MOD / "history/titles"):
            history = dict(blocks(body))
            entry = history.get("1929.1.1", history.get("1901.1.1", ""))
            held[scalar(entry, "holder")].append((key, entry))
            if key.startswith("c_nf_w20c_westminster_"):
                self.assertEqual(set(history), {"1929.1.1"})
        for row in self.members:
            with self.subTest(seat=row["seat"]):
                records = held[row["character_id"]]
                self.assertEqual(len(records), 1)
                key, entry = records[0]
                self.assertTrue(key.startswith("c_nf_w20c_"))
                self.assertEqual(scalar(titles[key], "capital"), "c_middlesex")
                self.assertEqual(scalar(titles[key], "dlc_feature"), "roads_to_power")
                self.assertEqual(scalar(entry, "liege"), "e_britannia")
                self.assertEqual(scalar(entry, "government"), "administrative_government")
                self.assertIn("noble_family_succession_law", dict(blocks(entry))["succession_laws"])

    def test_new_family_labels(self):
        labels = read(MOD / "localization/english/02_w20c_electors_l_english.yml")
        entries = re.findall(r'(?m)^\s+(\w+):0 "([^"]+)"$', labels)
        expected = {}
        for row in self.members:
            if row["character_id"].startswith("13000192"):
                suffix = "w20c_westminster_" + row["seat"]
                expected["dynn_" + suffix] = "Dynasty of " + row["name"]
                expected["house_" + suffix] = expected["c_nf_" + suffix] = "House of " + row["name"]
        self.assertCountEqual(entries, expected.items())

import re
import unittest
from datetime import date

from tools.royal_probe import check, generate, profiles
from tools.script import blocks, read, scalar
from tools.validate import SOURCE, YEARS, definitions


MOD = SOURCE / "mod"


class RoyalStandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets = {year: profiles(MOD, year) for year in YEARS}
        cls.houses = {key: "dynasty:" + scalar(body, "dynasty")
                      for key, body in definitions(MOD / "common/dynasty_houses")}

    def test_dated_cards_follow_dynasty_even_for_shared_branches(self):
        changed = dict.fromkeys(YEARS, 0)
        for _, bookmark in definitions(MOD / "common/bookmarks/bookmarks"):
            year = int(scalar(bookmark, "start_date").split(".")[0])
            targets = self.targets[year]
            for kind, body in blocks(bookmark):
                if kind != "character":
                    continue
                dynasty = self.houses[scalar(body, "dynasty_house")]
                person = "character:" + scalar(body, "history_id")
                expected = targets.get(dynasty, {}).get("SPLENDOR", 1)
                self.assertEqual(int(scalar(body, "dynasty_splendor_level")), expected,
                                 (year, dynasty, person))
                self.assertEqual(person in targets, dynasty in targets, (year, person))
                changed[year] += dynasty in targets
        self.assertEqual(changed, {1901: 34, 1929: 34})

    def test_profiles_are_live_and_bounded(self):
        people = dict(blocks(read(MOD / "history/characters/00_w20c_people.txt")))
        for year, targets in self.targets.items():
            alive = {}
            start = date(year, 1, 1)
            for key, body in people.items():
                house = scalar(body, "dynasty_house")
                born = None
                for day, event in sorted((date(*map(int, stamp.split("."))), event)
                                         for stamp, event in blocks(body) if stamp[0].isdigit()):
                    if day > start:
                        break
                    if scalar(event, "birth") == "yes":
                        born = day
                    if scalar(event, "death") == "yes":
                        born = None
                    house = scalar(event, "dynasty_house", house)
                if born:
                    alive["character:" + key] = (self.houses[house], born)
            living_lines = {line for line, _ in alive.values()}
            for key, profile in targets.items():
                if key.startswith("dynasty:"):
                    self.assertIn(key, living_lines)
                    self.assertIn(profile["SPLENDOR"], range(3, 10))
                    self.assertEqual(profile["FAMILY_PRESTIGE"], profile["SPLENDOR"] * 50)
                    self.assertTrue(0 < profile["RENOWN"] <= 450)
                else:
                    self.assertIn(key, alive)
                    self.assertTrue(0 < profile["PRESTIGE"] <= 1600)
                    self.assertIn(profile["FAME"], range(1, 5))
                    if alive[key][1] > date(year - 16, 1, 1):
                        self.assertEqual(profile["FAME"], 1)

    def test_exile_and_succession(self):
        early, late = self.targets[1901], self.targets[1929]
        for key, first, second in [("dynasty:1300011002", 8, 8),
                                   ("dynasty:1300011006", 9, 8),
                                   ("dynasty:1300011013", 8, 7)]:
            self.assertEqual((early[key]["SPLENDOR"], late[key]["SPLENDOR"]), (first, second))
            if first > second:
                self.assertLess(late[key]["RENOWN"], early[key]["RENOWN"])
        george = "character:1300000259"
        self.assertLess(early[george]["PRESTIGE"], late[george]["PRESTIGE"])
        for key in ("character:1300000402", "character:1300000326", "character:1300000347"):
            self.assertNotIn(key, late)

    def test_probe_detects_failures_missing_and_duplicate_observations(self):
        for year in YEARS:
            source = generate(MOD, year)
            self.assertIn("w20c_royal_probe", dict(blocks(source)))
            lines = re.findall(r'"(W20C_ROYAL [^"]+ pass)"', source)
            self.assertEqual(check(MOD, year, "\n".join(lines)), [])
            lines[0] = lines[0].replace(" pass", " fail")
            lines[1] = lines[2]
            self.assertEqual(len(check(MOD, year, "\n".join(lines))), 3)


if __name__ == "__main__":
    unittest.main()

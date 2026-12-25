"""Check the researched people, houses and state names against the runtime files."""
import re
import unittest

from tools import people, realms
from tools.forms import WORDS
from tools.script import blocks, read, scalar


class PeopleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roster, cls.fresh = people.table("people.csv"), people.table("newcomers.csv")
        cls.houses = {r["house"]: r for r in people.table("houses.csv")}
        cls.history = {}
        for path in [*people.EDITED, realms.RULERS, people.NEWCOMERS]:
            cls.history.update({k: b for k, b in blocks(read(path)) if k.startswith("13")})

    def test_runtime_files_match_the_tables(self):
        for path, text in people.outputs(realms.build()[1]).items():
            self.assertEqual(text, read(path), path.name)

    def test_everyone_is_researched(self):
        for r in self.roster + self.fresh:
            body = self.history[r["id"]]
            self.assertEqual(r["house"], scalar(body, "dynasty_house"), r["id"])
            self.assertEqual(6, len(r["skills"].split()), r["id"])
            self.assertTrue(r["reason"] and r["source"].startswith("http"), r["id"])
            self.assertEqual(1, body.count("w20c_full_name"), r["id"])
            schooling = re.findall(r"education_\w+", r["traits"] + r["later"])
            born, died = (people.day(re.search(rf"([\d.]+) = \{{\s*{word}", body)[1]) for word in ("birth", "death"))
            grown = died > (born[0] + 16, *born[1:])
            self.assertEqual(int(grown), len(schooling), (r["id"], schooling))

    def test_traits_never_repeat_or_come_after_death(self):
        for r in self.roster + self.fresh:
            traits = re.findall(r"trait = (\w+)", self.history[r["id"]])
            self.assertEqual(len(traits), len(set(traits)), r["id"])
            death = re.search(r"([\d.]+) = \{\s*death", self.history[r["id"]])[1]
            for entry in filter(str.strip, r["later"].split(";")):
                self.assertLess(people.day(entry.split()[0]), people.day(death), r["id"])

    def test_house_names_are_plain_family_names(self):
        for r in self.houses.values():
            self.assertNotRegex(r["name"], r"House of|Dynasty of|branch|family|[(),/]", r["house"])

    def test_the_spanish_king_is_a_bourbon(self):
        house = {r["id"]: self.houses[r["house"]] for r in self.roster if r["house"]}
        for person, name, dynasty in (("1300000014", "Bourbon", "329"), ("1300000071", "Habsburg-Lorraine", "664"),
                                      ("1300000193", "Hohenzollern", "12476"), ("1300000145", "Yamato", "japanese_yamato")):
            self.assertEqual((name, dynasty), (house[person]["name"], house[person]["dynasty"]))

    def test_newcomers_have_a_court_while_they_live(self):
        office = {r["holder"] for r in realms.table("provinces.csv")}
        for r in self.fresh:
            self.assertTrue(r["court_1901"] or r["court_1929"] or r["id"] in office, r["key"])
            for y in people.YEARS:
                if r[f"court_{y}"]:
                    self.assertTrue(people.day(r["birth"]) < (y, 1, 1) <= people.day(r["death"]), (r["key"], y))
                    self.assertRegex(self.history[r["id"]], rf"{y}\.1\.1 = \{{ employer = \d+ \}}")

    def test_state_names_read_well(self):
        rows = realms.table("forms.csv")
        words = read(realms.MOD / WORDS)
        for r in rows:
            self.assertTrue(r["name"] and r["ruler"] and r["ruler_f"], r["title"])
            self.assertFalse(r["name"].lower().startswith("the "), r["title"])
        self.assertIn("e_anatolia", words)
        known = {(r["title"], r["year"]): (r["the"], r["realm"], r["name"], r["ruler"]) for r in rows}
        self.assertEqual(("yes", "", "Ottoman Empire", "Sultan"), known["e_anatolia", "1901"])
        self.assertEqual(("", "Empire", "Japan", "Emperor"), known["e_japan", "1929"])


if __name__ == "__main__":
    unittest.main()

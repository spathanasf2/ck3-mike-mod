"""Every culture must know what its people knew at each start, and CK3 must be able to read it."""
import re
import unittest
from collections import Counter
from datetime import date

from tools import industry_history as tool
from tools.script import blocks, read

OPEN = 74                                   # CK3's ordinary innovations, by era 15, 20, 19 and 20


def entries(text):
    """(day, joins, innovations) in the order of the file."""
    for when, body in blocks(text):
        lines = re.findall(r"(\w+)\s*=\s*(\w+)", body)
        yield tool.day(when), [k for v, k in lines if v == "join_era"], [k for v, k in lines if v == "discover_innovation"]


class IndustryHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = tool.outputs()
        cls.texts = {p.stem: read(p) for p in sorted(tool.HISTORY.glob("*.txt"))}
        cls.rules = {r["innovation"]: r for r in tool.table("medieval_innovations.csv")}
        cls.peoples = {r["culture"]: r for r in tool.table("peoples.csv")}
        cls.rows = tool.table("adoption.csv")
        cls.counties = tool.county_cultures()
        cls.era = {**{k: r["era"] for k, r in cls.rules.items()},
                   **{tool.PREFIX + k: tool.EARLY_ERA for k in tool.EARLY}, **{tool.PREFIX + k: tool.LATE_ERA for k in tool.LATE}}

    def test_files_are_in_step_with_the_tables(self):
        self.assertEqual({p.stem for p in self.outputs if p.suffix == ".txt"}, self.texts.keys())
        for path, text in self.outputs.items():
            self.assertEqual(text, read(path), f"Run python -m tools.industry_history --write ({path.name})")

    def test_every_living_culture_has_a_file(self):
        self.assertEqual(len(self.counties), len(tool.table("counties.csv", tool.MAP)))
        self.assertLessEqual(set(self.counties.values()), self.texts.keys())
        self.assertEqual({c for c, r in self.peoples.items() if r["has"] == "land"}, set(self.counties.values()))
        people = set()
        for path in sorted((tool.MOD / "history/characters").glob("*.txt")):
            if "consolidated" not in path.name:     # that file holds CK3's own dead as well
                people |= set(re.findall(r'^\s*culture\s*=\s*"?(\w+)', read(path), re.M))
        self.assertLessEqual(people, self.texts.keys())

    def test_ck3_can_read_every_file(self):
        for path in tool.HISTORY.glob("*.txt"):
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"), path.name)
            self.assertNotIn(b"\r", data, path.name)
            self.assertIsNone(re.search(rb"^ ", data, re.M), path.name)
        for culture, text in self.texts.items():
            for _, body in blocks(text):
                self.assertRegex(body, r"\A\n(\t(join_era|discover_innovation) = \w+\n)+\Z", culture)

    def test_eras_follow_one_another_and_nothing_comes_too_soon(self):
        order = list(tool.ERAS)
        for culture, text in self.texts.items():
            reached, known, before = 0, set(), date(1, 1, 1)
            for when, joins, found in entries(text):
                self.assertGreater(when, before, f"{culture}: dates out of order or given twice")
                before = when
                self.assertLessEqual(len(joins), 1, f"{culture} {when}")
                for era in joins:
                    self.assertEqual(order[reached + 1], era, f"{culture} {when}")
                    self.assertGreaterEqual(when.year, tool.ERAS[era], f"{culture} {when}")
                    reached += 1
                for key in found:
                    self.assertIn(key, self.era, culture)
                    self.assertNotIn(key, known, f"{culture}: {key} twice")
                    self.assertLessEqual(order.index(self.era[key]), reached, f"{culture}: {key} before its era")
                    known.add(key)

    def test_dates_belong_to_one_start_or_the_other(self):
        for culture, text in self.texts.items():
            for when, _, _ in entries(text):
                self.assertTrue(when <= date(1900, 12, 31) or date(1901, 1, 2) <= when <= date(1928, 12, 31), f"{culture} {when}")

    def test_the_whole_middle_ages_are_known_before_the_steam_engine(self):
        ordinary = {k for k, r in self.rules.items() if r["rule"] == "all"}
        self.assertEqual(OPEN, len(ordinary))
        self.assertEqual([15, 20, 19, 20], [Counter(self.rules[k]["era"] for k in ordinary)[e] for e in tool.MEDIEVAL])
        for culture, text in self.texts.items():
            known = set()
            for when, joins, found in entries(text):
                if tool.EARLY_ERA in joins:
                    break
                known.update(found)
            self.assertLessEqual(ordinary, known, culture)
            self.assertEqual(set(tool.MEDIEVAL), set(tool.state(text, 1901)[0]) - {tool.EARLY_ERA, tool.LATE_ERA}, culture)

    def test_ck3s_own_dates_are_kept(self):
        own = {}
        for r in tool.table("ck3_culture_history.csv"):
            own.setdefault(r["file"], []).append(r)
        for culture, text in self.texts.items():
            mine = {when: (joins, found) for when, joins, found in entries(text)}
            for r in own.get(culture, own.get(self.peoples[culture]["heritage"], [])):
                kept = [k for k in r["innovations"].split() if self.rules[k]["rule"] == "all"]
                if kept or r["era"]:
                    joins, found = mine[tool.day(r["date"])]
                    self.assertEqual(r["era"].split(), joins, culture)
                    self.assertLessEqual(set(kept), set(found), culture)

    def test_no_lock_and_no_dlc_can_stop_an_innovation(self):
        locks = tool.Locks(self.counties, {c: r["heritage"] for c, r in self.peoples.items()})
        for r in self.rules.values():
            self.assertTrue(r["rule"] in ("all", "never") or r["lock"].split()[0] in ("region", "heritage"), r["innovation"])
        for culture, text in self.texts.items():
            for key in tool.state(text, 1929)[1]:
                rule = self.rules.get(key)
                if rule and rule["rule"] != "all":
                    self.assertNotEqual("never", rule["rule"], f"{culture}: {key}")
                    self.assertTrue(locks.open(rule, culture), f"{culture} does not meet the lock of {key}")
        raiding = {"innovation_longboats", "innovation_african_canoes", "innovation_reconquista", "innovation_ghilman"}
        self.assertEqual({"never"}, {self.rules[k]["rule"] for k in raiding})

    def test_the_han_get_tea_culture_by_script(self):
        action = {k: " ".join(v.split()) for k, v in blocks(read(tool.MOD / "common/on_action/09_w20c_tea_culture.txt"))}
        self.assertEqual("on_actions = { w20c_tea_culture }", action["on_game_start"])
        self.assertIn("culture:han = { tgp_silk_road_innovation_setup_add_effect = { INNOVATION = tea_culture } }", action["w20c_tea_culture"])
        self.assertIn("OR = { has_tgp_dlc_trigger = yes has_gdp_dlc_trigger = yes }", action["w20c_tea_culture"])
        self.assertEqual("never", self.rules["innovation_tea_culture"]["rule"])     # so the history files leave it out

    def test_the_gate_and_the_floor(self):
        for culture, text in self.texts.items():
            for year, floor in tool.FLOOR.items():
                era, early, late = tool.score(text, year)
                self.assertIn(era, (tool.EARLY_ERA, tool.LATE_ERA), f"{culture} {year}")
                self.assertGreaterEqual(early, floor, f"{culture} {year}")
                self.assertEqual(early >= tool.GATE, era == tool.LATE_ERA, f"{culture} {year}")
                self.assertFalse(late and era != tool.LATE_ERA, f"{culture} {year}")

    def test_the_files_say_what_the_table_says(self):
        marks = tool.adoption()
        for culture, text in self.texts.items():
            mine = marks[self.peoples[culture]["people"]]
            for year, start in tool.STARTS.items():
                known = {k[len(tool.PREFIX):] for k in tool.state(text, year)[1] if k.startswith(tool.PREFIX)}
                self.assertEqual({k for k in tool.EARLY if k in mine and mine[k] <= start}, known & set(tool.EARLY), f"{culture} {year}")
                due = {k for k in tool.LATE if k in mine and mine[k] <= start}
                self.assertEqual(due if tool.LATE_ERA in tool.state(text, year)[0] else set(), known & set(tool.LATE), f"{culture} {year}")

    def test_every_mark_says_what_it_rests_on(self):
        for r in self.rows:
            name = f"{r['people']}: {r['innovation']}"
            self.assertIn(r["basis"], ("source", "no checked source", "floor"), name)
            self.assertIn(r["year_from"], ("checked", "from memory", "estimated"), name)
            self.assertEqual(r["basis"] == "source", r["source"].startswith("http") or r["source"] == "evidence.csv", name)
            self.assertTrue(r["evidence"].endswith("."), name)
            self.assertLessEqual(tool.day(r["since"]), date(1928, 12, 31), name)
        # The floor lifts only peoples who would stand below it, and only as far as it must.
        for people in {r["people"] for r in self.rows}:
            lifted = [r for r in self.rows if r["people"] == people and r["basis"] == "floor"]
            for year, before in ((1901, None), (1929, tool.STARTS[1901])):
                if any(before is None or tool.day(r["since"]) > before for r in lifted if tool.day(r["since"]) <= tool.STARTS[year]):
                    due = [r for r in self.rows if r["people"] == people and r["innovation"] in tool.EARLY
                           and tool.day(r["since"]) <= tool.STARTS[year]]
                    self.assertEqual(tool.FLOOR[year], len(due), f"{people} {year}")

    def test_what_everybody_knows(self):
        known = {c: {y: set(tool.state(t, y)[1]) for y in tool.STARTS} for c, t in self.texts.items()}
        has = lambda culture, key, year: tool.PREFIX + key in known[culture][year]
        for key in ("aeroplanes", "tanks", "trench_warfare", "wireless", "mass_production"):
            self.assertFalse([c for c in known if has(c, key, 1901)], key)
        for key in ("national_conscription", "general_staff"):
            self.assertFalse(has("english", key, 1901))
            self.assertTrue(has("english", key, 1929) and has("saxon", key, 1901))
        self.assertTrue(has("french", "quick_firing_artillery", 1901))
        self.assertFalse(has("saxon", "quick_firing_artillery", 1901))
        for culture, first, second in (("german", True, True), ("japanese", True, True), ("han", False, True), ("bengali", False, False),
                                       ("bodpa", False, False), ("hausa", False, False)):
            self.assertEqual((first, second), tuple(tool.score(self.texts[culture], y)[0] == tool.LATE_ERA for y in tool.STARTS), culture)

    def test_the_tables_cover_every_county(self):
        rows = self.outputs[tool.COUNTIES_TABLE].splitlines()
        self.assertEqual(len(self.counties) + 1, len(rows))
        self.assertEqual(len(self.peoples) + 1, len(self.outputs[tool.CULTURES_TABLE].splitlines()))


if __name__ == "__main__":
    unittest.main()

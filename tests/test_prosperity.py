"""Every county has a sensible prosperity on both dates, and it reaches the packaged history."""
from pathlib import Path
import re
from statistics import mean
import unittest

from tools import prosperity
from tools.script import blocks, read, scalar
from tools.validate import ROOT

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game")
MOD = ROOT / "src/mod"
HISTORY = MOD / "history/titles/00_w20c_consolidated_title_history.txt"


class CountyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r["county"]: r for r in prosperity.table(prosperity.FOLDER / "prosperity.csv")}
        cls.values = prosperity.values()
        cls.groups = prosperity.averages()

    def average(self, state, year):
        return mean(self.groups[state, year])

    def test_the_table_follows_from_its_sources(self):
        self.assertEqual(prosperity.draft(), list(self.rows.values()), "Run python -m tools.prosperity --write")
        self.assertEqual("\ufeff" + prosperity.guide(), prosperity.GUIDE.read_text(encoding="utf-8"))

    def test_every_county_has_a_value_and_a_reason(self):
        counties = {r["county"] for r in prosperity.table(prosperity.MAP / "counties.csv")}
        self.assertEqual(3549, len(counties))
        self.assertEqual(counties, set(self.rows))
        for c, r in self.rows.items():
            self.assertTrue(r["reason"], c)
            for y in prosperity.YEARS:
                self.assertTrue(1 <= self.values[y][c] <= 100, c)

    def test_every_source_row_names_its_basis(self):
        for r in prosperity.table(prosperity.FOLDER / "prosperity_incomes.csv") + prosperity.table(prosperity.FOLDER / "prosperity_regions.csv"):
            self.assertTrue(r["basis"].endswith("."), r)

    def test_the_levels_lie_where_history_puts_them(self):
        early, late = self.values[1901], self.values[1929]
        for c in ("c_middlesex", "c_lancashire", "c_dortmund", "c_ile_de_france", "c_berlin", "c_hamburg"):
            self.assertTrue(80 <= early[c] <= 100, c)
        for state, low, high in (("Britain", 55, 70), ("Germany", 45, 65), ("France", 40, 60), ("Belgium", 55, 75), ("Italy", 30, 45),
                                 ("Spain", 25, 40), ("Austria-Hungary", 25, 45), ("Japan", 25, 40), ("China", 5, 20),
                                 ("Britain, colonies", 5, 20), ("France, colonies", 5, 20), ("Netherlands, colonies", 5, 20)):
            self.assertTrue(low <= self.average(state, 1901) <= high, (state, self.average(state, 1901)))
        for state in ("Germany", "Italy", "Japan", "Sweden", "France"):
            self.assertTrue(12 <= self.average(state, 1929) - self.average(state, 1901) <= 25, state)
        for ruined in ("c_yperen", "c_verdun", "c_clermont", "c_ionia", "c_messina"):       # no richer than before the war
            self.assertLessEqual(late[ruined], early[ruined] + 1, ruined)

    def test_states_stand_in_the_order_of_their_incomes(self):
        for order, year in ((("Britain", "Germany", "Italy", "Russia / Soviet Union", "China"), 1901),
                            (("Belgium", "France", "Italy", "Poland", "Russia / Soviet Union", "China"), 1929)):
            levels = [self.average(s, year) for s in order]
            self.assertEqual(sorted(levels, reverse=True), levels, order)

    def test_the_counties_add_up_to_their_state(self):
        # A state of farmland and cities must come out near the figure for the whole country.
        incomes = {r["key"]: r for r in prosperity.table(prosperity.FOLDER / "prosperity_incomes.csv")}
        for state, key in (("Britain", "GBR"), ("Germany", "DEU"), ("France", "FRA"), ("Belgium", "BEL"), ("Italy", "ITA"),
                           ("Spain", "ESP"), ("Portugal", "PRT"), ("Sweden", "SWE"), ("Japan", "JPN"), ("Greece", "GRC"),
                           ("Poland", "POL"), ("Czechoslovakia", "CSK"), ("Yugoslavia", "YUG"), ("Hungary", "HUN")):
            for y in prosperity.YEARS:
                if (state, y) in self.groups:
                    own = prosperity.level(float(incomes[key][f"income_{y}"]), float(incomes[key][f"industry_{y}"]))
                    self.assertLess(abs(self.average(state, y) - own), 8, (state, y))

    def test_no_cliffs_inside_a_state(self):
        # Farmland may lie far below a great city or an oilfield beside it, but nothing else.
        kinds = {r["county"]: r["kind"] for r in prosperity.table(prosperity.FOLDER / "prosperity_places.csv")}
        steep = list(prosperity.steep(40))
        self.assertLess(len(steep), 30)
        for _, rich, a, poor, b in steep:
            self.assertIn(kinds.get(rich), ("great city", "great industry", "oil"), (rich, a, poor, b))
            self.assertLess(a - b, 50, (rich, poor))

    def test_a_fixed_row_stays(self):
        rows = [dict(r) for r in self.rows.values()]
        rows[0].update(fixed="yes", prosperity_1901="77", reason="by hand")
        original = prosperity.table
        prosperity.table = lambda path: rows if path.name == "prosperity.csv" else original(path)
        try:
            self.assertEqual(rows[0], prosperity.draft()[0])
        finally:
            prosperity.table = original


class HistoryTests(unittest.TestCase):
    def test_both_dates_reach_every_county_and_nothing_else(self):
        source = read(HISTORY)
        output = prosperity.render(source)
        before, after, found = dict(blocks(source)), dict(blocks(output)), prosperity.values()
        self.assertEqual(list(before), list(after))
        for title, body in after.items():
            added = [f" change_prosperity_level = {found[y][title]} " for y in prosperity.YEARS] if title in found[1901] else []
            self.assertEqual(added, [entry for _, entry in list(blocks(body))[:len(added)]], title)
            self.assertEqual(list(blocks(before[title])), list(blocks(body))[len(added):], title)
        # The tools read a title as date -> entry. The last entry of a date wins, so they still see the holder.
        self.assertEqual("1300000190", scalar(dict(blocks(after["c_middlesex"]))["1901.1.1"], "holder"))

    def test_a_missing_county_is_an_error(self):
        entry = "c_one = {\n\t1901.1.1 = {\n\t\tholder = 1\n\t}\n}\n"
        found = {1901: {"c_one": 7}, 1929: {"c_one": 9}}
        self.assertTrue(prosperity.render(entry, found).startswith(
            "c_one = {\n\t1901.1.1 = { change_prosperity_level = 7 }\n\t1929.1.1 = { change_prosperity_level = 9 }\n\t1901.1.1 = {\n"))
        with self.assertRaises(ValueError):
            prosperity.render(entry.replace("c_one", "c_two"), found)

    @unittest.skipUnless(GAME.is_dir(), "needs an installed CK3")
    def test_ck3_writes_it_the_same_way(self):
        native = re.sub(r"#[^\n]*", "", read(GAME / "history/titles/k_england.txt"))
        self.assertRegex(native, r"(?s)c_middlesex = \{\s*867\.1\.1 = \{ change_prosperity_level = \d+ \}")

    def test_the_generated_history_stays_free_of_it(self):
        self.assertNotIn("change_prosperity_level", read(HISTORY))

    def test_packaging_calls_it(self):
        self.assertIn("prosperity.render(render_titles(", read(ROOT / "tools/build.py"))


@unittest.skipUnless((MOD / "common/defines/zz_w20c_control.txt").is_file(), "county control is not raised")
class ControlTests(unittest.TestCase):
    """Only for the choice to raise control. Until the owner takes it, the three files stay out."""
    RISE = 15

    def test_the_money_was_lowered_with_it(self):
        rows = {r["key"]: r["value"] for r in prosperity.table(prosperity.FOLDER / "economy_defines.csv")}
        self.assertLessEqual(float(rows["TAX_AT_MAX_COUNTY_PROSPERITY"]), 3.5, "Higher control and the full tax number together make everybody too rich")
        self.assertLessEqual(float(rows["COUNTY_INCOME_POWER_FACTOR"]), 28)
        for part in ("script_values", "modifiers"):
            self.assertTrue((MOD / "common" / part / "zz_w20c_control.txt").is_file(), "The three files belong together")

    def test_every_fixed_limit_rises_with_control(self):
        defines = dict(blocks(read(MOD / "common/defines/zz_w20c_control.txt")))["NCounty"]
        self.assertEqual(35 + self.RISE, int(scalar(defines, "COUNTY_CONTROL_DEFAULT_BASELINE")))
        limits = dict(re.findall(r"(?m)^(\w+) = (\d+)$", read(MOD / "common/script_values/zz_w20c_control.txt")))
        self.assertEqual({"high_county_control_faction_threshold": "90", "low_county_control": "39",
                          "medium_county_control": "45", "low_county_control_limit": "45"}, limits)

    @unittest.skipUnless(GAME.is_dir(), "needs an installed CK3")
    def test_ck3_still_has_the_values_these_replace(self):
        defines = dict(blocks(read(GAME / "common/defines/00_defines.txt")))["NCounty"]
        self.assertEqual("35", scalar(defines, "COUNTY_CONTROL_DEFAULT_BASELINE"))
        folder = GAME / "common/script_values"
        native = read(folder / "00_county_control_values.txt") + read(folder / "00_faction_values.txt")
        for name, value in re.findall(r"(?m)^(\w+) = (\d+)$", read(MOD / "common/script_values/zz_w20c_control.txt")):
            self.assertEqual(int(value) - self.RISE, int(re.search(rf"(?m)^{name} = (\d+)", native)[1]), name)
        self.assertIn("county_base_modifier", dict(blocks(read(GAME / "common/modifiers/00_county_modifiers.txt"))))


if __name__ == "__main__":
    unittest.main()

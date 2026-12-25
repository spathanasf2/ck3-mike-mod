"""The money of the industrial age: the tables, the files made from them, and what they should lead to."""
from pathlib import Path
import re
import unittest

from tools import industry_model as model, industry_prices as prices
from tools.script import blocks, read

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game")
ERAS = prices.MOD / "common/culture/eras/01_w20c_eras.txt"


class PriceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps = prices.table("price_steps.csv")
        cls.text = read(prices.PRICES)
        cls.defines = {k: dict(re.findall(r"(?m)^\t(\w+) = (.+)$", b)) for k, b in blocks(read(prices.DEFINES))}

    def test_the_defines_are_those_of_the_table(self):
        self.assertEqual(prices.defines(), read(prices.DEFINES), "Run python -m tools.industry_prices --write")
        rows = prices.table("economy_defines.csv")
        self.assertEqual(len(rows), sum(map(len, self.defines.values())))
        for r in rows:
            self.assertEqual(r["value"], self.defines[r["block"]][r["key"]])
            self.assertTrue(r["why"])

    @unittest.skipUnless(GAME.is_dir(), "needs an installed CK3")
    def test_every_value_is_ck3s_own_with_two_steps_more(self):
        self.assertEqual([], prices.stale(GAME))
        for path, text in prices.outputs(GAME).items():
            self.assertEqual(text, read(path), f"Run python -m tools.industry_prices --write ({path.name})")

    def test_the_file_replaces_single_values_only(self):
        keys = re.findall(r"(?m)^(\w+) = ", self.text)
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual({r["value"] for r in self.steps} | {"w20c_rising_purse_value"}, set(keys))
        self.assertEqual(self.text.count("{"), self.text.count("}"))
        self.assertGreater(prices.PRICES.name, "tgp_values.txt")         # CK3 reads the files in this order

    def test_each_ladder_asks_for_the_latest_era_first(self):
        values = dict(blocks(self.text))
        for r in self.steps:
            if r["shape"] != "ladder":
                continue
            body = values[r["value"]]
            order = re.findall(r"\b(culture_era_\w*?(?:industrial|medieval))\b(?!_)", re.sub(r"desc = \S+", "", body))
            for i, era in enumerate(order):
                if era == prices.LAST:
                    self.assertEqual([prices.LATE, prices.EARLY], order[i - 2:i], r["value"])
            self.assertEqual(order.count(prices.LAST), order.count(prices.LATE), r["value"])
            old = float(re.search(r"(?:multiply|add|value)\s*=\s*([\d.]+)\s*(?:desc|\})", body.split(prices.LAST, 1)[1])[1])
            self.assertLess(old, float(r["early"]), r["value"])
            self.assertLess(float(r["early"]), float(r["late"]), r["value"])

    def test_burghers_do_not_rise_because_counties_grew_rich(self):
        for name in ("min", "rich", "join"):
            value = re.search(rf"(?m)^burgher_faction_{name}_prosperity_value = (\d+)$", self.text)[1]
            self.assertGreater(int(value), 100)

    def test_a_rising_gets_what_its_soldiers_cost_more(self):
        levy = next(r for r in prices.table("era_prices.csv") if r["modifier"] == "levy_maintenance")
        purse = dict(blocks(self.text))["w20c_rising_purse_value"]
        self.assertIn(f"multiply = {float(levy['late_total']):g}", purse)
        self.assertIn(f"multiply = {float(levy['early_total']):g}", purse)
        action = dict(blocks(read(prices.MOD / "common/on_action/08_w20c_risings.txt")))
        words = {k: " ".join(v.split()) for k, v in action.items()}
        self.assertEqual("on_actions = { w20c_rising_purse }", words["on_war_started"])
        parts = {k: " ".join(v.split()) for k, v in blocks(action["w20c_rising_purse"])}
        kinds = " ".join(f"is_leading_faction_type = {k}" for k in sorted(prices.PURSES, key=("peasant_faction", "escalated_peasant_faction", "populist_faction").index))
        self.assertEqual(f"scope:attacker = {{ OR = {{ {kinds} }} culture ?= {{ has_cultural_era_or_later = {prices.EARLY} }} }}", parts["trigger"])
        # One gift for each county of the rising, as CK3 does it in on_war_start of the faction
        self.assertEqual("scope:attacker = { save_temporary_scope_as = w20c_rising_leader joined_faction ?= { every_faction_county_member = { "
                         "scope:w20c_rising_leader = { add_gold = w20c_rising_purse_value } } } }", parts["effect"])

    @unittest.skipUnless(GAME.is_dir(), "needs an installed CK3")
    def test_ck3_still_gives_the_purses_that_we_add_to(self):
        for faction, name in (("peasant_faction", "00_peasant_faction_new.txt"), ("populist_faction", "00_populist_faction.txt"),
                              ("escalated_peasant_faction", "00_populist_faction.txt")):
            start = dict(blocks(dict(blocks(read(GAME / "common/factions" / name)))[faction]))["on_war_start"]
            self.assertIn(f"every_faction_county_member = {{ root.faction_leader = {{ add_gold = {prices.PURSES[faction]} }} }}", " ".join(start.split()))

    def test_the_words_for_wages_exist(self):
        words = read(prices.ENGLISH)
        for key in set(re.findall(r"desc = (\w+w20c\w+)", self.text)):
            self.assertIn(f" {key}:0 ", words)

    @unittest.skipUnless(ERAS.is_file(), "the eras are not in the mod yet")
    def test_the_eras_carry_the_prices_of_the_table(self):
        eras = {k: "".join(t for n, t in blocks(b) if n in ("character_modifier", "province_modifier")) for k, b in blocks(read(ERAS))}
        for r in prices.table("era_prices.csv"):
            early, late = (float((re.search(rf"\b{r['modifier']} = (\S+)", eras[e]) or (0, 0))[1]) for e in (prices.EARLY, prices.LATE))
            self.assertAlmostEqual(float(r["early_total"]), early, msg=r["modifier"])
            self.assertAlmostEqual(float(r["late_total"]), early + late, msg=r["modifier"])
        for body in eras.values():
            self.assertNotIn("army_maintenance_mult", body)     # it would strike regiments a second time


    def test_the_guide_to_prosperity_counts_with_the_same_number(self):
        from tools import prosperity
        self.assertEqual(model.define("TAX_AT_MAX_COUNTY_PROSPERITY"), prosperity.TAX_AT_BEST,
                         "Set TAX_AT_BEST in tools/prosperity.py and run it with --write")


class ModelTests(unittest.TestCase):
    """Needs the counties, the innovations and the culture history of the industrial age."""

    @classmethod
    def setUpClass(cls):
        cls.now = {y: model.World(y, industry=False) for y in model.YEARS}
        cls.then = {y: model.World(y) for y in model.YEARS}

    def test_the_model_repeats_the_measured_world(self):
        """Incomes in a test save of 0.1.38, 1 January 1902."""
        for title, income in (("e_britannia", 24.5), ("e_france", 15.4), ("e_germany", 12.8), ("e_russia", 11.6),
                              ("e_italy", 12.3), ("h_china", 21.3), ("e_persia", 25.3), ("e_anatolia", 57.6)):
            self.assertAlmostEqual(1, self.now[1901].war(title)[0] / income, delta=.3, msg=title)
        self.assertAlmostEqual(1.76, model.median(self.now[1901].rank("c")), delta=.4)

    def test_nobody_grows_poorer_and_colonies_lag_behind(self):
        for y in model.YEARS:
            rise = model.growth(self.now[y], self.then[y])
            self.assertGreaterEqual(min(rise.values()), .99)
            rich = [rise[c] for c in model.heartland(y) if c in rise]
            poor = [v for c, v in rise.items() if self.then[y].level[c] < 15]
            self.assertGreater(model.median(rich), 2 * model.median(poor))

    def test_great_powers_can_fight_but_not_for_ever(self):
        for y, titles in ((1901, ("e_britannia", "e_france", "e_germany", "e_carpathia")),
                          (1929, ("e_britannia", "e_france", "e_italy", "e_japan"))):
            for title in titles:
                self.assertTrue(12 <= self.then[y].war(title)[4] <= 48, (y, title, self.then[y].war(title)))

    def test_private_regiments_do_not_explode(self):
        for y in model.YEARS:
            self.assertLess(self.then[y].regiments()[0], 1.5 * self.now[y].regiments()[0])

    def test_the_pace_of_discovery(self):
        leader, _ = model.pace(65, 15, 13, 6, True, .6)
        poor, _ = model.pace(10, 10, 5, 0, False, 1)
        self.assertTrue(8 <= leader <= 12, leader)
        self.assertTrue(4 <= poor <= 7, poor)


if __name__ == "__main__":
    unittest.main()

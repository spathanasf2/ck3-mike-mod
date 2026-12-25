"""The Middle Ages must stay out of both starts, and ordinary life must go on."""
from pathlib import Path
import re
import unittest

from tools import period
from tools.build import MOD, PEOPLE, TITLES
from tools.script import blocks, read, scalar

HERE = Path(__file__).resolve().parents[1] / "src/mod"
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game")
ID = r"\s*=\s*\"?([\w.-]+)"


def script(path):
    return dict(blocks(read(HERE / path)))


def words(text):
    return " ".join(text.split())


class PeriodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.action = script("common/on_action/00_w20c_period.txt")
        cls.rules = script("common/scripted_triggers/zz_w20c_middle_ages.txt")
        cls.disease = script("common/script_values/zz_w20c_disease.txt")

    def test_both_starts_are_covered_once_the_rules_are_known(self):
        # CK3 skips the lobby hook when nobody plays. Without the second one the plague came in every test game.
        self.assertEqual("w20c_past_day", words(dict(blocks(self.action["on_game_start"]))["on_actions"]))
        for step in ("w20c_past_black_death", "w20c_past_middle_ages"):
            self.assertIn(f"trigger_event = {{ on_action = {step} days = 1 }}", self.action["w20c_past_day"])
        called = words(dict(blocks(self.action["on_game_start_after_lobby"]))["on_actions"])
        self.assertEqual(called, "w20c_past_black_death w20c_past_middle_ages")
        for key in called.split():
            trigger = words(dict(blocks(self.action[key]))["trigger"])
            self.assertIn("OR = { game_start_date = 1901.1.1 game_start_date = 1929.1.1 }", trigger)

    def test_only_the_default_black_death_is_past(self):
        parts = dict(blocks(self.action["w20c_past_black_death"]))
        for test in ("has_game_rule = bd_occurrence_historical", "has_game_rule = bd_frequency_once",
                     "NOT = { has_global_variable = black_death_happened }"):
            self.assertIn(test, parts["trigger"])
        self.assertEqual(parts["effect"].strip(), "set_global_variable = black_death_happened")

    def test_crusades_are_switched_off_and_cannot_come_back(self):
        effect = words(dict(blocks(self.action["w20c_past_middle_ages"]))["effect"])
        for faith in ("christianity", "islam"):
            self.assertIn(f"religion:{faith}_religion = {{ if = {{ limit = {{ has_variable = variable_ghw_unlocked }} "
                          "remove_variable = variable_ghw_unlocked } }", effect)
        for key in ("valid_ghw_target_trigger", "suitable_faith_for_directed_ghw_trigger",
                    "suitable_faith_for_any_ghw_trigger", "pam_heresy_c3_eligible_trigger"):
            self.assertEqual(scalar(self.rules[key], "always"), "no")
            self.assertNotIn("OR =", self.rules[key])

    def test_greece_is_no_backwater(self):
        effect = words(dict(blocks(self.action["w20c_past_middle_ages"]))["effect"])
        self.assertIn("every_county = { limit = { has_county_modifier = backwater_county_modifier } "
                      "remove_county_modifier = backwater_county_modifier }", effect)

    def test_situations_end_before_the_first_start_and_again_after_the_lobby(self):
        ended = {}
        for path in ("history/struggles/w20c_struggles.txt", "history/situations/w20c_situations.txt"):
            for stamp, body in script(path).items():
                self.assertTrue((1178, 10, 1) < tuple(map(int, stamp.split("."))) < (1901, 1, 1), stamp)
                key = re.search(r"exists = (\S+)", body)[1]
                self.assertEqual(body.count(key), 2)
                ended[key] = body
        effect = dict(blocks(self.action["w20c_past_middle_ages"]))["effect"]
        for key in ("struggle:iberian_struggle", "situation:guelph_ghibelline", "situation:the_great_steppe"):
            self.assertRegex(ended.pop(key), r"end_(situation|struggle) = yes")
            self.assertRegex(effect, re.escape(key) + r" \?= \{ end_(situation|struggle) = yes \}")
        self.assertEqual(list(ended), ["situation:the_christian_church"])
        church = "situation_top_sub_region = { change_phase = concord }"
        self.assertIn("situation:the_christian_church = { " + church + " }", words(ended["situation:the_christian_church"]))
        self.assertIn(church, words(effect))

    def test_presidents_are_not_crowned(self):
        rule = self.rules["coronation_trigger"].split()
        at = [i for i in range(len(rule)) if rule[i:i+3] == period.OFFICE]
        self.assertEqual(len(at), 1)
        self.assertEqual(period.fingerprint(" ".join(rule[:at[0]] + rule[at[0]+3:])),
                         period.REPLACED["scripted_triggers/10_ach_scripted_triggers.txt"]["coronation_trigger"])
        self.assertIn(period.OFFICE[2], read(MOD / "common/governments/w20c_civil.txt"))
        self.assertNotIn(period.OFFICE[2], read(MOD / "common/governments/w20c_constitution.txt"))

    def test_wealth_does_not_breed_disease(self):
        major, great = (self.disease[f"outbreak_chance_{k}_mult_value"] for k in ("major", "apocalyptic"))
        self.assertEqual(major.count("prosperity_level"), 1)
        self.assertIn("county.prosperity_level < 10", major)
        self.assertNotIn("prosperity_level", great)
        for body, floor, last in ((major, "0.001", "0.4"), (great, "0.0005", "0.1")):
            self.assertNotIn("era", re.sub(r"terrain|general", "", body))
            self.assertEqual(scalar(body, "min"), floor)
            self.assertEqual(re.findall(r"\n\tmultiply = (\S+)", body), [last])
            self.assertIn("add = w20c_outbreak_place_value", body)
            for step in ("normal", "often", "very_often", "doomsday", "rare", "very_rare"):
                self.assertRegex(body, rf"has_game_rule = epidemic_frequency_{step}\b")
        self.assertNotIn("epidemic_frequency_disabled", major + great)  # CK3 checks this one itself

    @unittest.skipUnless(GAME.is_dir(), "needs an installed CK3")
    def test_the_other_steps_of_disease_are_ck3s_own(self):
        """Terrain, towns and the player's setting must count exactly as in CK3."""
        native = dict(blocks(read(GAME / "common/script_values/06_ce1_epidemics_values.txt")))
        clean = lambda text: words(re.sub(r"#[^\n]*", "", text))
        place = clean(self.disease["w20c_outbreak_place_value"]).removeprefix("value = 0 ")
        for kind in ("major", "apocalyptic"):
            key = f"outbreak_chance_{kind}_mult_value"
            old, new = clean(native[key]), clean(self.disease[key])
            self.assertIn(place, old, key)
            self.assertEqual(old.split(" if = ")[0], new.split(" if = ")[0], key)      # the first value
            setting = new[new.index("if = { limit = { has_game_rule"):new.index(" add = w20c_outbreak_place_value")]
            self.assertIn(setting, old, key)

    def test_packaging_calls_it(self):
        self.assertIn("period.rest(legacy.render(data)) if key == legacy.HISTORY", read(HERE.parents[1] / "tools/build.py"))

    def test_uprisings_and_ordinary_illness_stay_ckthree(self):
        text = " ".join([*self.action.values(), *self.rules.values(), *self.disease.values()])
        for word in ("faction", "peasant", "populist", "popular_opinion", "outbreak_chance_minor", "spread_chance"):
            self.assertNotIn(word, text)


class OldPeopleTests(unittest.TestCase):
    def test_only_the_undying_are_laid_to_rest(self):
        history = b'''a = {
	name = "Dead {" # a = {
	1100.1.1 = { birth = yes }
	1150.1.1 = { death = { death_reason = death_ill } }
}
b.2 = { # still alive
	1880.4.1 = { birth = "1158.1.1" }
	296.1.1 { add_spouse = a }
	1901.1.1 = {
		effect = { add_gold = 1 }
	}
}
c-3 = {
	1880.4.1 = { birth = yes }
	# 1890.1.1 = { death = yes }
	12022.1.1 = { death = yes }
}
'''
        rested = period.rest(history)
        self.assertEqual([p for p, _, _ in period.living(history)], [b"b.2", b"c-3"])
        self.assertEqual(list(period.living(rested)), [])
        self.assertEqual(rested.count(b"\n"), history.count(b"\n"))
        self.assertEqual(rested.count(b"1900.12.31 = { death = yes } }"), 2)
        self.assertNotIn(b"add_gold", rested)
        self.assertNotIn(b"12022", rested)
        self.assertTrue(rested.startswith(history[:history.index(b"b.2")]))
        self.assertEqual(period.rest(rested), rested)

    def test_nobody_who_matters_is_among_them(self):
        history = (MOD / period.HISTORY).read_bytes()
        old = {p.decode() for p, _, _ in period.living(history)}
        self.assertEqual(len(old), period.COUNT)
        for person in ("125501", "226000", "212501", "204510", "japanese_minamoto_seiwa_10"):
            self.assertIn(person, old)      # Genghis Khan, Saladin, Barbarossa, Richard I and Yoritomo
        holders = set(re.findall(r"\bholder" + ID, read(MOD / TITLES)))
        self.assertGreater(len(holders), 4000)
        self.assertFalse(holders & old)
        own = "\n".join(read(MOD / p) for p in PEOPLE)
        named = set(re.findall(r"\b(?:father|mother|real_father|employer|add_\w*spouse|character)\s*[=:]\s*\"?([\w.-]+)", own))
        self.assertFalse(named & old)
        self.assertFalse(old & set(re.findall(r"character:([\w.-]+)", "\n".join(
            read(p) for p in MOD.glob("common/**/*.txt")))))


if __name__ == "__main__":
    unittest.main()

"""Crowns and offices must pass as they did, and pacts must bind the right states."""
import re
import unittest

from tools import build, realms, succession
from tools.script import blocks, read


class SuccessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.years = realms.build()[1]
        cls.rules = succession.rules(cls.years)
        cls.pacts = succession.table("pacts.csv")

    def test_files_are_in_step_with_the_tables(self):
        for path, text in succession.outputs(self.years).items():
            self.assertEqual(text, read(path), f"Run python -m tools.succession --write ({path.name})")

    def test_every_state_and_province_has_a_rule(self):
        for y, r in self.years.items():
            for title in r.top.values():
                if title not in succession.PARKED:
                    self.assertIn((title, y), self.rules)
        self.assertGreater(len(self.rules), 1200)

    def test_presidents_are_elected_and_never_followed_by_family(self):
        for title, year in (("e_france", 1901), ("e_france", 1929), ("e_germany", 1929), ("k_poland", 1929), ("k_switzerland", 1901)):
            kind, term, heirs = self.rules[title, year]
            self.assertEqual("office", kind)
            self.assertTrue(term and heirs)
        self.assertIn("NOT = { is_close_family_of = scope:holder }", succession.ELECTION)
        self.assertNotIn(("e_france", 1901), succession.AGAIN)

    def test_monarchies_follow_their_own_house(self):
        for title, year, kind in (("e_russia", 1901, "men"), ("e_anatolia", 1901, "eldest"), ("e_nusantara", 1929, "any"),
                                  ("e_carpathia", 1901, "house"), ("k_arabia", 1929, "house"), ("e_tibet", 1901, "reborn")):
            self.assertEqual(kind, self.rules[title, year][0], (title, year))

    def test_a_term_uses_the_group_that_ck3_counts(self):
        laws = dict(blocks(read(succession.LAWS)))
        for n in succession.TERMS:
            self.assertIn("republic_assembly_term_length_laws", laws[f"w20c_term_{n}"])
        self.assertIn("use_term_length = yes", laws["w20c_office_succession_law"])

    def test_the_great_alliances(self):
        bound = {(r["year"], *sorted((r["title_a"], r["title_b"]))) for r in self.pacts if r["kind"] == "alliance"}
        for pact in (("1901", "e_carpathia", "e_germany"), ("1901", "e_germany", "e_italy"), ("1901", "e_france", "e_russia"),
                     ("1929", "e_france", "k_poland"), ("1929", "k_bohemia", "k_serbia"), ("1929", "k_dacia", "k_serbia"),
                     ("1929", "e_italy", "k_albania")):
            self.assertIn(pact, bound)
        self.assertNotIn(("1901", "e_britannia", "e_france"), bound)
        self.assertNotIn(("1929", "e_france", "e_russia"), bound)

    def test_every_pact_has_a_source_and_was_in_force(self):
        states = {str(y): set(r.top.values()) | succession.PARKED for y, r in self.years.items()}
        for r in self.pacts:
            self.assertTrue(r["source"].startswith("http"), r["name"])
            self.assertLessEqual({r["title_a"], r["title_b"]}, states[r["year"]], r["name"])
            if r["signed"]:
                self.assertLess(tuple(map(int, r["signed"].split("."))), (int(r["year"]), 1, 1), r["name"])

    def test_capitals(self):
        text = read(succession.EFFECTS)
        early, late = text[text.index("w20c_capitals_effect"):].split("game_start_date = 1929.1.1")
        for part, title, county in ((early, "e_germany", "c_berlin"), (late, "k_anatolia", "c_galatia"), (early, "e_anatolia", "c_byzantion"),
                                    (early, "k_norway", "c_vingulmork"), (late, "e_russia", "c_moskva"), (early, "e_russia", "c_vodi")):
            self.assertRegex(part, rf"title:{title} = \{{ set_capital_county = title:{re.escape(county)} \}}")

    def test_rulers_reign_since_their_real_accession(self):
        titles = dict(blocks(read(realms.TITLES)))
        for title, date in (("e_germany", "1888.6.15"), ("e_russia", "1894.11.1"), ("e_anatolia", "1876.8.31"),
                            ("e_france", "1899.2.18"), ("e_italy", "1900.7.29"), ("k_hungary", "1920.3.1")):
            self.assertIn(date, dict(blocks(titles[title])), title)
        since = realms.accessions(self.years)
        self.assertGreater(len(since), 500)
        # CK3 starts a new reign wherever the history names a holder, so the package names him once.
        packed = dict(blocks(build.render_titles(read(realms.TITLES), build.exclusions())))
        france = dict(blocks(packed["e_france"]))
        self.assertNotIn("holder", france["1901.1.1"])
        self.assertNotIn("holder", france["1929.1.1"])
        self.assertIn("liege = 0", france["1929.1.1"])
        self.assertIn("holder", dict(blocks(packed["e_britannia"]))["1901.1.1"])

    def test_a_player_moves_only_when_his_own_ruler_dies(self):
        # Never as the result of politics. The crown must stay in his dynasty, and offices are left out.
        actions = dict(blocks(succession.ACTION))
        self.assertEqual(1, succession.ACTION.count("set_player_character"))
        rule = actions["w20c_player_succession"]
        self.assertIn("set_player_character = scope:w20c_next", rule)
        self.assertIn("w20c_player_succession", actions["on_death"])
        self.assertEqual(2, succession.ACTION.count("w20c_player_succession"))
        for part in ("is_ai = no", "var:w20c_rule = flag:office", "primary_title.current_heir.dynasty ?= dynasty"):
            self.assertIn(part, rule)
        self.assertNotIn("set_player_character", succession.effects(self.years))

    def test_a_president_keeps_a_place_for_his_family(self):
        rule = read(realms.MOD / "common/governments/w20c_civil.txt")
        for part in ("noble_families = yes", "landless_playable = yes", "domicile_type = estate", "government_is_feudal"):
            self.assertIn(part, rule)
        self.assertIn('"w20c_civil_government"', read(realms.MOD / "common/defines/zz_w20c_constitution.txt"))
        gained = dict(blocks(succession.ACTION))["w20c_office_gained"]
        self.assertIn("government = w20c_civil_government", gained)
        self.assertLess(gained.index("w20c_take_office_effect"), gained.index("give_noble_family_title"))
        effect = dict(blocks(succession.effects(self.years)))["w20c_take_office_effect"]
        self.assertLess(effect.index("change_government = w20c_civil_government"), effect.index("w20c_office_succession_law"))

    def test_terms_end_in_their_real_year(self):
        text = succession.effects(self.years)
        for title, years, left, until in (("e_france", 7, 5, 1906), ("e_france", 7, 2, 1931), ("e_germany", 7, 3, 1932), ("k_switzerland", 1, 1, 1902)):
            self.assertIn(f"w20c_term = {{ TITLE = {title} YEARS = {years} LEFT = {left} UNTIL = {until} }}", text)
        self.assertIn("end_elective_term = yes", text)
        self.assertIn("w20c_elections_effect = yes", dict(blocks(succession.ACTION))["w20c_succession_yearly"])
        self.assertIn("w20c_end_term_effect = yes", dict(blocks(text))["w20c_elections_effect"])

    def test_every_office_has_a_deep_bench_of_real_people(self):
        from tools.people import table as persons
        known = {r["id"] for r in persons("people.csv") + persons("newcomers.csv")}
        people, offices = succession.bench(), {k for k, v in self.rules.items() if v[0] == "office"}
        self.assertEqual(offices, set(people))
        for key, rows in people.items():
            self.assertGreaterEqual(len(rows), 8 if key == ("d_bumthang", 1901) else 12, key)
            self.assertLessEqual({p[0] for p in rows}, known)
            holder = self.years[key[1]].holder[key[0]]
            self.assertIn(holder, {p[0] for p in rows}, key)
            for who, first, last, spells, weight in rows:
                self.assertLessEqual(first, last)
                self.assertTrue(weight == 3 if spells else weight in (1, 2, 3), (key, who))
        # Nobody runs for two offices, or he might win both.
        for year in self.years:
            everyone = [p[0] for (_, y), rows in people.items() if y == year for p in rows]
            self.assertEqual(len(everyone), len(set(everyone)))

    def test_nameless_men_win_only_when_nobody_real_is_left(self):
        self.assertIn("NOT = { scope:title = { any_claimant = { w20c_can_stand_trigger = yes } } }", succession.ELECTION)
        self.assertIn("has_character_flag = w20c_his_time", succession.ELECTION)
        # A holder never counts as his own successor between elections.
        self.assertIn("NOT = { scope:title = { has_variable = w20c_term_ending } }", succession.ELECTION)
        self.assertNotIn("recalculate_succession_election_vote", dict(blocks(succession.ACTION))["w20c_office_gained"])

    def test_the_computer_cannot_dissolve_a_state(self):
        rules = dict(blocks(read(realms.MOD / "common/scripted_rules/w20c_states.txt")))
        self.assertEqual(["can_destroy_title"], list(rules))
        self.assertIn("is_ai = yes", rules["can_destroy_title"])

    def test_medieval_realms_cannot_be_founded(self):
        closed = dict(blocks(read(realms.MOD / "common/decisions/zz_w20c_medieval_decisions.txt")))
        self.assertIn("restore_holy_roman_empire_decision", closed)
        self.assertTrue(all("is_shown = { always = no }" in body for body in closed.values()))
        for kept in ("unite_the_southern_slavs_decision", "found_kingdom_of_albania_decision", "create_israel_kingdom_decision"):
            self.assertNotIn(kept, closed)

    def test_only_men_and_named_candidates_stand_for_office(self):
        self.assertIn("has_character_flag = w20c_known", succession.ELECTION)
        self.assertIn("NOT = { scope:title = { any_claimant = { w20c_can_stand_trigger = yes } } }", succession.ELECTION)
        self.assertIn("is_male = yes", succession.POOL)


if __name__ == "__main__":
    unittest.main()

"""The map in the mod must match the research tables, and only real disputes may justify a war."""
import unittest

from tools import map_check, realms
from tools.script import read


class RealmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas, cls.years = realms.build()
        cls.titles = map_check.history()

    def test_files_are_in_step_with_the_tables(self):
        for path, text in realms.outputs(self.atlas, self.years).items():
            self.assertEqual(text, read(path), f"Run python -m tools.realms --write ({path.name})")

    def test_every_county_answers_to_its_researched_state(self):
        for year in realms.YEARS:
            wrong, split, vacant = map_check.check(self.titles, year)
            self.assertEqual(([], [], []), (wrong, split, vacant))

    def test_only_real_disputes_justify_a_war(self):
        for year, r in self.years.items():
            contested = [(c, claimant) for c, claimant, _, _ in r.contested]
            self.assertEqual([], map_check.unwanted(self.titles, year, contested))
            self.assertGreater(len(contested), 100)

    def test_each_dispute_has_a_source(self):
        used = {i for r in self.years.values() for *_, i in r.contested}
        rows = {}
        for path in (realms.DATA / "review").glob("*_dispute_review.csv"):
            rows.update({r["id"]: r for r in realms.table(f"review/{path.name}")})
        for i in used:
            self.assertEqual("dejure", rows[i]["verdict"])
            self.assertTrue(rows[i]["source"].startswith("http"), i)

    def test_de_jure_climbs_one_rank_at_a_time(self):
        # CK3 1.21.2 silently drops any link that skips a rank.
        for year, r in self.years.items():
            for title, dated in self.titles.items():
                lord = dated[year]["de_jure_liege"]
                if title[0] in "cdke" and lord != "0" and title not in r.frozen and title not in r.offices:
                    self.assertEqual(realms.rank(title) - 1, realms.rank(lord), (year, title, lord))

    def test_old_claims_are_cleared_at_both_starts(self):
        action = read(realms.MOD / "common/on_action/05_w20c_map.txt")
        for part in ("on_game_start", "w20c_clear_old_claims_effect = yes", "1901.1.1", "1929.1.1"):
            self.assertIn(part, action)
        self.assertIn("w20c_living_claim_trigger = no", read(realms.MOD / "common/scripted_effects/w20c_map.txt"))

    def test_well_known_borders(self):
        owner = {y: r.owner for y, r in self.years.items()}
        for county, early, late in (("c_poznanska", "DEU", "POL"), ("c_strassburg", "DEU", "FRA"),
                                    ("c_poszony", "AUH", "CSK"), ("c_byzantion", "OTT", "TUR"),
                                    ("c_lhasa", "TIB", "TIB"), ("c_yangju", "KOR", "JPN"),
                                    ("c_dublin", "GBR", "IRL"), ("c_oriel", "GBR", "GBR")):
            self.assertEqual((early, late), (owner[1901][county], owner[1929][county]), county)


if __name__ == "__main__":
    unittest.main()

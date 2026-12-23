import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.realm_check import generate
from tools.script import blocks


class RealmCheckTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name)
        folder = self.game / "common" / "landed_titles"
        folder.mkdir(parents=True)
        self.source = folder / "british_titles.txt"
        self.ids = [f"c_district_{n}" for n in range(93)]
        self.write_titles(self.ids)

    def write_titles(self, keys):
        counties = "\n".join(f"{key} = {{ b_local = {{ province = 1 }} }}" for key in keys)
        self.source.write_text(f'''
            e_britannia = {{
                # c_ignored = {{ }}
                k_region = {{
                    name = "c_quoted = {{ }}"
                    d_region = {{
                        color = hsv{{ 0.90 0.75 0.75 }}
                        can_create = {{ c_unrelated = {{ }} }}
                        {counties}
                    }}
                }}
            }}
            e_scandinavia = {{ k_norway = {{ d_northern_isles = {{
                c_orkney = {{ }} c_shetland = {{ }} c_faereyar = {{ }}
            }} }} }}
        ''', encoding="utf-8-sig")

    def test_appendable_probe_covers_each_county_once_per_start(self):
        for year in (1901, 1929):
            with self.subTest(year=year):
                script = generate(self.game, year)
                hooks = dict(blocks(script))
                self.assertIn("w20c_counties", hooks["on_game_start"])
                action = dict(blocks(hooks["w20c_counties"]))
                self.assertEqual(f"game_start_date = {year}.1.1", action["trigger"].strip())
                parts = list(blocks(action["effect"]))
                ireland = [v for k, v in parts if k == "title:k_ireland.holder"]
                self.assertEqual(len(ireland), 95 if year == 1929 else 0)
                cases = [(k, v) for k, v in parts if k in ("if", "else")]
                self.assertEqual(["if", "else"] * 95, [key for key, _ in cases])
                expected = sorted(self.ids + ["c_orkney", "c_shetland"])
                for county, (_, held), (_, vacant) in zip(expected, cases[::2], cases[1::2]):
                    self.assertIn(f"exists = title:{county}.holder", held)
                    self.assertIn(f"title:{county}.holder = {{", held)
                    self.assertIn("liege = title:e_britannia.holder", held)
                    self.assertIn("top_liege = title:e_britannia.holder", held)
                    self.assertEqual(["domain", "independent", "direct", "indirect", "other"],
                                     re.findall(rf'W20C_COUNTY {county} (\w+)"', held))
                    self.assertEqual(f'debug_log = "W20C_COUNTY {county} vacant"', vacant.strip())

    def test_invalid_title_set_stops_incomplete_diagnostics(self):
        for keys in (self.ids[:-1], self.ids[:-1] + [self.ids[0]]):
            self.write_titles(keys)
            with self.assertRaisesRegex(ValueError, "93 distinct"):
                generate(self.game, 1901)

    def test_wrong_date_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "bookmark"):
            generate(self.game, 1066)

    def test_changed_northern_isles_tree_requires_review(self):
        self.write_titles(self.ids[:-1] + ["c_orkney"])
        with self.assertRaisesRegex(ValueError, "Northern Isles"):
            generate(self.game, 1901)

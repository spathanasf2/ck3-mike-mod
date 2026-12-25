"""Two eras and thirty innovations must agree with their table and with the plan."""
import copy
import re
import struct
import unittest

from tools import industry
from tools.script import blocks, read, scalar


class IndustryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = industry.table("innovations.csv")
        cls.files = industry.outputs()
        cls.eras = dict(blocks(read(industry.ERA_FILE)))
        cls.script = {}
        for era in industry.ERAS:
            cls.script |= dict(blocks(read(industry.INNOVATIONS / f"w20c_{era}_industrial.txt")))

    def test_files_are_in_step_with_the_table(self):
        for path, text in self.files.items():
            self.assertEqual(text, read(path), f"Run python -m tools.industry --write ({path.name})")
            self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"), path.name)
            self.assertNotIn(b"\r", path.read_bytes(), path.name)

    def test_the_agreed_list(self):
        wanted = {
            ("early", "military"): "national_conscription rifled_arms breech_loading_artillery general_staff ironclad_steamers field_hospitals modern_arsenals",
            ("early", "civic"): "steam_engine coke_iron factory_system railways electric_telegraph vaccination joint_stock_companies steam_press",
            ("late", "military"): "magazine_rifles machine_guns quick_firing_artillery field_signals trench_warfare aeroplanes tanks",
            ("late", "civic"): "cheap_steel electric_power motor_car wireless mass_production compulsory_schooling central_banking chemical_industry"}
        for (era, group), names in wanted.items():
            self.assertEqual(set(names.split()), {r["key"] for r in self.rows if (r["era"], r["group"]) == (era, group)})
        self.assertEqual({industry.key(r) for r in self.rows}, set(self.script))

    def test_eras_follow_the_medieval_ones(self):
        self.assertEqual(["culture_era_w20c_early_industrial", "culture_era_w20c_late_industrial"], list(self.eras))
        self.assertEqual(["1760", "1870"], [scalar(b, "year") for b in self.eras.values()])
        for body in self.eras.values():
            self.assertEqual(4, body.count("invalid_for_government"))
            self.assertNotIn("culture_tradition_max_add", body)

    def test_innovations_are_open_to_every_culture(self):
        for name, body in self.script.items():
            self.assertNotRegex(body, r"\b(region|potential|can_progress|unlock_\w+)\s*=", name)
            self.assertIn(scalar(body, "culture_era"), self.eras, name)
            self.assertNotIn("global_regular", body, name)
            self.assertTrue(industry.effects(next(r for r in self.rows if industry.key(r) == name), "ruler")
                            or re.search(r"(county|province|culture)_modifier", body), name)

    def test_effects_are_known_and_within_limits(self):
        self.assertEqual([], industry.problems(self.rows))

    def test_the_table_is_guarded(self):
        def spoiled(name, column, value):
            rows = copy.deepcopy(self.rows)
            next(r for r in rows if r["key"] == name)[column] = value
            return industry.problems(rows)
        self.assertTrue(spoiled("tanks", "ruler", "attacker_advantage 50"))
        self.assertTrue(spoiled("tanks", "ruler", "levy_size 0.10"))
        self.assertTrue(spoiled("tanks", "county", "attacker_advantage 5"))
        self.assertTrue(spoiled("tanks", "ruler", ""))
        self.assertTrue(spoiled("tanks", "regiments", "dragoons damage 4"))
        self.assertTrue(spoiled("tanks", "name", "Armoured Fighting Vehicles"))
        self.assertTrue(spoiled("tanks", "icon", "innovation_bombards"))
        self.assertTrue(spoiled("tanks", "group", "civic"))
        with self.assertRaises(ValueError):
            spoiled("tanks", "ruler", "attacker_advantage = 5")

    def test_nothing_touches_army_size_or_uprisings(self):
        # Uprisings follow popular opinion, control, garrisons and, through legitimacy, opinion again.
        text = "".join(self.script.values()) + "".join(self.eras.values())
        self.assertNotRegex(text, r"levy_size|men_at_arms_(cap|limit|title)|_max_size|max_size|popular_opinion|control|garrison|legitimacy|_opinion\b")

    def test_money_is_flat_and_grows_with_the_eras(self):
        text = "".join(self.script.values())
        self.assertNotRegex(text, r"\b\w+_tax_mult\b|monthly_income|all_tax|domain_tax")
        early, late = (sum(t.values()) for t in industry.sums(self.rows).values())
        self.assertTrue(0.10 <= early <= 0.20, early)
        # The leading counties of 1929 are meant to pay about seven times what they paid in 0.1.38.
        self.assertTrue(1.0 <= late <= 1.3, late)
        for r in self.rows:
            if r["group"] == "military":
                self.assertFalse(any("_tax" in e[0] for e in industry.effects(r, "holding")), r["key"])

    def test_military_innovations_have_different_jobs(self):
        jobs = {}
        for r in self.rows:
            if r["group"] == "military":
                jobs[r["key"]] = {(b, *e[:-1]) for b in (*industry.BLOCKS, "regiments") for e in industry.effects(r, b)}
        for a in jobs:
            for b in jobs:
                self.assertTrue(a == b or not jobs[a] & jobs[b], (a, b))

    def test_eras_raise_prices_and_nothing_else(self):
        early, late = ("".join(dict(blocks(b)).get(k, "") for k in ("character_modifier", "province_modifier")) for b in self.eras.values())
        totals = industry.totals()
        self.assertTrue(totals)
        self.assertEqual(set(totals), {k for k in re.findall(r"(\w+) =", early + late)})
        for name, (first, total) in totals.items():
            self.assertRegex(name, r"cost|maintenance")
            self.assertTrue(0 <= first <= total, name)
            found = float(scalar(early, name, "0")), float(scalar(late, name, "0"))
            self.assertAlmostEqual(first, found[0])
            self.assertAlmostEqual(total, sum(found) if industry.ERAS_ADD_UP else found[1])

    def test_the_computer_does_not_rush_ahead_of_history(self):
        for name, year in (("aeroplanes", 1904), ("mass_production", 1908), ("trench_warfare", 1909), ("tanks", 1911)):
            self.assertIn(f"current_year < {year}", self.script["innovation_w20c_" + name])
        self.assertNotIn("current_year", self.script["innovation_w20c_railways"])

    def test_every_key_has_its_text(self):
        found = dict(re.findall(r'(?m)^ (\w+):\d "(.+)"$', read(industry.ENGLISH)))
        self.assertEqual(2 * (len(self.script) + len(self.eras)) + len(industry.LINES), len(found))
        shown = {k for body in self.eras.values() for k in re.findall(r"(?m)^\tcustom = (\w+)$", body)}
        self.assertEqual(set(industry.LINES), shown)        # every line has its text, and every text is shown
        self.assertLessEqual(shown, set(found))
        for name in (*self.script, *self.eras):
            self.assertIn(name, found)
            self.assertIn(name + "_desc", found)
            self.assertLessEqual(len(found[name]), 22)
            self.assertNotIn("Era", found[name])
        self.assertIn("#V 10#!", read(industry.CORRECTIONS))

    def picture(self, name):
        data = (industry.MOD / name).read_bytes()
        height, width = struct.unpack_from("<2I", data, 12)
        return data, width, height, data[84:88]

    def test_pictures(self):
        for era in self.eras:
            data, *size = self.picture(f"gfx/interface/window_culture/culture_era_illustrations/{era}.dds")
            self.assertEqual(([248, 128, b"DXT1"], 16000), (size, len(data)))
            data, *size = self.picture(f"gfx/interface/icons/culture_era_frames/{era}.dds")
            self.assertEqual(([180, 120, b"DXT5"], 21728), (size, len(data)))
        for r in self.rows:
            if r["icon"].startswith("w20c_"):
                data, *size = self.picture(f"{industry.PICTURES}/{r['icon']}.dds")
                self.assertEqual(([180, 120, b"DXT1"], 14728), (size, len(data)), r["key"])
        ours = {p.stem for p in (industry.MOD / industry.PICTURES).glob("w20c_*.dds")}
        self.assertEqual({r["icon"] for r in self.rows if r["icon"].startswith("w20c_")}, ours)

    def test_every_innovation_and_modifier_has_a_source(self):
        for r in self.rows:
            self.assertTrue(r["source"].startswith("http"), r["key"])
            self.assertTrue(r["job"], r["key"])
        for r in industry.table("modifiers.csv"):
            self.assertRegex(r["vanilla_line"], r"^common/.+\.txt:\d+$")


if __name__ == "__main__":
    unittest.main()

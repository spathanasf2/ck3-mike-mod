"""Read-only Cabinet reports use live British conditions in the 1929 start."""

import re
import unittest
from pathlib import Path

from tools.script import blocks, read, scalar


MOD = Path(__file__).resolve().parents[1] / "src/mod"


class CabinetPapersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = dict(blocks(read(MOD / "common/scripted_triggers/w20c_bulletin.txt")))
        cls.events = dict(blocks(read(MOD / "events/w20c_parliament_events.txt")))
        cls.session = cls.events["w20c_parliament.0001"]
        cls.english = read(MOD / "localization/english/w20c_parliament_l_english.yml")

    def test_readers_require_the_1929_constitutional_crown(self):
        reader = self.rules["w20c_bulletin_reader_trigger"]
        self.assertEqual("1929.1.1", scalar(reader, "game_start_date"))
        self.assertIn("exists = title:e_britannia.holder", reader)
        self.assertIn("w20c_parliament_reader_trigger = yes", reader)
        self.assertRegex(reader, r"title:e_britannia\.holder \?= \{\s*"
                                 r"w20c_parliament_crown_trigger = yes\s*"
                                 r"has_government = w20c_constitutional_government\s*\}")
        for report in ("tax", "health"):
            self.assertIn("w20c_bulletin_reader_trigger = yes", self.rules[f"w20c_bulletin_{report}_trigger"])
        entry = dict(blocks(self.session))["trigger"]
        self.assertIn("is_ai = no", entry)
        self.assertIn("w20c_parliament_reader_trigger = yes", entry)

    def test_one_active_county_faction_must_meet_every_condition(self):
        tax = self.rules["w20c_bulletin_tax_trigger"]
        self.assertRegex(tax, r"title:e_britannia\.holder \?= \{\s*any_targeting_faction =")
        self.assertEqual(1, tax.count("any_targeting_faction"))
        self.assertNotIn("OR =", tax)
        self.assertIn("faction_type = peasant_faction", tax)
        self.assertIn("any_faction_county_member = {}", tax)
        self.assertIn("faction_discontent > 50", tax)
        self.assertIn("NOT = { exists = faction_war }", tax)
        self.assertNotRegex(tax, r"popular_opinion|liberty_faction|populist_faction")

    def test_health_requires_a_local_outbreak_and_british_ownership(self):
        health = self.rules["w20c_bulletin_health_trigger"]
        county = dict(blocks(health))["title:c_middlesex"]
        self.assertIn("exists = holder", county)
        owners = dict(blocks(county))["OR"]
        self.assertIn("holder = title:e_britannia.holder", owners)
        self.assertIn("holder.top_liege = title:e_britannia.holder", owners)
        infection = dict(blocks(county))["has_province_with_epidemic"]
        self.assertEqual("any", scalar(infection, "intensity"))
        self.assertNotRegex(health, r"black_death|game_rule|has_dlc|has_global_variable")

    def test_reports_can_coexist_without_changing_a_vote_or_a_record(self):
        desc = dict(blocks(self.session))["desc"]
        notices = {}
        for key, body in blocks(desc):
            if key == "triggered_desc" and "w20c_bulletin_" in body:
                notices[scalar(body, "desc")] = dict(blocks(body))["trigger"].strip()
        self.assertEqual({
            "w20c_parliament.0001.tax_protest": "w20c_bulletin_tax_trigger = yes",
            "w20c_parliament.0001.outbreak": "w20c_bulletin_health_trigger = yes",
        }, notices)
        self.assertEqual(2, sum(body.count("w20c_bulletin_") for body in self.events.values()))
        self.assertNotRegex(desc + "".join(self.rules.values()),
                            r"trigger_event|_effect =|set_variable|add_gold|add_prestige|set_global_variable")
        for name, terms in [("tax_protest", ("county control", "armed revolt")),
                            ("outbreak", ("Middlesex", "resistance", "infection rate"))]:
            pattern = rf'^ w20c_parliament\.0001\.{name}:0 "(.*)"$'
            lines = re.findall(pattern, self.english, re.M)
            self.assertEqual(1, len(lines))
            self.assertTrue(lines[0].startswith(r"\n#bold "))
            self.assertEqual(1, lines[0].count(r"\n"))
            self.assertLess(len(lines[0]), 110)
            for term in terms:
                self.assertIn(term, lines[0])

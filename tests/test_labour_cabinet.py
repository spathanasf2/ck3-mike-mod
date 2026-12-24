"""Cross-check election and resignation against the six CK3 council appointments."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import labour_cabinet_probe as probe
from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.validate import ROOT
from tools.westminster import seats


def script(folder, name):
    return dict(blocks(read(MOD / "common" / folder / f"w20c_{name}.txt")))


class LabourCabinetTests(unittest.TestCase):
    def test_six_labour_offices_match_the_return(self):
        roster = {row["seat"]: row["character_id"] for row in seats()}
        with (ROOT / "data/westminster_return_1929.csv").open(encoding="utf-8-sig", newline="") as f:
            roster.update((row["seat"], row["character_id"]) for row in csv.DictReader(f))
        expected = {
            "w20c_councillor_prime_minister": roster["22"],
            "w20c_councillor_health": roster["12"],
            "councillor_chancellor": roster["23"],
            "councillor_steward": roster["26"],
            "councillor_marshal": roster["11"],
            "councillor_spymaster": roster["10"],
        }
        self.assertEqual(probe.LABOUR, expected)
        ministers = script("scripted_effects", "ministers")
        appointments = []
        for key in ("w20c_install_prime_minister_effect", "w20c_ministers_install_effect"):
            branch = dict(blocks(ministers[key]))["else_if"]
            self.assertIn("w20c_labour_cabinet_trigger = yes", dict(blocks(branch))["limit"])
            appointments.extend((scalar(args, "OFFICE"), scalar(args, "MEMBER"))
                                for action, args in blocks(branch) if action in ("w20c_appoint_minister_effect", "w20c_fill_portfolio_effect"))
        self.assertCountEqual(appointments, expected.items())
        health = script("council_positions", "ministers")["w20c_councillor_health"]
        valid = dict(blocks(health))["valid_character"]
        self.assertIn("this = character:" + roster["12"], valid)
        self.assertIn("has_title = title:c_nf_w20c_return_12", valid)

    def test_cabinet_change_preserves_the_elected_house(self):
        election = script("scripted_effects", "election")
        transfer = election["w20c_election_transfer_effect"]
        self.assertLess(transfer.index("w20c_return_members_effect"), transfer.index("w20c_first_labour_ministry_effect"))
        formation = election["w20c_first_labour_ministry_effect"]
        self.assertLess(formation.index("name = w20c_labour_ministry"),
                        formation.index("w20c_change_party_cabinet_effect"))
        departure = script("scripted_effects", "parliament_effects")["w20c_parliament_replace_effect"]
        self.assertLess(departure.index("remove_variable = w20c_labour_ministry"),
                        departure.index("w20c_change_party_cabinet_effect"))
        ministers = script("scripted_effects", "ministers")
        change = ministers["w20c_change_party_cabinet_effect"]
        for post in ("steward", "chancellor", "marshal", "spymaster"):
            self.assertIn("POST = " + post, change)
        self.assertIn("w20c_refresh_elected_cabinet_effect = yes", change)
        self.assertNotRegex(formation + departure + change,
                            r"remove_variable\s*=\s*w20c_new_house|set_player_character|change_title_holder")
        cabinet = dict(blocks(ministers["w20c_ministers_install_effect"]))["if"]
        updated = dict(blocks(cabinet))["if"]
        self.assertIn("has_variable = w20c_new_house", updated)
        self.assertIn("OFFICE = councillor_marshal MEMBER = " + probe.RETURN["councillor_marshal"], updated)

    def test_january_guards_are_confined_to_the_disposable_profile(self):
        path = Path("common/scripted_triggers/w20c_election.txt")
        source = read(MOD / path)
        for factory, cutoff in ((probe.reload_cabinet, "1929.1.1"), (probe.baldwin, "1929.1.3")):
            with self.subTest(case=factory.__name__), TemporaryDirectory() as temp:
                test = factory()
                mod = Path(temp) / "build/profile/mod/trial"
                for folder in ("common/scripted_triggers", "common/on_action", "events", "tests"):
                    (mod / folder).mkdir(parents=True)
                (mod / path).write_bytes(source.encode("utf-8-sig"))
                with patch.object(probe, "ROOT", Path(temp)):
                    with self.assertRaises(ValueError):
                        test.stage(mod)
                    (mod / "tests/w20c.txt").touch()
                    test.stage(mod)
                self.assertEqual(read(mod / path), source.replace("1929.6.5", cutoff))
                setup = read(mod / "common/on_action/zz_w20c_probe.txt")
                events = read(mod / "events/w20c_trial.txt")
                self.assertNotIn("set_player_character", setup + events)
                self.assertEqual(len(test.expected), len(set(test.expected)))
                if factory is probe.reload_cabinet:
                    self.assertIn("title:e_britannia = { w20c_election_transfer_effect = yes }", setup)
                    self.assertIn("W20C_CHECK before reload", setup)
                    self.assertIn("W20C_CHECK after reload", events)
                    self.assertIn("W20C_CHECK succession", events)
                    self.assertIn("W20C_CHECK resignation", events)
                else:
                    self.assertEqual(events.count("w20c_form_government_effect = yes"), 2)
                    self.assertIn("W20C_CHECK Baldwin blocked", events)

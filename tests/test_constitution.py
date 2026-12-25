"""The 1929 constitution must leave the Crown and deliberate player choice intact."""
import re
import unittest

from tools import government, westminster
from tools.build import MOD
from tools.script import blocks, read, scalar


def script(path):
    return dict(blocks(read(MOD / "common" / (path + ".txt"))))


class ConstitutionTests(unittest.TestCase):
    def test_native_assembly_is_british(self):
        name = "w20c_constitutional_government"
        default = script("governments/w20c_constitution")[name]
        self.assertEqual(scalar(default, "mechanic_type"), "feudal")
        self.assertIn("uses_assembly = yes", default)
        self.assertNotIn("government_is_republic", default)
        rules = script("law_groups/w20c_constitution")
        laws = script("laws/w20c_constitution")
        for key in ("w20c_houses_of_parliament", "w20c_parliamentary_majority", "w20c_cabinet_authority"):
            law = laws[key]
            group = rules[scalar(law, "law_group_type")]
            self.assertIn("government_is_republic w20c_british_constitution", group)
            self.assertIn("government_has_flag = w20c_british_constitution", law)
            self.assertIn("can_pass = { always = no }", law)
        self.assertIn("voting_session", laws["w20c_cabinet_authority"])
        self.assertIn("w20c_parliament_premier_trigger = yes", rules["w20c_expenditure_scrutiny"])
        self.assertIn("requires_approve", laws["w20c_select_committee"])
        self.assertIn("game_start_date = 1929.1.1", script("on_action/00_w20c_constitution")["w20c_settle_constitution"])

    def test_the_roll_follows_the_real_title_filters(self):
        triggers = script("scripted_triggers/w20c_constitution")
        seats = government.titles()
        self.assertEqual(len(seats), 40)
        for house, subset in (("commons", seats[:33]), ("lords", seats[33:])):
            self.assertEqual(re.findall(r"has_title = title:(\w+)",triggers[f"w20c_{house}_seat_trigger"]), subset)
        panel = next(westminster.generate())[1].decode("utf-8-sig")
        self.assertEqual(panel.count("portrait_head_small ="),54)
        for title in seats:
            self.assertIn(f"ToggleFilteredCharacterInteractionMenu(GetTitleByKey('{title}').GetHolder,'assembly_interaction')", panel)
        for key, _, _ in government.CABINET:
            self.assertIn(f"GetCouncillor('{key}')", panel)
        self.assertIn("OpenGameView('government_republic')", panel)
        self.assertIn("GetDecisionWithKey('w20c_london_relief_decree_decision')", panel)
        self.assertNotIn("set_player_character", panel)

    def test_no_transfer_of_character_or_royal_title(self):
        for folder in ("events", "common"):
            for file in (MOD/folder).rglob("*.txt"):
                if file.name != "07_w20c_succession.txt":       # a death only, see test_succession
                    self.assertNotIn("set_player_character", read(file), file)
        power = script("diarchies/diarchy_types/w20c_cabinet")["w20c_premiership"]
        self.assertEqual(scalar(power, "succession"), "no")
        self.assertIn(scalar(power, "end_interaction"), script("character_interactions/w20c_ministry"))
        for key in ("w20c_bill_open_trigger", "w20c_order_open_trigger"):
            gate = script("scripted_triggers/w20c_statute")[key]
            self.assertIn("w20c_parliament_premier_trigger = yes", gate)
            self.assertNotIn("w20c_parliament_crown_trigger", gate)

    def test_public_accounts_use_opposing_incentives(self):
        values = script("script_values/w20c_public_accounts")
        self.assertIn("value = w20c_committee_approval", values["w20c_treasury_approval"])
        self.assertIn("multiply = -1", values["w20c_treasury_approval"])
        initiative = values["w20c_committee_approval"]
        labels = read(MOD / "localization/english/w20c_constitution_l_english.yml")
        for reason in re.findall(r"desc = (w20c_\w+)", initiative):
            self.assertIn(reason + ":0", labels)
        self.assertIn("w20c_lords_seat_trigger = yes", initiative)
        self.assertIn("has_council_position = councillor_steward", initiative)

    def test_default_historical_outbreak_only(self):
        action = script("on_action/00_w20c_period")["w20c_past_black_death"]
        trigger = dict(blocks(action))["trigger"]
        for test in ("game_start_date = 1929.1.1", "has_game_rule = bd_occurrence_historical",
                     "has_game_rule = bd_frequency_once", "NOT = { has_global_variable = black_death_happened }"):
            self.assertIn(test, trigger)
        self.assertEqual(dict(blocks(action))["effect"].strip(), "set_global_variable = black_death_happened")

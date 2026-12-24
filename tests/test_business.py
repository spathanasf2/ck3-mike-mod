"""Static rules for a government that keeps its own timetable and its successors."""
import re
import unittest

from tools.build import MOD
from tools.script import blocks, read


def script(folder, name):
    return dict(blocks(read(MOD / folder / f"w20c_{name}.txt")))


def text(*names):
    found = {}
    for name in names:
        found.update(re.findall(r'(?m)^ ([\w.]+):0 "(.*)"$', read(MOD / f"localization/english/{name}_l_english.yml")))
    return found


class BusinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = script("common/scripted_triggers", "business")
        cls.effects = script("common/scripted_effects", "business")
        cls.events = script("events", "business")
        cls.audience = script("events", "audience")["w20caudience.1"]
        cls.text = text("w20c_business", "w20c_parliament", "w20c_british_names")

    def test_the_pulse_follows_the_crown(self):
        pulse = dict(blocks(read(MOD / "common/on_action/03_w20c_business.txt")))
        self.assertIn("w20c_government_business", pulse["quarterly_playable_pulse"])
        self.assertIn("this = title:e_britannia.holder", pulse["w20c_government_business"])
        self.assertIn("current_date >= 1929.3.1", self.rules["w20c_business_season_trigger"])

    def test_only_computer_run_offices_are_automated(self):
        whole = self.effects["w20c_government_business_effect"]
        human, computer = whole.index("is_ai = no"), whole.index("w20c_crown_business_effect")
        self.assertLess(human, computer)
        self.assertIn("limit = { scope:proposer = { is_ai = yes } }", whole)
        business = self.effects["w20c_crown_business_effect"]
        for kind, gate in ((2, "confidence"), (1, "supply")):
            self.assertIn(f"limit = {{ is_ai = yes w20c_can_schedule_{gate}_trigger = yes }}", business)
            self.assertIn(f"w20c_schedule_estimates_effect = {{ KIND = {kind} }}", business)
        # The timetable books sittings. It never counts a vote itself.
        self.assertNotRegex(str(self.effects), r"w20c_parliament_(vote|challenge)_effect|w20c_bill_vote_effect|add_gold|add_prestige|set_player_character")
        for gate in ("w20c_can_table_roads_trigger", "w20c_can_fund_roads_trigger"):
            self.assertIn("is_ai = yes", self.rules[gate])
        self.assertIn("NOT = { has_variable = w20c_roads_act }", self.rules["w20c_can_table_roads_trigger"])
        works = self.effects["w20c_fund_works_effect"]
        self.assertIn("is_ai = yes", works)
        self.assertIn("gold >= 50", works)

    def test_a_vacant_premiership_is_filled_before_any_business(self):
        first = next(body for key, body in blocks(self.effects["w20c_government_business_effect"]) if key == "if")
        self.assertIn("w20c_premier_found_trigger = no", first)
        self.assertIn("w20c_any_leader_ready_trigger = yes", first)
        self.assertIn("w20cministry.1", first)

    def test_letters_commit_votes_through_the_westminster_rules(self):
        letter = self.events["w20cbusiness.1"]
        options = [body for key, body in blocks(letter) if key == "option"]
        self.assertEqual(len(options), 5)
        for body, kind, side in zip(options, ("supply", "supply", "confidence", "confidence"), ("ayes", "noes") * 2):
            self.assertIn(f"trigger = {{ w20c_can_declare_{kind}_trigger = yes }}", body)
            self.assertIn(f"w20c_declare_{kind}_effect = {{ LIST = w20c_{kind}_voice_{side} }}", body)
        self.assertNotIn("trigger", options[-1])
        for key in ("1", "2", "3"):
            self.assertIn("is_ai = no", self.events["w20cbusiness." + key])

    def test_the_audience_uses_existing_prices_and_can_be_declined(self):
        self.assertIn("w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }", self.audience)
        self.assertIn("w20c_parliament_vote_effect = { GRANT = 75 RESISTANCE = 20 }", self.audience)
        options = [body for key, body in blocks(self.audience) if key == "option"]
        self.assertNotRegex(options[-1], r"(?m)^\s*trigger")
        self.assertIn("w20c_audience_rest value = 1 days = 170", options[-1])
        self.assertNotRegex(self.audience, "add_gold|remove_short_term_gold|add_prestige")

    def test_reports_reach_every_reader_and_only_after_the_vote(self):
        for name, vote, report in (("estimates", "w20c_parliament_vote_effect", "w20c_report_supply_effect"),
                                   ("estimates", "w20c_parliament_challenge_effect", "w20c_report_confidence_effect"),
                                   ("debate", "w20c_bill_vote_effect", "w20c_report_bill_effect")):
            event = read(MOD / f"events/w20c_{name}.txt")
            self.assertEqual(event.count(report), 1)
            self.assertLess(event.index(vote), event.index(report))
        for key, body in self.effects.items():
            for body in re.findall(r"every_player = \{\s+limit = \{([^}]*)\}", body):
                self.assertRegex(body, "w20c_parliament_(reader|premier)_trigger = yes", key)

    def test_every_new_message_has_text(self):
        used = str(self.events) + self.audience + str(self.effects)
        used += read(MOD / "events/w20c_ministry_events.txt") + read(MOD / "events/w20c_accession.txt")
        used += read(MOD / "events/w20c_parliament_events.txt") + read(MOD / "common/scripted_effects/w20c_election.txt")
        used += read(MOD / "common/scripted_effects/w20c_accession.txt")
        keys = set(re.findall(r"(?:desc|name|title|custom_tooltip|text) = (w20c\w*\.?\w*[\w.]*)", used))
        keys |= set(re.findall(r"change_first_name = (\w+)", used))
        keys -= set(re.findall(r"name = (w20c_\w+) (?:value|target|add)", used))
        self.assertGreater(len(keys), 90)
        self.assertEqual({key for key in keys if key not in self.text}, set())


class SuccessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replace = script("common/scripted_effects", "parliament_effects")["w20c_parliament_replace_effect"]
        cls.effects = script("common/scripted_effects", "parliament_effects")

    def test_every_route_checks_that_the_next_leader_can_serve(self):
        branches = [body for key, body in blocks(self.replace) if key in ("if", "else_if", "else")]
        self.assertEqual(self.replace.count("set_variable = { name = w20c_ministry_kept value = 1 }"), 3)
        self.assertIn("remove_variable = w20c_ministry_kept", branches[0])
        for leader in ("original", "economy", "labour"):
            self.assertIn(f"w20c_{leader}_leader_ready_trigger", self.replace)

    def test_labour_returns_only_after_the_house_rejects_a_ministry(self):
        for route in ("w20c_parliament_confidence_return_effect", "w20c_parliament_resignation_effect"):
            self.assertIn("name = w20c_lost_house value = yes", self.effects[route])
        self.assertNotIn("w20c_lost_house", self.effects["w20c_parliament_step_down_effect"])
        self.assertNotIn("w20c_lost_house", read(MOD / "events/w20c_ministry_events.txt"))
        self.assertIn("clear_saved_scope = w20c_lost_house", self.replace)
        rules = script("common/scripted_triggers", "parliament_triggers")
        self.assertIn("has_variable = w20c_new_house", rules["w20c_labour_leader_ready_trigger"])

    def test_an_incapable_leader_cannot_hold_office(self):
        self.assertIn("is_incapable = no", script("common/scripted_triggers", "parliament_triggers")["w20c_parliament_conservative_trigger"])
        self.assertIn("is_incapable = no", script("common/scripted_triggers", "hiring")["w20c_hiring_macdonald_trigger"])
        found = self.effects["w20c_parliament_ministry_effect"] + self.effects["w20c_parliament_alternate_effect"]
        self.assertEqual(found.count("is_incapable = no"), 4)

    def test_the_commission_skips_the_regent_story(self):
        commission = script("common/scripted_effects", "constitution")["w20c_commission_premier_effect"]
        self.assertLess(commission.index("add_character_flag = has_had_diarch_intro_event_flag"),
                        commission.index("designate_diarch = scope:proposer"))
        self.assertLess(commission.index("designate_diarch"), commission.index("try_start_diarchy"))


class StyleTests(unittest.TestCase):
    def test_government_text_uses_the_keys_ck3_reads(self):
        names = text("w20c_constitution")
        for suffix in ("adjective", "realm", "vassals_label", "opinion", "vassal_opinion", "filter_option", "filter_option_desc"):
            self.assertIn("w20c_constitutional_government_" + suffix, names)
        self.assertNotIn("w20c_constitutional_government_adj", names)

    def test_a_dispute_is_never_shut_out(self):
        triggers = dict(blocks(read(MOD / "common/scripted_triggers/w20c_estimates.txt")))
        for name in ("w20c_estimates_floor_trigger", "w20c_can_schedule_estimates_trigger"):
            self.assertRegex(triggers[name], r"NOT = \{ has_variable = w20c_election_requested \}\s+has_variable = w20c_confidence_pending")
        # Losing a sitting or a sovereign must not lose the motion.
        sittings = dict(blocks(read(MOD / "events/w20c_estimates.txt")))
        self.assertEqual(sittings["w20cestimates.1"].count("w20c_prompt_confidence_effect = yes"), 2)
        self.assertIn("w20c_prompt_confidence_effect = yes", sittings["w20cestimates.2"])
        opening = dict(blocks(read(MOD / "common/scripted_effects/w20c_constitution.txt")))["w20c_open_parliament_effect"]
        self.assertIn("w20c_prompt_confidence_effect = yes", opening)
        self.assertIn("w20c_report_cancelled_effect = yes", opening)

    def test_the_computer_announces_only_its_own_booking(self):
        body = dict(blocks(read(MOD / "common/scripted_effects/w20c_business.txt")))["w20c_crown_business_effect"]
        self.assertEqual(body.count("w20c_estimates_active_trigger = no"), 2)

    def test_heirs_take_their_regnal_names(self):
        effect = read(MOD / "common/scripted_effects/w20c_accession.txt")
        names = text("w20c_british_names")
        for person, key, name in (("1300000054", "edward_vii", "Edward VII"), ("1300000259", "george_v", "George V"),
                                  ("1300000560", "edward_viii", "Edward VIII"), ("1300000561", "george_vi", "George VI"),
                                  ("1300000571", "elizabeth_ii", "Elizabeth II")):
            self.assertRegex(effect, rf"character:{person} \}}\s+change_first_name = w20c_regnal_{key}\b")
            self.assertEqual(names["w20c_regnal_" + key], name)
            self.assertIn(f'name = "{name}"', read(MOD / "history/characters/00_w20c_people.txt"))
        # CK3 keeps showing a name dated before the start, whatever an effect says.
        people = dict(blocks(read(MOD / "history/characters/00_w20c_people.txt")))
        for person in ("1300000560", "1300000561", "1300000571"):
            for year in re.findall(r"(\d+)\.\d+\.\d+ = \{ name =", people[person]):
                self.assertGreater(int(year), 1929, person)

    def test_the_crown_is_british(self):
        styles = dict(blocks(read(MOD / "common/flavorization/w20c_british_crown.txt")))
        self.assertEqual(set(styles), {"w20c_british_king", "w20c_british_queen", "w20c_british_realm"})
        for key, body in styles.items():
            self.assertIn("titles = { e_britannia }", body)
            self.assertIn(key, text("w20c_british_names"))
        names = read(MOD / "localization/english/replace/w20c_british_names_l_english.yml")
        self.assertIn('e_britannia:0 "Great Britain"', names)
        self.assertNotIn("Republic Government", names)


if __name__ == "__main__":
    unittest.main()

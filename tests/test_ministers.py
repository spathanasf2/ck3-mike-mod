import re
import unittest

from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.westminster import seats


def definitions(directory):
    return dict(blocks(read(MOD / "common" / directory / "w20c_ministers.txt")))


def appointments(body):
    return [(scalar(args, "OFFICE"), scalar(args, "MEMBER"))
            for key, args in blocks(body) if key in ("w20c_appoint_minister_effect", "w20c_fill_portfolio_effect")]


class MinistersTests(unittest.TestCase):
    def test_opening_cabinet_and_both_handover_directions(self):
        ids = {member["name"]: member["character_id"] for member in seats()}
        effects = definitions("scripted_effects")
        opening = dict(blocks(effects["w20c_ministers_install_effect"]))["if"]
        self.assertIn("w20c_install_prime_minister_effect = yes", opening)
        self.assertCountEqual(appointments(opening), [
            ("councillor_steward", ids["Winston Churchill"]),
            ("councillor_chancellor", ids["Austen Chamberlain"]),
            ("councillor_marshal", ids["William Bridgeman"]),
            ("councillor_spymaster", ids["William Joynson-Hicks"]),
        ])
        transfer = dict(blocks(effects["w20c_install_prime_minister_effect"]))["if"]
        branches = dict(blocks(transfer))
        self.assertIn("has_variable = w20c_alternate_ministry", branches["if"])
        for branch, premier, health in [
            ("else", "Stanley Baldwin", "Neville Chamberlain"),
            ("if", "Neville Chamberlain", "Stanley Baldwin"),
        ]:
            self.assertEqual(appointments(branches[branch]), [
                ("w20c_councillor_prime_minister", ids[premier]),
                ("w20c_councillor_health", ids[health]),
            ])
        self.assertNotRegex(str(effects), r"set_player_character|change_title_holder|set_variable")

    def test_appointments_only_move_eligible_direct_vassals_on_british_council(self):
        guards = definitions("scripted_triggers")
        owner = guards["w20c_cabinet_owner_trigger"]
        self.assertIn("game_start_date = 1929.1.1", owner)
        self.assertIn("w20c_parliament_crown_trigger = yes", owner)
        candidate = guards["w20c_minister_available_trigger"]
        for check in ("is_alive = yes", "liege = title:e_britannia.holder",
                      "can_be_councillor_basics_trigger = yes", "councillor_spouse",
                      "councillor_court_chaplain"):
            self.assertIn(check, candidate)
        effect = definitions("scripted_effects")["w20c_appoint_minister_effect"]
        for check in ("w20c_cabinet_owner_trigger = yes", "w20c_minister_available_trigger = yes",
                      "NOT = { has_council_position = $OFFICE$ }",
                      "is_councillor_of = title:e_britannia.holder"):
            self.assertIn(check, effect)
        self.assertLess(effect.index("always_fire_councillor"), effect.index("assign_councillor_type"))
        assignment = dict(blocks(dict(blocks(effect))["if"]))["assign_councillor_type"]
        self.assertEqual(scalar(assignment, "target"), "character:$MEMBER$")
        self.assertEqual(scalar(assignment, "type"), "$OFFICE$")
        self.assertEqual(scalar(assignment, "remove_existing_councillor"), "yes")

    def test_two_local_positions_have_tasks_and_localization(self):
        labels = MOD / "localization/english/w20c_ministers_l_english.yml"
        self.assertTrue(labels.read_bytes().startswith(b"\xef\xbb\xbf"))
        keys = set(re.findall(r"(?m)^ (\w+):", read(labels)))
        self.assertTrue(all(key.startswith("w20c_") for key in keys))
        positions = definitions("council_positions")
        tasks = definitions("council_tasks")
        self.assertCountEqual(positions, ["w20c_councillor_prime_minister", "w20c_councillor_health"])
        self.assertCountEqual(positions, [scalar(body, "position") for body in tasks.values()])
        for office, trigger, task, bonus in (
            ("prime_minister", "premier", "chair_cabinet", "diplomacy = 1"),
            ("health", "backbench", "public_health", "epidemic_resistance = 2"),
        ):
            key = "w20c_councillor_" + office
            position = positions[key]
            self.assertIn("w20c_cabinet_owner_trigger = yes", position)
            self.assertIn(f"w20c_parliament_{trigger}_trigger = yes", position)
            self.assertIn("w20c_minister_available_trigger = yes", position)
            task_name = "w20c_task_" + task
            body = tasks[task_name]
            self.assertEqual(scalar(body, "position"), key)
            self.assertEqual(scalar(body, "default_task"), "yes")
            self.assertIn(bonus, dict(blocks(body))["council_owner_modifier"])
            self.assertTrue({key, key + "_possessive", scalar(position, "tooltip"),
                             task_name, scalar(body, "effect_desc")} <= keys)

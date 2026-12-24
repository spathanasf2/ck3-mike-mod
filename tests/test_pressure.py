"""Check the portrait contract, option routing and one-use family commitment."""
import re
import unittest

from tools.build import MOD
from tools.script import blocks, read, scalar


def script(folder):
    return dict(blocks(read(MOD / "common" / folder / "w20c_pressure.txt")))


class PressureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = script("scripted_triggers")
        cls.effect = script("scripted_effects")["w20c_pressure_effect"]
        cls.action = script("character_interactions")["w20c_pressure_interaction"]
        cls.parts = dict(blocks(cls.action))

    def test_actor_and_target_are_distinct_current_members(self):
        actor = self.rules["w20c_pressure_actor_trigger"]
        target = self.rules["w20c_pressure_target_trigger"]
        for body in (actor, target):
            self.assertIn("w20c_elector_trigger = yes", body)
            self.assertIn("NOT = { has_title = title:c_nf_w20c_westminster_33 }", body)
        self.assertIn("game_start_date = 1929.1.1", actor)
        self.assertIn("is_ai = no", actor)
        self.assertIn("NOT = { this = title:e_britannia.holder }", actor)
        self.assertNotRegex(actor, r"premier|commons_seat|lords_seat")
        self.assertIn("is_ai = yes", target)
        self.assertIn("count = 1 is_noble_family_title = yes", target)
        self.assertIn("w20c_parliament_premier_trigger = no", target)
        for branch, flag, seat in (("trigger_if", "labour", "158"), ("trigger_else_if", "alternate", "139"),
                                   ("trigger_else", None, "173")):
            body = dict(blocks(target))[branch]
            if flag:
                self.assertIn(f"has_variable = w20c_{flag}_ministry", dict(blocks(body))["limit"])
            self.assertIn(f"NOT = {{ has_title = title:c_nf_w20c_1929_{seat} }}", body)
        pair = self.rules["w20c_pressure_pair_trigger"]
        self.assertIn("w20c_pressure_actor_trigger = yes", pair)
        self.assertIn("NOT = { this = scope:recipient }", pair)
        self.assertIn("w20c_pressure_target_trigger = { DIVISION = $DIVISION$ }", dict(blocks(pair))["scope:recipient"])

    def test_chamber_and_deadline_match_the_live_question(self):
        supply = self.rules["w20c_pressure_supply_window_trigger"]
        confidence = self.rules["w20c_pressure_confidence_window_trigger"]
        gates = dict(blocks(dict(blocks(supply))["title:e_britannia"]))["NOR"]
        self.assertIn("has_variable = w20c_confidence_pending", gates)
        self.assertIn("has_variable = w20c_supply_closed", gates)
        self.assertNotIn("w20c_commons_seat_trigger", supply)
        self.assertIn("w20c_commons_seat_trigger = yes", confidence)
        self.assertIn("title:e_britannia = { has_variable = w20c_confidence_pending }", confidence)
        self.assertNotIn("w20c_supply_closed", confidence)
        target = self.rules["w20c_pressure_target_trigger"]
        self.assertIn("w20c_pressure_$DIVISION$_window_trigger = yes", target)
        locks = dict(blocks(target))["NOR"]
        for suffix in ("voice_ayes", "voice_noes", "pressure"):
            self.assertIn("w20c_member_vote_trigger = { LIST = w20c_$DIVISION$_" + suffix + " }", locks)

    def test_each_option_has_a_label_and_commits_only_its_own_side(self):
        path = MOD / "localization/english/w20c_pressure_l_english.yml"
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        labels = set(re.findall(r'(?m)^ (w20c_\w+):0 ".+"$', read(path)))
        self.assertIn("w20c_pressure_interaction", labels)
        for field in ("desc", "options_heading"):
            self.assertIn(scalar(self.action, field), labels)
        for part in ("is_valid_showing_failures_only", "can_send"):
            self.assertIn(scalar(self.parts[part], "text"), labels)
        self.assertIn("assembly_interaction", self.parts["filter_tags"])
        self.assertEqual(scalar(self.action, "auto_accept"), "yes")
        self.assertEqual(scalar(self.action, "send_options_exclusive"), "yes")
        self.assertNotRegex(self.action, r"needs_confirmation|on_send|on_auto_accept|special_interaction|ai_frequency")
        options = [body for key, body in blocks(self.action) if key == "send_option"]
        actor = dict(blocks(self.parts["on_accept"]))["scope:actor"]
        acceptance = dict(blocks(actor))["if"]
        for section in (self.parts["can_send"], dict(blocks(acceptance))["limit"]):
            self.assertIn("w20c_pressure_choice_trigger = yes", section)
        choice = self.rules["w20c_pressure_choice_trigger"]
        exclusive = dict(blocks(choice))["calc_true_if"]
        self.assertEqual(scalar(exclusive, "amount"), "1")
        cases = [(key, body) for key, body in blocks(acceptance) if key != "limit"]
        self.assertEqual([key for key, _ in cases], ["if", "else_if", "else_if", "else_if"])
        seen = set()
        for option, (_, case) in zip(options, cases, strict=True):
            flag = scalar(option, "flag")
            _, _, question, side = flag.split("_")
            self.assertIn(flag, labels)
            self.assertEqual(scalar(option, "localization"), flag)
            self.assertIn(f"w20c_pressure_{question}_window_trigger = yes", option)
            self.assertIn(f"scope:{flag} = yes", exclusive)
            self.assertIn(f"scope:{flag} = yes", dict(blocks(case))["limit"])
            self.assertIn(scalar(case, "custom_tooltip"), labels)
            payment = dict(blocks(dict(blocks(case))["hidden_effect"]))["w20c_pressure_effect"]
            self.assertEqual(scalar(payment, "DIVISION"), question)
            self.assertEqual(scalar(payment, "SIDE"), {"yes": "ayes", "no": "noes"}[side])
            seen.add((question, side))
        self.assertEqual(seen, {(q, s) for q in ("supply", "confidence") for s in ("yes", "no")})

    def test_pressure_resets_with_its_own_ballot_only(self):
        effects = dict(blocks(read(MOD / "common/scripted_effects/w20c_voices.txt")))
        for kind,other in (("supply","confidence"),("confidence","supply")):
            reset = effects[f"w20c_clear_{kind}_voices_effect"]
            self.assertEqual(reset.count(f"clear_variable_list = w20c_{kind}_pressure"),1)
            self.assertNotIn(f"w20c_{other}_pressure",reset)

    def test_one_hook_on_the_recipient_binds_only_the_family_title(self):
        gate = self.rules["w20c_can_pressure_trigger"]
        self.assertIn("w20c_pressure_pair_trigger = { DIVISION = $DIVISION$ }", gate)
        self.assertIn("has_usable_hook = scope:recipient", gate)
        self.assertEqual((self.effect + self.action).count("use_hook ="), 1)
        self.assertNotRegex(self.action + self.effect, r"add_hook|remove_hook|add_prestige|w20c_bill|set_player_character")
        guarded = dict(blocks(self.effect))["if"]
        self.assertIn("w20c_can_pressure_trigger = { DIVISION = $DIVISION$ }", dict(blocks(guarded))["limit"])
        self.assertIn("use_hook = scope:recipient", guarded)
        recipient = dict(blocks(guarded))["scope:recipient"]
        family = dict(blocks(recipient))["every_held_title"]
        self.assertIn("is_noble_family_title = yes", dict(blocks(family))["limit"])
        records = list(blocks(dict(blocks(family))["title:e_britannia"]))
        self.assertEqual([key for key, _ in records], ["add_to_variable_list"] * 2)
        self.assertEqual([scalar(body, "target") for _, body in records], ["prev", "prev"])
        self.assertCountEqual([scalar(body, "name") for _, body in records],
                              ["w20c_$DIVISION$_voice_$SIDE$", "w20c_$DIVISION$_pressure"])

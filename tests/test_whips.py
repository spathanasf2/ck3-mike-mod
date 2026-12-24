"""Check Westminster bargaining against the actual roster and scripted actions."""
import re
import unittest

from tools.build import MOD
from tools.script import blocks, read, scalar
from tools.westminster import seats
from tools.westminster_laws import MP


class WhipsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.triggers = dict(blocks(read(MOD / "common/scripted_triggers/w20c_whips.txt")))
        cls.effects = dict(blocks(read(MOD / "common/scripted_effects/w20c_whips.txt")))
        cls.members = [(row["seat"], row["character_id"]) for row in seats()[2:32]
                       if row["seat"] in MP]

    def test_only_the_eight_current_members_can_commit_their_own_seat(self):
        self.assertEqual(["03", "22", "23", "24", "25", "26", "27", "30"],
                         [seat for seat, _ in self.members])
        gate = self.triggers["w20c_pledge_available_trigger"]
        pairs = [(key.split("_")[2], scalar(body,"this").removeprefix("character:"))
                 for key, body in self.triggers.items() if key.startswith("w20c_mp_")]
        self.assertCountEqual(self.members, pairs)
        self.assertEqual("yes", scalar(gate, "w20c_bill_open_trigger"))
        self.assertEqual("character:$MEMBER$", scalar(gate, "exists"))
        self.assertIn("character:$MEMBER$ ?= { w20c_mp_$SEAT$_trigger = yes w20c_parliament_premier_trigger = no "
                      "w20c_parliament_member_trigger = yes w20c_elector_trigger = yes w20c_member_declared_trigger = no }",
                      " ".join(gate.split()))
        title = dict(blocks(gate))["title:e_britannia"]
        self.assertEqual("w20c_pledge_$SEAT$", scalar(dict(blocks(title))["NOT"], "has_variable"))

    def test_both_actions_recheck_their_cost_and_share_the_seat_lock(self):
        for action, cost, code in (("lobby", "add_prestige_no_experience = -10", "1"),
                                   ("whip", "use_hook = character:$MEMBER$", "2")):
            with self.subTest(action=action):
                key = f"w20c_can_{action}_trigger"
                gate = self.triggers[key]
                effect = self.effects[f"w20c_{action}_effect"]
                commit = dict(blocks(effect))["if"]
                guard = dict(blocks(commit))["limit"]
                for args in (dict(blocks(guard))[key], dict(blocks(gate))["w20c_pledge_available_trigger"]):
                    self.assertEqual("$MEMBER$", scalar(args, "MEMBER"))
                    self.assertEqual("$SEAT$", scalar(args, "SEAT"))
                self.assertEqual(1, effect.count(cost))
                self.assertIn(cost, commit)
                title = dict(blocks(commit))["title:e_britannia"]
                self.assertNotIn(cost, title)
                pledge = dict(blocks(title))["set_variable"]
                self.assertEqual("w20c_pledge_$SEAT$", scalar(pledge, "name"))
                self.assertEqual(code, scalar(pledge, "value"))
                counters = [scalar(b, "COUNTER") for k, b in blocks(title)
                            if k == "w20c_whips_increment_effect"]
                if action == "lobby":
                    self.assertIn("prestige >= 10", gate)
                    cap = dict(blocks(dict(blocks(gate))["title:e_britannia"]))["trigger_if"]
                    self.assertEqual("w20c_paid_count", scalar(dict(blocks(cap))["limit"], "has_variable"))
                    self.assertIn("var:w20c_paid_count < 3", cap)
                    self.assertCountEqual(["w20c_pledge_count", "w20c_paid_count"], counters)
                    self.assertNotIn("hook", gate + effect)
                else:
                    self.assertEqual("character:$MEMBER$", scalar(gate, "has_usable_hook"))
                    self.assertEqual(["w20c_pledge_count"], counters)
                    self.assertNotRegex(gate + effect, r"prestige|paid_count|add_hook|remove_hook")

    def test_counters_start_at_one_and_cleanup_accepts_partial_pledges(self):
        increment = dict(blocks(self.effects["w20c_whips_increment_effect"]))
        existing = dict(blocks(increment["if"]))
        self.assertEqual("$COUNTER$", scalar(existing["limit"], "has_variable"))
        self.assertIn("name = $COUNTER$ add = 1", existing["change_variable"])
        self.assertIn("name = $COUNTER$ value = 1", dict(blocks(increment["else"]))["set_variable"])
        expected = [f"w20c_pledge_{seat}" for seat, _ in self.members]
        expected.extend(["w20c_pledge_count", "w20c_paid_count", "w20c_hiring_offer"])
        clear = self.effects["w20c_whips_clear_effect"]
        self.assertCountEqual(expected, re.findall(r"remove_variable\s*=\s*(\w+)", clear))
        for key, body in blocks(clear):
            self.assertEqual("if", key)
            limit = dict(blocks(body))["limit"]
            if "clear_variable_list" in body:
                self.assertEqual(scalar(body, "clear_variable_list"), scalar(limit, "has_variable_list"))
            else:
                self.assertEqual(scalar(body, "remove_variable"), scalar(limit, "has_variable"))

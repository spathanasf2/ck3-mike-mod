import re
import unittest

from tools.build import MOD
from tools.script import blocks, read


class LiberalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = dict(blocks(read(MOD / "common/scripted_effects/w20c_liberal.txt")))
        cls.triggers = dict(blocks(read(MOD / "common/scripted_triggers/w20c_liberal.txt")))
        cls.actions = dict(blocks(read(MOD / "common/character_interactions/w20c_liberal.txt")))
        cls.votes = dict(blocks(read(MOD / "common/scripted_effects/w20c_parliament_effects.txt")))
        cls.events = read(MOD / "events/w20c_liberal.txt")
        cls.loc = (MOD / "localization/english/w20c_liberal_l_english.yml").read_text("utf-8-sig")

    def test_the_pact_covers_two_seats_and_leaves_simon_alone(self):
        body = self.effects["w20c_liberal_bind_effect"]
        self.assertEqual(re.findall(r"FAMILY = title:(\S+)", body),
                         ["c_nf_w20c_1929_040", "c_nf_w20c_westminster_32"])
        self.assertNotIn("c_nf_w20c_westminster_31", str(self.effects))

    def test_earlier_commitments_and_players_stand(self):
        body = self.effects["w20c_liberal_bind_family_effect"]
        for rule in ("is_ai = yes", "is_imprisoned = no", "name = $AYES$", "name = $NOES$"):
            self.assertIn(rule, body)

    def test_both_votes_bind_before_the_first_ballot(self):
        for name, wanted in (("w20c_parliament_vote_effect", "LIST = w20c_supply_voice_ayes"),
                             ("w20c_parliament_challenge_effect", "LIST = w20c_confidence_voice_noes")):
            body = self.votes[name]
            bind = body.index("w20c_liberal_bind_effect")
            self.assertIn(wanted, body[bind:bind + 180])
            self.assertLess(bind, body.index("w20c_return_benches_effect"))
            self.assertEqual(body.count("SIMONBASE = scope:w20c_liberal_base"), 2)
        bench = dict(blocks(read(MOD / "common/scripted_effects/w20c_return_benches.txt")))["w20c_return_benches_effect"]
        liberals = re.findall(r"MEMBER = 1300000240 SEATS = (\d) BASE = \$(\w+)\$", bench)
        self.assertEqual(liberals, [("1", "LIBBASE"), ("1", "SIMONBASE"), ("1", "LIBBASE")])

    def test_a_pact_ends_with_its_ministry(self):
        election = dict(blocks(read(MOD / "common/scripted_effects/w20c_election.txt")))
        for body in (self.votes["w20c_parliament_replace_effect"], election["w20c_first_labour_ministry_effect"]):
            self.assertIn("w20c_end_liberal_pact_effect = yes", body)

    def test_only_a_new_house_bargains(self):
        self.assertIn("has_variable = w20c_new_house", self.triggers["w20c_liberal_open_trigger"])
        for body in self.actions.values():
            self.assertIn("w20c_liberal_open_trigger = yes", body)
            self.assertIn("has_variable = w20c_new_house", body)

    def test_text_exists(self):
        used = set(re.findall(r"(?:title|desc|name) = (w20cliberal[\w.]+)", self.events))
        for body in self.actions.values():
            used |= set(re.findall(r"(?:desc|text|localization|custom_tooltip|options_heading) = (w20c_liberal\w+)", body))
        used |= set(self.actions)
        self.assertEqual([], [key for key in sorted(used) if f" {key}:0 " not in self.loc])


if __name__ == "__main__":
    unittest.main()

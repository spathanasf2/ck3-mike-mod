import re
import unittest
from pathlib import Path

from tools.script import blocks, read

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"


def block(text, name):
    return dict(blocks(text))[name]


class QuestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = read(MOD/"common/scripted_effects/w20c_questions.txt")
        cls.triggers = read(MOD/"common/scripted_triggers/w20c_questions.txt")
        cls.events = read(MOD/"events/w20c_questions.txt")
        cls.votes = read(MOD/"common/scripted_effects/w20c_parliament_effects.txt")
        cls.loc = (MOD/"localization/english/w20c_questions_l_english.yml").read_text("utf-8-sig")

    def test_every_commons_ballot_reads_the_mood_and_no_peer_does(self):
        self.assertIn("subtract = scope:w20c_unrest", block(self.votes, "w20c_parliament_ballots_effect"))
        for name in ("w20c_parliament_vote_effect", "w20c_parliament_challenge_effect"):
            body = block(self.votes, name)
            self.assertLess(body.index("w20c_read_mood_effect = yes"), body.index("w20c_parliament_bench_effect"))
        vote = block(self.votes, "w20c_parliament_vote_effect")
        lords = vote.index("TALLY = w20c_contents")
        self.assertIn("name = w20c_unrest value = 0", vote[lords-700:lords])

    def test_1901_reads_a_calm_house(self):
        body = block(self.effects, "w20c_read_mood_effect")
        self.assertLess(body.index("name = w20c_unrest value = 0"), body.index("has_variable = w20c_house_mood"))
        self.assertIn("game_start_date = 1929.1.1", block(self.triggers, "w20c_question_season_trigger"))

    def test_no_ministry_inherits_the_mood(self):
        election = read(MOD/"common/scripted_effects/w20c_election.txt")
        for text in (self.votes, election):
            for match in re.finditer(r"change_variable = \{ name = w20c_ministry_term add = 1 \}", text):
                self.assertIn("w20c_calm_house_effect = yes", text[match.end():match.end()+60])

    def test_one_question_a_month_and_a_free_withdrawal(self):
        ask = block(self.events, "w20cquestions.1")
        self.assertIn("set_variable = { name = w20c_question_rest value = 1 days = 30 }", ask)
        withdraw = ask[ask.index("w20cquestions.1.withdraw"):]
        self.assertIn("remove_variable = w20c_question_rest", withdraw)
        self.assertNotIn("add_prestige", withdraw)

    def test_bench_lists_follow_the_two_houses(self):
        seats = read(MOD/"common/scripted_triggers/w20c_constitution.txt")
        known = set(re.findall(r"c_nf_w20c_\w+", seats))
        labour = set(re.findall(r"c_nf_w20c_\w+", block(self.triggers, "w20c_labour_bench_trigger")))
        self.assertTrue(labour <= known)
        self.assertEqual({t for t in known if "_return_" in t}, {t for t in labour if "_return_" in t})
        self.assertEqual(8, len([t for t in labour if "_return_" not in t]))

    def test_every_choice_has_text(self):
        used = set(re.findall(r"(?:name|title|desc|custom_tooltip) = (w20cquestions[\w.]+)", self.events))
        missing = [key for key in sorted(used) if f" {key}:0 " not in self.loc]
        self.assertEqual([], missing)


if __name__ == "__main__":
    unittest.main()

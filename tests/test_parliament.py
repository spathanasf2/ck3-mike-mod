"""Static safeguards for the two playable divisions. The probe checks CK3 itself."""
import codecs
import re
import unittest
from pathlib import Path

from tools.parliament_probe import check
from tools.script import blocks, read, scalar


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"
DECISION = MOD / "common/decisions/w20c_parliament_decisions.txt"
TRIGGERS = MOD / "common/scripted_triggers/w20c_parliament_triggers.txt"
EFFECTS = MOD / "common/scripted_effects/w20c_parliament_effects.txt"
EVENTS = MOD / "events/w20c_parliament_events.txt"
ENGLISH = MOD / "localization/english/w20c_parliament_l_english.yml"
PROBE = ROOT / "tools/probe/zz_w20c_parliament_probe.txt"


class ParliamentTests(unittest.TestCase):
    def setUp(self):
        self.effects = dict(blocks(read(EFFECTS)))
        self.vote = self.effects["w20c_parliament_vote_effect"]
        self.events = dict(blocks(read(EVENTS)))

    def test_division_counts_and_ministry_seat(self):
        # Read the loop counts and fixed minister votes from the live script.
        ballot = self.effects["w20c_parliament_ballots_effect"]
        loop = dict(blocks(ballot))["while"]
        self.assertEqual("$SEATS$", scalar(loop, "count"))
        self.assertEqual("scope:w20c_support", scalar(dict(blocks(loop))["random"], "chance"))
        self.assertIn("name = $TALLY$ add = 1", loop)
        title = dict(blocks(dict(blocks(self.vote))["if"]))["title:e_britannia"]
        forks = [body for key, body in blocks(title) if key in ("if", "else")]
        self.assertEqual(3, len(forks))
        self.assertIn("game_start_date = 1901.1.1", forks[0])
        self.assertIn("var:w20c_ayes > 16", forks[2])
        peers = [body for key, body in blocks(forks[2]) if key in ("if", "else")]
        self.assertEqual(2, len(peers))
        self.assertIn("game_start_date = 1901.1.1", peers[0])
        for i, expected in enumerate(((19, 9, 4), (21, 8, 3))):
            with self.subTest(year=(1901, 1929)[i]):
                benches = [b for k, b in blocks(forks[i]) if k == "w20c_parliament_bench_effect"]
                self.assertEqual(["w20c_government_ayes", "w20c_opposition_ayes", "w20c_other_ayes"],
                                 [scalar(b, "TALLY") for b in benches])
                government, opposition, other = (int(scalar(b, "SEATS")) for b in benches)
                pm_mp = forks[i].count("name = w20c_government_ayes add = 1")
                pm_peer = peers[i].count("name = w20c_contents add = 1")
                self.assertEqual((i, 1 - i), (pm_mp, pm_peer))
                self.assertEqual(expected, (government + pm_mp, opposition, other))
                lords = int(scalar(peers[i], "SEATS")) + pm_peer
                self.assertEqual(7, lords)
                self.assertEqual(40, sum(expected) + 1 + lords)  # Speaker included

    def test_history_and_assembly_inputs(self):
        people = dict(blocks(read(MOD / "history/characters/00_w20c_people.txt")))
        ministry = self.effects["w20c_parliament_ministry_effect"]
        self.assertEqual(["1300000174", "1300000373"], re.findall(r"character:(\d+)", ministry))
        self.assertEqual("Robert Gascoyne-Cecil", scalar(people["1300000174"], "name"))
        self.assertEqual("Stanley Baldwin", scalar(people["1300000373"], "name"))
        for member in re.findall(r"MEMBER = (\d+)", self.vote):
            self.assertIn(member, people)
        for body, value in [(self.vote, "republic_assembly_preparation_skill_value"),
                            (self.effects["w20c_parliament_bench_effect"], "ai_law_approval_opinion_value")]:
            self.assertIn("has_dlc_feature = silk_and_silver", body)
            self.assertIn("exists = scope:proposer", body)
            self.assertIn(value, body)

    def test_only_british_player_can_call_a_division_and_review_is_free(self):
        decision = dict(blocks(read(DECISION)))["w20c_parliament_decision"]
        self.assertEqual("0", scalar(decision, "ai_check_interval"))
        for entry in (dict(blocks(decision))["is_shown"],
                      dict(blocks(self.events["w20c_parliament.0001"]))["trigger"]):
            self.assertIn("is_ai = no", entry)
            self.assertIn("w20c_parliament_crown_trigger = yes", entry)
        triggers = dict(blocks(read(TRIGGERS)))
        crown = triggers["w20c_parliament_crown_trigger"]
        for condition in ("primary_title = title:e_britannia", "has_government = feudal_government",
                          "is_independent_ruler = yes"):
            self.assertIn(condition, crown)
        self.assertIn("NOT = { title:e_britannia = { has_variable = w20c_supply_closed } }",
                      triggers["w20c_parliament_open_trigger"])
        self.assertIn("limit = { w20c_parliament_open_trigger = yes }", self.vote)
        self.assertIn("name = w20c_supply_closed value = 1 years = 1", self.vote)
        self.assertEqual(1, self.vote.count("add_gold ="))
        session = self.events["w20c_parliament.0001"]
        self.assertEqual([("25", "0"), ("75", "20")], re.findall(r"GRANT = (\d+) RESISTANCE = (\d+)", session))
        self.assertNotRegex(self.events["w20c_parliament.0002"], r"vote_effect|add_gold|add_prestige|set_variable")

    def test_all_player_text_and_probe_isolation(self):
        labels = re.findall(r'^ (\S+):0 "[^"\n]*"$', read(ENGLISH), re.M)
        self.assertEqual(len(labels), len(set(labels)))
        refs = set(re.findall(r"(?:desc|title|name|custom_tooltip) = (w20c_parliament\.[\w.]+)", read(EVENTS)))
        refs.update("w20c_parliament_decision" + suffix for suffix in ("", "_desc", "_confirm", "_tooltip", "_effect"))
        self.assertEqual(refs, set(labels))
        variables = set(re.findall(r"\.Var\('(\w+)'\)", read(ENGLISH)))
        self.assertTrue(variables <= set(re.findall(r"name = (\w+)", read(EFFECTS))))
        self.assertIn("w20c_parliament_probe", dict(blocks(read(PROBE))))
        for file in (DECISION, EFFECTS, EVENTS, TRIGGERS, ENGLISH):
            self.assertTrue(file.read_bytes().startswith(codecs.BOM_UTF8), file)
            self.assertNotRegex(read(file), r"debug_log|w20c_parliament_probe|on_game_start")

    def test_probe_checks_both_constitutions_and_fallback(self):
        def report(year, *lines):
            metadata = ("proposer Salisbury", "lords veto", "silk on", "preparation active") if year == 1901 else (
                "proposer Baldwin", "lords override", "silk off")
            expanded = ("expanded commons 17 15", "expanded benches 15 1 1", "expanded lords 4 3",
                        "expanded balances 75 0", "expanded result granted", "expanded repeat blocked")
            return "\n".join("W20C_PARLIAMENT " + line for line in (
                "BEGIN", "tie rejected", "both passed", "repeat blocked", *metadata, *lines, *expanded,
                f"eligible 1 January, {year + 1}", "END"))

        objection = ("commons 17 15", "benches 16 1 0", "lords 3 4")
        ordinary = report(1901, *objection, "result refused", "balances 0 -25")
        self.assertEqual([], check(1901, ordinary))
        self.assertEqual([], check(1929, report(1929, *objection, "result granted", "balances 25 0")))
        self.assertTrue(check(1901, report(1901, *objection, "result granted", "balances 25 0")))
        self.assertTrue(check(1901, ordinary.replace("balances 0 -25", "balances 25 0")))
        defeated = ordinary.replace("expanded lords 4 3", "expanded lords 3 4").replace(
            "expanded result granted", "expanded result refused").replace("balances 75 0", "balances 0 -25")
        self.assertEqual([], check(1901, defeated))
        tied = report(1929, "commons 16 17", "benches 15 1 0", "lords 0 0", "result refused", "balances 0 -25")
        self.assertEqual([], check(1929, tied))
        for broken in ("", tied + "\n" + tied, tied.replace("16 17", "16 16"),
                       tied.replace("15 1 0", "15 1 1"), tied.replace("0 0", "3 4"),
                       tied.replace("expanded balances 75 0", "expanded balances 25 0"),
                       tied.replace("expanded repeat blocked", ""), tied.replace("1930", "1929"),
                       tied.replace("1 January", "2 January"),
                       tied.replace("silk off", "silk on"), tied.replace("repeat blocked", "")):
            self.assertTrue(check(1929, broken))

    def test_next_date_uses_crown_timer_and_only_probe_reopens_it(self):
        events = read(EVENTS)
        self.assertEqual(2, events.count("desc = w20c_parliament.0001.closed"))
        self.assertIn("custom_tooltip = w20c_parliament.0001.closed", read(DECISION))
        expression = "GetCurrentDateWithDiff( GetVarTimeRemaining( GetTitleByKey('e_britannia').MakeScope, 'w20c_supply_closed' ) )"
        self.assertIn(expression, read(ENGLISH))
        self.assertIn(expression, read(PROBE))
        reset = "remove_variable = w20c_supply_closed"
        self.assertEqual(1, read(PROBE).count(reset))
        self.assertNotIn(reset, read(EFFECTS) + events + read(DECISION))
        self.assertNotIn("w20c_before_gold", read(EFFECTS))

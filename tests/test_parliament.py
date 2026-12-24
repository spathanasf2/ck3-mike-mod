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
DIVISION = MOD / "common/scripted_effects/w20c_division_effects.txt"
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
        draw = dict(blocks(dict(blocks(loop))["else"]))["random"]
        self.assertEqual("scope:w20c_support", scalar(draw, "chance"))
        self.assertIn("name = $TALLY$ add = 1", loop)
        title = dict(blocks(dict(blocks(self.vote))["if"]))["title:e_britannia"]
        forks = [body for key, body in blocks(title) if key in ("if", "else")]
        self.assertEqual(3, len(forks))
        self.assertIn("game_start_date = 1901.1.1", forks[0])
        self.assertIn("var:w20c_ayes > 16", forks[2])
        peers = [body for key, body in blocks(forks[2]) if key in ("if", "else")]
        self.assertEqual(2, len(peers))
        peer_trigger = dict(blocks(read(TRIGGERS)))["w20c_parliament_premier_in_lords_trigger"]
        self.assertIn("game_start_date = 1901.1.1", peer_trigger)
        self.assertIn("NOT = { has_variable = w20c_alternate_ministry }", peer_trigger)
        self.assertIn("w20c_parliament_premier_in_lords_trigger = yes", peers[0])
        for year, alternative in ((1901, False), (1901, True), (1929, False), (1929, True)):
            with self.subTest(year=year, alternative=alternative):
                pm_in_commons = int(year == 1929 or alternative)
                expected = (19, 9, 4) if year == 1901 else (21, 8, 3)
                branch = forks[int(year == 1929)]
                benches = [b for k, b in blocks(branch) if k == "w20c_parliament_bench_effect"]
                if year == 1901:
                    self.assertIn("w20c_parliament_premier_in_lords_trigger = yes", dict(blocks(branch))["if"])
                    branch = dict(blocks(branch))["else" if alternative else "if"]
                    benches.insert(0, dict(blocks(branch))["w20c_parliament_bench_effect"])
                self.assertEqual(["w20c_government_ayes", "w20c_opposition_ayes", "w20c_other_ayes"],
                                 [scalar(b, "TALLY") for b in benches])
                government, opposition, other = (int(scalar(b, "SEATS")) for b in benches)
                pm_mp = branch.count("name = w20c_government_ayes add = 1")
                pm_peer = peers[pm_in_commons].count("name = w20c_contents add = 1")
                self.assertEqual((pm_in_commons, 1 - pm_in_commons), (pm_mp, pm_peer))
                self.assertEqual(expected, (government + pm_mp, opposition, other))
                lords = int(scalar(peers[pm_in_commons], "SEATS")) + pm_peer
                self.assertEqual(7, lords)
                self.assertEqual(40, sum(expected) + 1 + lords)  # Speaker included

    def test_1929_roll_uses_the_actual_ballot_without_rerolling(self):
        roll = dict(blocks(read(DIVISION)))
        self.assertNotRegex(read(DIVISION), r"random|change_variable|add_gold|add_prestige|supply_closed")
        loop = dict(blocks(self.effects["w20c_parliament_ballots_effect"]))["while"]
        self.assertEqual(["if", "if", "else", "if"], [k for k, _ in blocks(loop)])
        default, declared, undecided, commit = [b for _, b in blocks(loop)]
        self.assertIn("w20c_read_division_voice_effect = yes", default)
        self.assertIn("exists = scope:w20c_voice_choice", dict(blocks(declared))["limit"])
        self.assertIn("name = w20c_division_choice value = scope:w20c_voice_choice", declared)
        self.assertIn("clear_saved_scope = w20c_voice_choice", declared)
        tally = dict(blocks(declared))["if"]
        self.assertIn("scope:w20c_division_choice = scope:w20c_division_loyal", dict(blocks(tally))["limit"])
        self.assertIn("name = $TALLY$ add = 1", tally)
        self.assertNotIn("random", declared)
        self.assertEqual(1, loop.count("random ="))
        draw = dict(blocks(undecided))["random"]
        counted = dict(blocks(draw))["if"]
        for branch in (default, counted, commit):
            self.assertIn("game_start_date = 1929.1.1", dict(blocks(branch))["limit"])
        self.assertIn("w20c_division_choice value = scope:w20c_division_dissent", default)
        self.assertIn("name = $TALLY$ add = 1", draw)
        self.assertIn("w20c_division_choice value = scope:w20c_division_loyal", counted)
        self.assertIn("w20c_division_record_effect = yes", commit)
        record = roll["w20c_division_record_effect"]
        self.assertIn("value = scope:w20c_division_cursor add = 1", record)
        self.assertIn("scope:w20c_division_loyal = 1", dict(blocks(record))["if"])
        for effect, prefix, loyal, dissent in ((self.vote, "vote", 1, 2),
                (self.effects["w20c_parliament_challenge_effect"], "motion", 2, 1)):
            title = dict(blocks(dict(blocks(effect))["if"]))["title:e_britannia"]
            early, late = [b for k, b in blocks(title) if k in ("if", "else")][:2]
            self.assertNotIn("w20c_division_begin_effect", early)
            self.assertIn(f"PREFIX = w20c_{prefix} LOYAL = {loyal} DISSENT = {dissent}", late)
            if prefix == "motion":
                late = dict(blocks(late))["else"]  # opening Commons
            benches = [b for k, b in blocks(late) if k == "w20c_parliament_bench_effect"]
            self.assertEqual(["20", "8", "3"], [scalar(b, "SEATS") for b in benches])
            branch = dict(blocks(record))["if" if loyal == 1 else "else"]
            self.assertIn(f"PREFIX = w20c_{prefix}", branch)

    def test_1929_seats_follow_the_ministry_and_skip_uncalled_members(self):
        roll = dict(blocks(read(DIVISION)))
        begin = roll["w20c_division_begin_effect"]
        self.assertIn("w20c_division_cursor value = 2", begin)
        self.assertIn("$PREFIX$_33 value = 0", begin)
        switch = dict(blocks(roll["w20c_division_store_effect"]))["switch"]
        self.assertEqual("scope:w20c_division_cursor", scalar(switch, "trigger"))
        cases = list(blocks(switch))
        self.assertEqual([*range(1, 33), *range(34, 41)], [int(k) for k, _ in cases])
        for branch, pm, other in (("if", "02", "01"), ("else", "01", "02")):
            fixed = dict(blocks(begin))["else_if" if branch == "if" else "else"]
            first = dict(blocks(cases[1][1]))[branch]
            if branch == "if":
                for choice in (fixed, first):
                    self.assertIn("has_variable = w20c_alternate_ministry", choice)
            self.assertIn(f"$PREFIX$_{pm} value = $LOYAL$", fixed)
            self.assertIn(f"$PREFIX$_{other} value = scope:w20c_division_choice", first)
        for key, body in cases[:1] + cases[2:]:
            prefix = "$PREFIX$" if int(key) <= 32 else "w20c_vote"
            self.assertIn(f"{prefix}_{int(key):02d} value = scope:w20c_division_choice", body)
        commons = roll["w20c_division_supply_commons_effect"]
        self.assertRegex(commons, r"var:w20c_ayes = 16\s*}\s*set_variable = { name = w20c_vote_33 value = 2")
        self.assertRegex(commons, r"var:w20c_ayes > 16\s*}\s*save_scope_value_as = { name = w20c_division_cursor value = 34")
        self.assertEqual(list(range(34, 41)), [int(s) for s in re.findall(r"w20c_vote_(\d+) value = 0", commons)])
        challenge = self.effects["w20c_parliament_challenge_effect"]
        self.assertRegex(challenge, r"var:w20c_confidence_noes = 16\s*}\s*set_variable = { name = w20c_motion_33 value = 2")
        clear = roll["w20c_division_clear_motion_effect"]
        self.assertEqual([f"w20c_motion_{i:02d}" for i in range(1, 34)], re.findall(r"remove_variable = (\w+)", clear))
        for path in ("resignation", "step_down"):
            self.assertIn("w20c_division_clear_motion_effect = yes", self.effects[f"w20c_parliament_{path}_effect"])
        for path in ("return", "confidence_return", "replace"):
            self.assertNotIn("w20c_division_", self.effects[f"w20c_parliament_{path}_effect"])

    def test_history_and_assembly_inputs(self):
        people = dict(blocks(read(MOD / "history/characters/00_w20c_people.txt")))
        ministry = self.effects["w20c_parliament_ministry_effect"]
        self.assertEqual(["1300000358", "1300000174", "1300000373"], re.findall(r"character:(\d+)", ministry))
        self.assertEqual("Ramsay MacDonald", scalar(people["1300000358"], "name"))
        self.assertIn("w20c_hiring_macdonald_trigger = yes", ministry)
        self.assertEqual("Robert Gascoyne-Cecil", scalar(people["1300000174"], "name"))
        self.assertEqual("Stanley Baldwin", scalar(people["1300000373"], "name"))
        alternate = self.effects["w20c_parliament_alternate_effect"]
        self.assertEqual(["1300000022", "1300000339"], re.findall(r"character:(\d+)", alternate))
        self.assertEqual("Arthur Balfour", scalar(people["1300000022"], "name"))
        self.assertEqual("Neville Chamberlain", scalar(people["1300000339"], "name"))
        self.assertEqual(2, alternate.count("w20c_parliament_member_trigger = yes"))
        for member in re.findall(r"MEMBER = (\d+)", self.vote):
            self.assertIn(member, people)
        for body, value in [(self.vote, "republic_assembly_preparation_skill_value"),
                            (self.effects["w20c_parliament_bench_effect"], "ai_law_approval_opinion_value")]:
            self.assertIn("has_dlc_feature = silk_and_silver", body)
            self.assertIn("w20c_premier_found_trigger = yes", body)
            self.assertIn(value, body)

    def test_only_british_player_can_call_a_division_and_review_is_free(self):
        decision = dict(blocks(read(DECISION)))["w20c_parliament_decision"]
        self.assertEqual("0", scalar(decision, "ai_check_interval"))
        for entry in (dict(blocks(decision))["is_shown"],
                      *(dict(blocks(self.events[f"w20c_parliament.000{event}"]))["trigger"]
                        for event in (1, 2, 4))):
            self.assertIn("is_ai = no", entry)
            self.assertIn("w20c_parliament_reader_trigger = yes", entry)
        triggers = dict(blocks(read(TRIGGERS)))
        crown = triggers["w20c_parliament_crown_trigger"]
        for condition in ("primary_title = title:e_britannia", "has_government = feudal_government",
                          "is_independent_ruler = yes"):
            self.assertIn(condition, crown)
        self.assertIn("NOT = { title:e_britannia = { has_variable = w20c_supply_closed } }",
                      triggers["w20c_parliament_open_trigger"])
        self.assertIn("w20c_parliament_executive_trigger = yes", triggers["w20c_parliament_open_trigger"])
        self.assertIn("limit = { w20c_parliament_open_trigger = yes }", self.vote)
        self.assertIn("name = w20c_supply_closed value = 1 years = 1", self.vote)
        self.assertEqual(1, self.vote.count("add_gold ="))
        session = self.events["w20c_parliament.0001"]
        self.assertEqual([("25", "0"), ("75", "20")], re.findall(r"GRANT = (\d+) RESISTANCE = (\d+)", session))
        self.assertNotRegex(self.events["w20c_parliament.0002"], r"vote_effect|add_gold|add_prestige|set_variable")

    def test_all_player_text_and_probe_isolation(self):
        labels = re.findall(r'^ (\S+):0 "[^"\n]*"$', read(ENGLISH), re.M)
        self.assertEqual(len(labels), len(set(labels)))
        refs = set(re.findall(r"(?:desc|title|name|text|custom_tooltip) = (w20c_parliament\.[\w.]+)",
                              read(EVENTS) + read(DECISION)))
        refs.update("w20c_parliament_decision" + suffix for suffix in ("", "_desc", "_confirm", "_tooltip", "_effect"))
        self.assertEqual(refs, set(labels))
        variables = set(re.findall(r"\.Var\('(\w+)'\)", read(ENGLISH)))
        self.assertTrue(variables <= set(re.findall(r"name = (\w+)", read(EFFECTS))))
        self.assertIn("w20c_parliament_probe", dict(blocks(read(PROBE))))
        for file in (DECISION, EFFECTS, DIVISION, EVENTS, TRIGGERS, ENGLISH):
            self.assertTrue(file.read_bytes().startswith(codecs.BOM_UTF8), file)
            self.assertNotRegex(read(file), r"debug_log|w20c_parliament_probe|on_game_start")

    def test_probe_checks_both_constitutions_and_fallback(self):
        def report(year, *lines):
            metadata = ("proposer Salisbury", "lords veto", "silk on", "preparation active") if year == 1901 else (
                "proposer Baldwin", "lords override", "silk off")
            expanded = ("expanded commons 17 15", "expanded benches 15 1 1", "expanded lords 4 3",
                        "expanded balances 75 0", "expanded result granted", "expanded repeat blocked")
            confidence = ("challenge opened", "peers excluded", "ministry retained", "ministry changed once",
                          "replacement Balfour" if year == 1901 else "replacement Chamberlain",
                          "ministry persisted", "ministry handoff")
            return "\n".join("W20C_PARLIAMENT " + line for line in (
                "BEGIN", "tie rejected", "both passed", "repeat blocked", *metadata, *lines, *confidence, *expanded,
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
                       tied.replace("ministry retained", ""), tied.replace("ministry handoff", ""),
                       tied.replace("replacement Chamberlain", "replacement Balfour"),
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

    def test_confidence_is_once_per_commons_defeat_without_new_supply(self):
        self.assertIn("var:w20c_supply_passed = 0 var:w20c_ayes <= 16",
                      self.effects["w20c_parliament_check_defeat_effect"])
        triggers = dict(blocks(read(TRIGGERS)))
        self.assertIn("has_variable = w20c_confidence_pending", triggers["w20c_parliament_open_trigger"])
        self.assertIn("w20c_parliament_executive_trigger = yes", triggers["w20c_parliament_challenge_trigger"])
        challenge = self.events["w20c_parliament.0003"]
        self.assertIn("is_ai = no", dict(blocks(challenge))["trigger"])
        for effect in ("challenge", "resignation"):
            key = f"w20c_parliament_{effect}_effect"
            self.assertIn(key, challenge)
            self.assertIn("limit = { w20c_parliament_challenge_trigger = yes }", self.effects[key])
        for effect in ("challenge", "resignation", "confidence_return", "replace"):
            body = self.effects[f"w20c_parliament_{effect}_effect"]
            self.assertNotRegex(body, r"add_gold|add_prestige|change_title_holder|w20c_supply_closed|w20c_supply_grant")
        self.assertIn("remove_variable = w20c_confidence_pending", self.effects["w20c_parliament_confidence_return_effect"])
        self.assertIn("remove_variable = w20c_confidence_pending", self.effects["w20c_parliament_resignation_effect"])
        self.assertNotRegex(self.events["w20c_parliament.0004"], r"challenge_effect|resignation_effect|set_variable")
        self.assertIn("var:w20c_confidence_ayes > var:w20c_confidence_noes",
                      self.effects["w20c_parliament_confidence_return_effect"])

    def test_confidence_counts_ordinary_mps_and_a_casting_vote_only(self):
        challenge = self.effects["w20c_parliament_challenge_effect"]
        self.assertNotIn("w20c_contents", challenge)
        self.assertNotIn("w20c_ayes", challenge)
        title = dict(blocks(dict(blocks(challenge))["if"]))["title:e_britannia"]
        early, late = [body for key, body in blocks(title) if key in ("if", "else")]
        groups = [body for key, body in blocks(early) if key in ("if", "else")]
        other = sum(int(scalar(body, "SEATS")) for key, body in blocks(early)
                    if key == "w20c_parliament_bench_effect")
        self.assertEqual(13, other)
        opening = dict(blocks(late))["else"]
        for group, extra in ((groups[0], other), (groups[1], other), (opening, 0)):
            tally = sum(int(scalar(body, "SEATS")) for key, body in blocks(group)
                        if key == "w20c_parliament_bench_effect")
            fixed = (late if group == opening else group).count("name = w20c_confidence_noes add = 1")
            self.assertEqual(32, tally + fixed + extra)
        resolution = self.effects["w20c_parliament_confidence_return_effect"]
        self.assertIn("var:w20c_confidence_noes = 16", resolution)
        self.assertIn("change_variable = { name = w20c_confidence_noes add = 1 }", resolution)

    def test_1929_office_and_records_are_distinct(self):
        triggers = dict(blocks(read(TRIGGERS)))
        roster = triggers["w20c_parliament_conservative_trigger"]
        self.assertIn("game_start_date = 1929.1.1", roster)
        self.assertEqual({"1300000373", "1300000339"}, set(re.findall(r"character:(\d+)", roster)))
        self.assertIn("w20c_parliament_member_trigger = yes", roster)
        self.assertIn("w20c_parliament_crown_trigger = yes", roster)
        for rule in ("is_alive = yes", "is_imprisoned = no", "top_liege = title:e_britannia.holder"):
            self.assertIn(rule, triggers["w20c_parliament_member_trigger"])
        premier = dict(blocks(triggers["w20c_parliament_premier_trigger"]))
        self.assertIn("has_variable = w20c_labour_ministry", dict(blocks(premier["trigger_if"]))["limit"])
        self.assertIn("w20c_hiring_macdonald_trigger = yes", premier["trigger_if"])
        self.assertIn("w20c_parliament_crown_trigger = yes", premier["trigger_if"])
        self.assertIn("w20c_conservative_office_trigger = yes", premier["trigger_else"])
        office = triggers["w20c_conservative_office_trigger"]
        self.assertIn("w20c_parliament_conservative_trigger = yes", office)
        branches = dict(blocks(office))
        self.assertIn("has_variable = w20c_alternate_ministry", branches["trigger_if"])
        self.assertIn("this = character:1300000339", branches["trigger_if"])
        self.assertIn("this = character:1300000373", branches["trigger_else"])
        self.assertIn("w20c_parliament_premier_trigger = no", triggers["w20c_parliament_backbench_trigger"])
        # The unselected Conservative has not necessarily been premier yet.
        minutes = self.events["w20c_parliament.0004"]
        self.assertRegex(minutes, r"var:w20c_ministry_term > 1\s*}\s*}\s*desc = w20c_parliament\.0004\.backbench")
        for policy, role in [("reader", "conservative"), ("executive", "premier")]:
            choices = dict(blocks(triggers[f"w20c_parliament_{policy}_trigger"]))["OR"]
            self.assertEqual({"crown", role}, set(re.findall(r"w20c_parliament_(\w+)_trigger = yes", choices)))
        session = self.events["w20c_parliament.0001"]
        for key, option in blocks(session):
            if key != "option":
                continue
            if "w20c_parliament_vote_effect" in option:
                self.assertIn("w20c_parliament_open_trigger = yes", dict(blocks(option))["trigger"])
            if "trigger_event = w20c_parliament.0003" in option:
                self.assertIn("w20c_parliament_challenge_trigger = yes", dict(blocks(option))["trigger"])

    def test_ministerial_supply_changes_only_the_crowns_balance(self):
        permitted = dict(blocks(dict(blocks(self.vote))["if"]))
        treasury = permitted["title:e_britannia.holder"]
        self.assertIn("var:w20c_supply_passed = 1", treasury)
        self.assertIn("add_gold = $GRANT$", treasury)
        self.assertIn("add_prestige = -25", treasury)
        self.assertEqual(1, read(EFFECTS).count("add_gold ="))
        self.assertEqual(1, read(EFFECTS).count("add_prestige ="))
        self.assertIn("name = w20c_supply_closed value = 1 years = 1", permitted["title:e_britannia"])
        self.assertNotRegex(read(EVENTS) + read(EFFECTS), r"change_title_holder|change_player|set_government")

    def test_voluntary_resignation_needs_confirmation_and_a_current_mandate(self):
        triggers = dict(blocks(read(TRIGGERS)))
        available = triggers["w20c_parliament_can_step_down_trigger"]
        self.assertIn("w20c_parliament_premier_trigger = yes", available)
        self.assertIn("NOT = { has_variable = w20c_confidence_pending }", available)
        self.assertIn("NOT = { has_variable = w20c_resignation_closed }", available)
        self.assertIn("var:w20c_ministry_term = scope:w20c_departure_term",
                      triggers["w20c_parliament_same_term_trigger"])
        session = self.events["w20c_parliament.0001"]
        self.assertIn("trigger_event = w20c_parliament.0005", session)
        self.assertNotIn("w20c_parliament_step_down_effect", session)
        confirmation = self.events["w20c_parliament.0005"]
        self.assertIn("name = w20c_departure_term value = var:w20c_ministry_term", confirmation)
        cancel, confirm = [body for key, body in blocks(confirmation) if key == "option"]
        self.assertIn("trigger_event = w20c_parliament.0001", cancel)
        self.assertNotIn("w20c_parliament_step_down_effect", cancel)
        self.assertIn("w20c_parliament_step_down_effect = yes", confirm)
        resign = self.effects["w20c_parliament_step_down_effect"]
        for gate in ("w20c_parliament_can_step_down_trigger", "w20c_parliament_same_term_trigger"):
            self.assertIn(f"{gate} = yes", confirm)
            self.assertIn(f"{gate} = yes", resign)
        self.assertIn("name = w20c_confidence_result value = 4", resign)
        self.assertIn("w20c_parliament_replace_effect = yes", resign)
        replace = self.effects["w20c_parliament_replace_effect"]
        self.assertIn("name = w20c_resignation_closed value = 1 years = 1", replace)
        self.assertIn("name = w20c_ministry_term value = 1", replace)
        self.assertIn("name = w20c_ministry_term add = 1", replace)
        self.assertNotRegex(resign + replace, r"w20c_supply_|add_gold|add_prestige|w20c_parliament_vote_effect")

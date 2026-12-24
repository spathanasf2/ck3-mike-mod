"""Check the controls and the player-facing numbers against executable script."""
import re
import unittest

from tools import bill_reload, westminster, westminster_laws as laws
from tools.build import MOD
from tools.script import blocks, read


class LawsTabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui, actions, cls.labels = [data.decode("utf-8-sig") for _, data in westminster.generate()]
        cls.guards = dict(blocks(actions))
        cls.effects = read(MOD / "common/scripted_effects/w20c_statute.txt")

    def test_all_pledges_use_the_displayed_member_and_odds(self):
        target = set()
        for row in westminster.seats():
            seat = row["seat"]
            if seat not in laws.MP:
                continue
            target.add(seat)
            first, repeal, why = laws.MP[seat]
            member = row["character_id"]
            self.assertRegex(self.effects, rf"MEMBER = {member} BASE = {first} REPEAL = {repeal} \}}\s+"
                                          rf"w20c_bill_pledge_effect = \{{ SEAT = w20c_bill_{seat} ")
            for key, text in ((f"enact_{seat}", f"{first}%"), (f"repeal_{seat}", f"{repeal}%"),
                              (f"member_{seat}", row["name"]), (f"lean_{seat}", why)):
                self.assertIn(text, next(line for line in self.labels.splitlines()
                                         if line.startswith(f" w20c_house_{key}:")))
            for action in ("lobby", "whip"):
                handler = self.guards[f"w20c_house_{action}_{seat}"]
                self.assertEqual(handler.count(f"MEMBER = {member} SEAT = {seat}"), 3)
                self.assertEqual(handler.count(f"w20c_can_{action}_trigger"), 2)
                self.assertIn(f"w20c_{action}_effect", handler)
        self.assertEqual(target, {"03", "22", "23", "24", "25", "26", "27", "30"})

    def test_hiring_preview_matches_the_executable_vote(self):
        for seat, (base, _, _) in laws.MP.items():
            match = re.search(rf"SEAT = w20c_bill_{seat} [^}}]+HIRING = (\d+)", self.effects)
            self.assertIsNotNone(match)
            hiring = int(match[1])
            if hiring == base:
                self.assertNotIn(f"w20c_house_preview_{seat}:", self.labels)
                continue
            color = "#P" if hiring > base else "#N"
            self.assertIn(f'w20c_house_preview_{seat}:0 "{base} → {color} {hiring}%#!"', self.labels)
            self.assertIn(f'w20c_house_changed_{seat}:0 "{color} {hiring}%#!"', self.labels)
        self.assertIn("Local order · 25 gold", self.labels)
        self.assertIn("First order costs 25 gold", self.labels)

    def test_debate_dates_and_confirmation(self):
        self.assertEqual(self.gui.count(laws.gui("debate_start", "Execute")), 1)
        self.assertIn(laws.until("debate_reply_day"), self.labels)
        self.assertIn(laws.until("debate_vote_day"), self.labels)
        self.assertIn("Start debate", self.labels)
        self.assertIn("14-day debate", self.labels)
        self.assertIn("w20c_house_roads_return:", self.labels)
        self.assertIn("w20c_house_roads_date:", self.labels)
        self.assertIn("GetVariableSystem.Set('w20c_house_timetable','yes')", self.gui)
        self.assertIn(laws.both(laws.gui("bill_ready"), laws.neg(laws.DEBATE), laws.neg(laws.CONFIRM)), self.gui)

    def test_every_action_rechecks_authority(self):
        handlers = [body for body in self.guards.values() if "is_valid" in body]
        self.assertEqual(len(handlers), 18)
        for body in handlers:
            self.assertEqual(body.count("is_ai = no game_start_date = 1929.1.1"), 2)
            self.assertNotRegex(body, r"add_hook|add_gold|set_player_character|set_variable")
        for key, gate in (("order","order_open"), ("bill_call","can_call_bill")):
            self.assertEqual(self.guards["w20c_house_"+key].count(f"w20c_{gate}_trigger = yes"), 2)
        handover = dict(blocks(read(MOD / "common/scripted_effects/w20c_parliament_effects.txt")))
        self.assertIn("w20c_whips_clear_effect", handover["w20c_parliament_replace_effect"])

    def test_act_and_order_are_distinct_from_supply(self):
        for field in ["bill_ayes", "bill_noes", "bill_contents", "bill_not_contents", "bill_passed",
                      "bill_repeal", "bill_closed", "order_closed", "paid_count", "pledge_count"]:
            self.assertIn("w20c_" + field + "'", self.labels)
        self.assertIn("20 gold", self.labels)
        self.assertIn("20% prosperity growth", self.labels)
        self.assertIn("remove_short_term_gold = 20", self.effects)
        self.assertIn("prosperity_growth_factor = 0.2", read(MOD / "common/modifiers/w20c_statute.txt"))
        self.assertIn("modifier = w20c_roads_modifier years = 1", self.effects)
        self.assertIn("10 prestige", self.labels)
        self.assertIn("add_prestige_no_experience = -10", read(MOD / "common/scripted_effects/w20c_whips.txt"))
        for n in range(1, 41):
            self.assertIn(f"w20c_bill_{n:02}", self.guards["w20c_house_bill_record"])
            self.assertIn(f"w20c_house_bill_{n:02}:0", self.labels)
        self.assertNotRegex(self.gui, "w20c_test|w20cbillprobe|w20csave")
        self.assertEqual(self.gui.count('name = "w20c_house_launcher"'), 1)
        self.assertEqual(len(re.findall('w20c_house_bill_call.*Execute', self.gui)), 1)


class ReloadTests(unittest.TestCase):
    def test_missing_serialization_or_changed_vote_fails(self):
        def stages(*items):
            return "".join(f": W20C_SAVE {item}\n" for item in items)
        record = "".join(f": W20C_BILL record {n:02} 1\n" for n in range(1, 41))
        record += ": W20C_BILL record totals 32 0 7 0 1 0\n: W20C_BILL record act 1\n"
        reload = stages("ready") + "Savegame time\nSetting idler 'Load Save'\nCGameState::InitPostRead\n"
        reload += "Setting idler 'In Game'\n" + stages("Baldwin")
        vote = stages("vote") + record + stages("outcome")
        end = stages("challenged","confidence") + record + stages("outcome","END")
        for after in (False, True):
            trace = (stages("pledged") + vote + reload + record + stages("outcome") if after
                     else stages("pledged") + reload + stages("pledged") + vote) + end
            self.assertFalse(bill_reload.check(trace, "", after)[2])
            for field in ("Savegame time", "CGameState::InitPostRead", "pledged", "confidence", "30 1", "05 1"):
                self.assertTrue(bill_reload.check(trace.replace(field, "lost", 1), "", after)[2])

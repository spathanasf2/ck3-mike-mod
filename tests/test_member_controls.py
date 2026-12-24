"""Check that each binding in the two living registers follows its seat."""
import unittest

from tools import election, voices, westminster
from tools.government import titles
from tools.script import blocks


class MemberControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel, bindings, cls.labels = [data.decode('utf-8-sig') for _,data in westminster.generate()]
        cls.actions = dict(blocks(bindings))

    def test_member_rolls_skip_ineligible_seats_and_keep_current_holders(self):
        for kind, count in (("supply",39),("confidence",32)):
            for vote,side in (("yes","ayes"),("no","noes")):
                total = 0
                for seat,title in enumerate(titles(),1):
                    key = f"w20c_house_{kind}_{seat:02}_{vote}"
                    if seat == 33 or (seat > 33 and kind == "confidence"):
                        self.assertNotIn(key,self.actions)
                        continue
                    binding = self.actions[key]
                    self.assertIn(f"LIST = w20c_{kind}_voice_{side} FAMILY = title:{title}",binding)
                    self.assertIn(key,self.labels)
                    if f"{seat:02}" in election.ROTATED:
                        self.assertIn(f"title:c_nf_w20c_return_{seat:02}",binding)
                    total += 1
                self.assertEqual(total,count)

    def test_pressure_markers_follow_the_active_family_and_question(self):
        for kind in ("supply","confidence"):
            for seat,title in enumerate(titles(),1):
                key = f"w20c_house_{kind}_{seat:02}_bound"
                if seat == 33 or (kind == "confidence" and seat > 33):
                    self.assertNotIn(key,self.actions)
                    continue
                self.assertIn(f"LIST = w20c_{kind}_pressure FAMILY = title:{title}",self.actions[key])
                if f"{seat:02}" in election.ROTATED:
                    self.assertIn(f"w20c_{kind}_pressure FAMILY = title:c_nf_w20c_return_{seat:02}",self.actions[key])
                self.assertIn(key,self.labels)
        self.assertIn("Not Content*",self.labels)
        self.assertIn("An asterisk marks",self.labels)

    def test_booking_confirmation_and_access_to_previous_votes(self):
        for kind in ("supply","confidence"):
            self.assertEqual(self.panel.count(westminster.gui("request_"+kind,"Execute")),1)
            for side in ("yes","no"):
                self.assertEqual(self.panel.count(westminster.gui(kind+"_"+side,"Execute")),1)
        self.assertIn(voices.until("estimates_vote_day"),self.labels)
        self.assertIn(voices.RECORD,self.panel)
        self.assertIn("Next supply",self.labels)
        self.assertIn("Aye · Remove",self.labels)
        self.assertIn("No · Keep",self.labels)

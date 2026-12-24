import unittest

from tools.continuity import check
from tools.realm_check import FREE_STATE, check_britain


class CampaignTests(unittest.TestCase):
    def test_continuity_requires_a_reload_before_the_next_day(self):
        trace = """W20C_CONTINUITY recorded
Savegame time 0
Setting idler 'Load Save'
CGameState::InitPostRead
Setting idler 'In Game'
W20C_CONTINUITY date 2 January, 1929
W20C_CONTINUITY observer
W20C_CONTINUITY crown
W20C_CONTINUITY division
W20C_CONTINUITY ministry
W20C_CONTINUITY tour
W20C_CONTINUITY destinations
W20C_CONTINUITY first day
W20C_CONTINUITY before 31 December, 1929
W20C_CONTINUITY still closed
W20C_CONTINUITY anniversary 1 January, 1930
W20C_CONTINUITY reopened
W20C_CONTINUITY voted again
W20C_CONTINUITY after 2 January, 1930
W20C_CONTINUITY new record
W20C_CONTINUITY motion decided
W20C_CONTINUITY resigned once
W20C_CONTINUITY two years 2 January, 1931
W20C_CONTINUITY visits expired
W20C_CONTINUITY three years 1 January, 1932
W20C_CONTINUITY tour timer expired
W20C_CONTINUITY END"""
        self.assertFalse(check(trace, 1929))
        short = trace.split("W20C_CONTINUITY before")[0]
        self.assertTrue(check(short, 1929, first_day=True))
        short = short.replace("observer", "player")
        self.assertTrue(check(short, 1929, first_day=True))
        transfers = ["playing Russia", "playing China", "returned to Britain"]
        short = short.replace("W20C_CONTINUITY first day", "".join(
            f"W20C_CONTINUITY {entry}\n" for entry in transfers + ["first day"]))
        self.assertFalse(check(short, 1929, first_day=True))
        for entry in transfers:
            self.assertTrue(check(short.replace(entry, ""), 1929, first_day=True))
        self.assertTrue(check(short, 1929))
        self.assertTrue(check(trace, 1901))
        for line in trace.splitlines():
            self.assertTrue(check(trace.replace(line, ""), 1929), line)
        self.assertTrue(check("file: tests/other.txt\n" + trace, 1929))

    def test_uk_limit_and_irish_administration_are_independent_checks(self):
        signals = ["BEGIN", "capacity within", "dublin_top Crown", "ulster direct", "END"]
        early = signals + ["date 1901", "ireland shared", "dublin Irish_vassal"]
        self.assertEqual(check_britain(1901, early + ["vassals 58 limit 60"]), [])
        self.assertTrue(check_britain(1901, early + ["vassals 71 limit 60"]))
        late = signals + ["date 1929", "vassals 55 limit 60", "contract protected", "ireland dominion",
                          "executive Cosgrave", "dublin Irish_domain"]
        self.assertEqual(len(FREE_STATE), 12)
        self.assertTrue({"c_ulster", "c_oriel"}.isdisjoint(FREE_STATE))
        counties = ["county " + key for key in sorted(FREE_STATE)]
        self.assertEqual(check_britain(1929, late + counties), [])
        for changed in [late + counties[1:], late + counties + ["county c_ulster"],
                        late[:-1] + counties, late + counties + counties[:1]]:
            self.assertTrue(check_britain(1929, changed))

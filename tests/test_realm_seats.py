import unittest

from tools.build import MOD, TITLES
from tools.playtest import realm_seats
from tools.script import blocks, read
from tools.switch_check import generate, targets
from tools.validate import check_seats, dated_titles


class RealmSeatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        errors = []
        cls.titles = dated_titles(dict(blocks(read(MOD / TITLES))), errors)
        if errors:
            raise ValueError(errors)

    def test_all_territorial_rulers_have_one_seat_each(self):
        errors = []
        check_seats(self.titles, errors)
        self.assertEqual(errors, [])
        for year, least in [(1901, 250), (1929, 250)]:
            roster = targets(MOD, year)
            seats = realm_seats(year)
            count = len(seats)
            self.assertGreater(count, least)
            self.assertEqual(len(set(seats.values())), count)
            # Local rulers who hold only a county need no separate seat.
            crowned = {holder for title, holder in roster.items() if title[0] != "c"}
            self.assertEqual({roster[k] for k in seats}, crowned)
            self.assertEqual(generate(MOD, year, seats).count(" missing_seat"), count)

    def test_regression_in_any_link_fails_validation(self):
        for key, field in [("c_moskva", "holder"), ("c_moskva", "liege"),
                           ("b_london", "holder"), ("e_russia", "holder")]:
            with self.subTest(key=key, field=field):
                altered = {**self.titles[1929], key: {**self.titles[1929][key], field: "0"}}
                errors = []
                check_seats({1929: altered}, errors)
                self.assertTrue(errors)

    def test_dated_seats_and_personal_unions(self):
        early, late = realm_seats(1901), realm_seats(1929)
        self.assertEqual((early["e_russia"], late["e_russia"]), ("c_vodi", "c_moskva"))
        self.assertEqual((early["h_china"], late["h_china"]), ("c_youzhou", "c_jiangning"))
        self.assertNotIn("k_norway", early)
        self.assertIn("k_norway", late)
        self.assertNotIn("e_goryeo", late)

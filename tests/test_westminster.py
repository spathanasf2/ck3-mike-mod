import re
import unittest

from tools import division_probe, westminster
from tools.build import MOD, PEOPLE
from tools.script import blocks, read


class WestminsterTests(unittest.TestCase):
    def test_roster_and_existing_profiles(self):
        members = westminster.seats()
        self.assertEqual(len(members), 40)
        self.assertEqual(members[32]["name"], "Edward FitzRoy")
        self.assertEqual(len({row["name"] for row in members}), 40)
        people = {key for path in PEOPLE for key, _ in blocks(read(MOD / path))}
        self.assertEqual(len({row["character_id"] for row in members}), 40)
        for member in members:
            self.assertIn(member["character_id"], people)

    def test_two_standalone_widgets_and_all_bindings(self):
        panel, laws, labels = [b.decode("utf-8-sig") for _, b in westminster.generate()]
        registered = read(MOD / "gui/scripted_widgets/w20c_house.txt")
        actions = dict(blocks(read(MOD / "common/scripted_guis/w20c_house.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_declarations.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_hiring.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_debate.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_election.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_voices.txt")))
        actions.update(blocks(read(MOD / "common/scripted_guis/w20c_estimates.txt")))
        actions.update(blocks(laws))
        for key in ("w20c_house_launcher", "w20c_house_window", "w20c_house_bridge"):
            self.assertEqual(registered.count(f"gui/w20c_westminster.gui = {key}"), 1)
            self.assertEqual(panel.count(f'name = "{key}"'), 1)
        self.assertEqual(panel.count("{"), panel.count("}"))
        self.assertIn("IsPauseMenuShown", panel)
        self.assertIn("w20c_parliament_reader_trigger", actions["w20c_house_access"])
        self.assertEqual(set(re.findall(r"GetScriptedGui\('([^']+)'\)", panel+labels)), set(actions))
        loc = set(re.findall(r"(?m)^ (w20c_house_\w+):0 ", labels))
        self.assertTrue(set(re.findall(r'(?:text|tooltip) = "(w20c_house_\w+)"', panel)) <= loc)
        for n in range(1, 41):
            self.assertIn(f"w20c_house_name_{n:02}", loc)
            self.assertIn(f"w20c_house_vote_{n:02}", loc)
            self.assertIn(f"w20c_vote_{n:02}", actions["w20c_house_supply"])
            self.assertEqual(f"w20c_house_motion_{n:02}" in loc, n <= 33)
            self.assertEqual(f"w20c_motion_{n:02}" in actions["w20c_house_motion"], n <= 33)

    def test_only_the_authorized_player_can_submit(self):
        actions = dict(blocks(read(MOD / "common/scripted_guis/w20c_house.txt")))
        for key, gate in (("ordinary", "open"), ("expanded", "open"),
                          ("divide", "challenge"), ("session", "reader")):
            body = actions["w20c_house_"+key]
            for guard in ("is_ai = no", "game_start_date = 1929.1.1", f"w20c_parliament_{gate}_trigger = yes"):
                self.assertEqual(body.count(guard), 2)
        self.assertNotRegex(str(actions), r"set_player_character|set_variable|add_gold|add_prestige")
        self.assertIn("GRANT = 25 RESISTANCE = 0", actions["w20c_house_ordinary"])
        self.assertIn("GRANT = 75 RESISTANCE = 20", actions["w20c_house_expanded"])
        self.assertIn("w20c_parliament_challenge_effect", actions["w20c_house_divide"])

    def test_ballot_check_catches_mismatched_seats_and_tallies(self):
        markers = ["successor", "cleared motion only", "END"]
        for kind, roll, totals in (
            ("ordinary", "1"*21 + "2"*11 + "0" + "1"*5 + "22", "21 11 5 2 21 0 0"),
            ("expanded", "1"*16 + "2"*17 + "0"*7, "16 17 0 0 16 0 0"),
            ("motion", "2"*16 + "1"*16 + "2", "16 17"),
        ):
            markers.extend(f"{kind} {n:02} {code}" for n, code in enumerate(roll, 1))
            markers.append(f"{kind} totals {totals}")
        self.assertEqual(division_probe.check(markers), [])
        for i in range(len(markers)):
            self.assertTrue(division_probe.check(markers[:i] + markers[i+1:]))
        for field in ("ordinary 01 1", "expanded 33 2", "expanded 34 0", "motion 02 2", "motion 33 2"):
            altered = list(markers)
            altered[markers.index(field)] = field[:-1] + ("1" if field[-1] != "1" else "2")
            self.assertTrue(division_probe.check(altered))

"""Packaging repairs leave the editable history alone and change only what they name."""
import re
import unittest

from tools import repairs
from tools.build import MOD, PEOPLE
from tools.script import blocks, read, scalar


class RepairTests(unittest.TestCase):
    def test_children_get_one_trait_that_lapses(self):
        source = "\n# X\n".join(read(MOD / p) for p in PEOPLE)
        output, found = repairs.childhood(source)
        before, after = dict(blocks(source)), dict(blocks(output))
        self.assertEqual(list(before), list(after))
        self.assertEqual({k for k in before if before[k] != after[k]}, {k for k, _ in found})
        self.assertEqual(len(found), len({k for k, _ in found}))
        for person, year in (("1300000014", 1901), ("1300000324", 1929), ("1300000205", 1929)):
            self.assertIn((person, year), found)
        for person, year in found:
            traits = re.findall(rf"{year}\.1\.1 = \{{ trait = (\w+) \}}", after[person])
            self.assertEqual(len(traits), 1)
            self.assertIn(traits[0], repairs.CHILDHOOD)
            # Nobody who is a child in 1901 should still be one in 1929.
            if year == 1901:
                death = re.search(r"(\d+)\.\d+\.\d+\s*=\s*\{\s*death", before[person])
                if not death or int(death[1]) >= 1929:
                    self.assertIn(f"remove_trait = {traits[0]}", after[person])

    def test_only_trade_posts_leave_the_provinces(self):
        source = read(MOD / repairs.PROVINCES)
        output = repairs.trade_posts(source)
        self.assertEqual(source.count("\n"), output.count("\n"))
        self.assertEqual([line for line in output.splitlines()
                          if re.search(r"^[^#]*\btrade_post\s*=", line)], [])
        kept = [line for line in output.splitlines() if line.strip()]
        lines = iter(source.splitlines())
        self.assertTrue(all(any(line == other for other in lines) for line in kept))

    def test_heads_of_faith_share_the_faith(self):
        people = dict(blocks(read(MOD / PEOPLE[1])))
        titles = dict(blocks(read(MOD / "history/titles/00_w20c_consolidated_title_history.txt")))
        for title, faith in (("k_orthodox", "orthodox"), ("d_apostolic_church", "armenian_apostolic"),
                             ("d_coptic_papacy", "miaphysitism"), ("d_manichean", "manichaean_faith"),
                             ("d_patriarchate_in_the_east", "nestorian"), ("d_samaritan", "samaritan")):
            for _, entry in blocks(titles[title]):
                self.assertEqual(scalar(people[scalar(entry, "holder")], "faith"), faith)

    def test_no_barony_is_emptied_between_the_starts(self):
        for key, body in blocks(read(MOD / "history/titles/00_w20c_consolidated_title_history.txt")):
            if key.startswith("b_"):
                holders = [scalar(entry, "holder") for _, entry in blocks(body)]
                self.assertFalse(holders[0] != "0" and holders[-1] == "0", key)

    def test_every_member_house_shows_its_own_shield(self):
        folder = MOD / "common/coat_of_arms/coat_of_arms"
        houses = {}
        for path in (MOD / "common/dynasty_houses").glob("*.txt"):
            houses.update(blocks(read(path)))
        shields = dict(re.findall(r"(?m)^(\w+) = (\w+)$", read(folder / "94_w20c_houses.txt")))
        for name in ("92_w20c_electors.txt", "93_w20c_return.txt"):
            for dynasty, _ in blocks(read(folder / name)):
                own = [h for h, shield in shields.items() if shield == dynasty and h in houses]
                self.assertEqual(len(own), 1, dynasty)
        self.assertEqual(shields["house_w20c_windsor_british"], "k_england")

    def test_the_crown_passes_whole(self):
        rule = dict(blocks(read(MOD / "common/scripted_triggers/zz_w20c_succession.txt")))
        self.assertEqual({"historical_succession_access_single_heir_succession_law_trigger",
                          "administrative_tier_allows_independence"}, set(rule))
        body = rule["historical_succession_access_single_heir_succession_law_trigger"]
        otherwise = body[body.index("trigger_else"):]
        self.assertIn("has_title = title:e_britannia", otherwise)
        # Britain adds one line to CK3's own list. The other realms stay on it.
        for realm in ("k_austria", "h_china", "e_hindustan", "e_france"):
            self.assertIn(f"has_title = title:{realm}", otherwise)

    def test_medieval_setup_is_switched_off(self):
        effects = dict(blocks(read(MOD / "common/scripted_effects/zz_w20c_medieval_orders.txt")))
        self.assertEqual(set(effects), {"set_up_historical_monastic_orders_effect",
                         "set_up_historical_military_orders_effect", "setup_tributaries_effect"})
        for body in effects.values():
            self.assertIn("always = no", body)

    def test_every_bookmark_card_has_an_office_and_a_description(self):
        text = {}
        for path in (MOD / "localization/english").glob("*.yml"):
            text.update(re.findall(r'(?m)^ +([\w.-]+):\d? "(.*)"', read(path)))
        cards = set(re.findall(r'name = "?(bookmark_w20c_\w+)', "".join(
            read(p) for p in (MOD / "common/bookmarks/bookmarks").glob("*.txt"))))
        self.assertEqual(len(cards), 143)
        for card in cards:
            self.assertTrue(text.get(card + "_subheading"), card)
            self.assertGreater(len(text.get(card + "_desc", "")), 60, card)


if __name__ == "__main__":
    unittest.main()

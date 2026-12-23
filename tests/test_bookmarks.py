import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.bookmarks import stats, validate


class BookmarkTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.mod = Path(directory.name)
        self.people = {
            "1300000001": """
                female = yes culture = "english" dynasty_house = house_a
                1865.6.3 = { birth = yes }
                1936.1.20 = { death = yes }
                1917.7.17 = { dynasty_house = house_b }
            """
        }
        self.titles = {}
        self.write("common/dynasty_houses/test.txt", "house_a = {}\nhouse_b = {}\n")
        for year, house in [(1901, "house_a"), (1929, "house_b")]:
            self.titles[year] = {
                "k_test": {"holder": "1300000001", "government": "administrative_government"}
            }
            group = f"bm_group_w20c_{year}"
            key = f"bm_w20c_{year}_test"
            name = f"bookmark_w20c_{year}_001"
            self.write(
                f"common/bookmarks/groups/{year}.txt",
                f"{group} = {{ default_start_date = {year}.1.1 }}",
            )
            self.write(
                f"common/bookmarks/bookmarks/{year}.txt",
                f"""{key} = {{
                    start_date = {year}.1.1 is_playable = yes group = {group}
                    character = {{
                        name = "{name}" dynasty_house = {house} dynasty_splendor_level = 1
                        type = female birth = 1865.06.03
                        title = k_test history_id = 1300000001
                        government = administrative_government culture = english
                        position = {{ 450 380 }}
                    }}
                }}""",
            )
            self.write(
                f"localization/english/{year}.yml",
                f'l_english:\n {group}:0 "{year}"\n {key}:0 "Test"\n'
                f' {key}_desc:0 "Description"\n {name}:0 "Leader"\n',
            )
            self.write(f"gfx/interface/bookmarks/{key}.dds", b"DDS |" + bytes(124))

    def write(self, path, data):
        target = self.mod / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            target.write_bytes(data)
        else:
            target.write_text(data, encoding="utf-8-sig")

    def errors(self):
        return "\n".join(validate(self.mod, self.people, self.titles))

    def test_returning_leader_uses_dated_house_and_normalized_birth(self):
        self.assertEqual(self.errors(), "")
        self.assertEqual(
            stats(self.mod),
            dict(bookmarks=2, cards_1901=1, cards_1929=1, leaders=1, backgrounds=2),
        )

    def test_history_and_explicit_government_must_match(self):
        self.titles[1901]["k_test"]["holder"] = "1300000002"
        self.titles[1929]["k_test"]["government"] = "feudal_government"
        errors = self.errors()
        self.assertIn("k_test holder is 1300000002 on 1901", errors)
        self.assertIn("feudal_government", errors)
        del self.titles[1929]["k_test"]["government"]
        self.assertNotIn("government", self.errors())

    def test_card_drift_and_dead_leader(self):
        self.people["1300000001"] = """
            culture = french dynasty_house = house_a
            1865.6.4 = { birth = yes }
            1929.1.1 = { death = yes }
        """
        errors = self.errors()
        for field in ("culture", "type", "birth", "dynasty_house", "not alive on 1929"):
            self.assertIn(field, errors)
        self.assertNotIn("not alive on 1901", errors)

    def test_missing_house_and_duplicate_card(self):
        path = "common/bookmarks/bookmarks/1929.txt"
        page = (self.mod / path).read_text(encoding="utf-8-sig")
        self.write(path, page.replace("dynasty_house = house_b", "") + page)
        errors = self.errors()
        self.assertIn("dynasty_house '', history has 'house_b'", errors)
        self.assertIn("duplicate bookmark bm_w20c_1929_test", errors)
        self.assertIn("duplicate selector card", errors)

    def test_missing_or_invalid_assets_and_labels(self):
        (self.mod / "gfx/interface/bookmarks/bm_w20c_1901_test.dds").unlink()
        self.write("gfx/interface/bookmarks/bm_w20c_1929_test.dds", b"DDS ")
        self.write("localization/english/1901.yml", 'l_english:\n bookmark_nomads_test:0 "Stale"')
        errors = self.errors()
        for failure in (
            "missing bookmark background", "invalid bookmark background",
            "bm_w20c_1901_test_desc", "unrelated bookmark override",
        ):
            self.assertIn(failure, errors)

    def test_missing_references(self):
        self.people.clear()
        self.titles.clear()
        self.write("common/bookmarks/groups/1901.txt", "")
        self.write("common/dynasty_houses/test.txt", "")
        errors = self.errors()
        for failure in (
            "missing character history", "missing title", "mismatched group", "unknown dynasty_house",
        ):
            self.assertIn(failure, errors)

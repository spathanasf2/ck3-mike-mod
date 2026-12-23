import re
import unittest

from tools.names import render


class NameRendering(unittest.TestCase):
    def test_dated_changes_repeated_names_and_unicode(self):
        source = (
            '1300000001 = {\n\tname = "Édouard"\n'
            '\t1901.1.1 = { dynasty_house = example name = "Edward VII" }\n}\n'
            '1300000002 = { name="Édouard" }\n'
        )
        history, english = render(source)
        self.assertTrue(english.startswith("l_english:\n"))
        keys = re.findall(r'"(w20c_name_\w+)"', history)
        self.assertEqual(3, len(keys))
        self.assertEqual(keys[0], keys[2])
        self.assertNotEqual(keys[0], keys[1])
        table = dict(re.findall(r'^ (\w+):0 "(.*)"$', english, re.M))
        self.assertEqual({keys[0]: "Édouard", keys[1]: "Edward VII"}, table)
        for key, literal in table.items():
            history = history.replace(key, literal)
        self.assertEqual(source, history)

    def test_named_and_placeholder_ranges_share_a_table(self):
        source = (
            '1300000003 = { name = "Shared" }\n# split\n'
            '1100000000 = { name = "Other" }\n'
            '1200000000 = { name = "Shared" }\n'
        )
        history, english = render(source)
        self.assertIn("\n# split\n", history)
        keys = re.findall(r'"(w20c_name_\w+)"', history)
        self.assertEqual(3, len(keys))
        self.assertEqual(keys[0], keys[2])
        self.assertNotEqual(keys[0], keys[1])
        self.assertEqual(3, len(english.splitlines()))

    def test_other_records_and_comments_untouched(self):
        source = (
            '1234 = { name = "Vanilla" }\n'
            '1300000003 = {\n# name = "Comment" }\n'
            '    other_name = "Non-name { text" name = "Anne \\"Anna\\""\n}\n'
        )
        history, english = render(source)
        self.assertEqual(2, len(english.splitlines()))
        self.assertIn(r'"Anne \"Anna\""', english)
        self.assertEqual(source.replace(r'"Anne \"Anna\""', '"NEW"'),
                         re.sub(r'"w20c_name_\w+"', '"NEW"', history))

    def test_reordering_does_not_change_keys(self):
        a = '1300000001 = { name = "One" }\n'
        b = '1300000002 = { name = "Two" }\n'
        self.assertEqual(render(a + b)[1], render(b + a)[1])

import unittest

from tools.build import render_titles
from tools.script import blocks, scalar
from tools.validate import dated_titles


def history(key, holder="1", extra=""):
    return (key + " = { " + " ".join(f"{year}.1.1 = {{ holder = {holder} {extra} }}"
                                      for year in (1901, 1929)) + " }\n")


class HistoryTests(unittest.TestCase):
    def test_reader_handles_quoted_hashes_comments_braces_and_repeated_fields(self):
        text = 'event = { name = "A # }" # }\n child = {} } event = { x = 1 }'
        parsed = list(blocks(text))
        self.assertEqual([key for key, _ in parsed], ["event", "event"])
        self.assertEqual(scalar(parsed[0][1], "name"), "A # }")
        self.assertEqual(list(blocks(parsed[0][1])), [("child", "")])
        self.assertEqual(scalar(parsed[1][1], "x"), "1")

    def test_malformed_script_is_rejected(self):
        for text in ("a = {", "a = {}}", 'a = { name = "bad }'):
            with self.assertRaises(ValueError):
                list(blocks(text))

    def test_parent_first_order_and_stable_history(self):
        source = "".join(history(k) for k in
                         ("b_london", "d_one", "k_test", "e_test", "c_one", "d_two", "h_test"))
        result = render_titles(source, {})
        self.assertEqual([k for k, _ in blocks(result)],
                         ["h_test", "e_test", "k_test", "d_one", "d_two", "c_one", "b_london"])
        self.assertEqual(dict(blocks(result)), dict(blocks(source)))

    def test_suppression_preserves_all_other_baronies(self):
        source = history("b_capital") + history("b_empty", "0") + history("b_castle")
        filtered = render_titles(source, {"b_capital": ("1", "1")})
        self.assertEqual(list(dict(blocks(filtered))), ["b_castle"])
        with self.assertRaises(ValueError):
            render_titles(source, {"b_capital": ("1", "2")})
        with self.assertRaises(ValueError):
            render_titles(history("b_capital", extra="effect = {}"), {"b_capital": ("1", "1")})

    def test_equal_rank_and_barony_lieges_are_rejected(self):
        text = history("k_one", extra="liege = k_two") + history("k_two")
        text += history("b_one", extra="de_jure_liege = k_two")
        errors = []
        dated_titles(dict(blocks(text)), errors)
        self.assertEqual(sum("must rank higher" in e for e in errors), 2)
        self.assertEqual(sum("baronies cannot" in e for e in errors), 2)

    def test_missing_start_and_unknown_parent_are_rejected(self):
        errors = []
        dated_titles({"c_one": "1901.1.1 = { holder = 1 liege = d_missing }"}, errors)
        self.assertTrue(any("needs both starts" in e for e in errors))
        self.assertTrue(any("unknown liege" in e for e in errors))

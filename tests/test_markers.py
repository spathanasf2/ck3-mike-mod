import unittest
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory

from tools.markers import generate


def opacity(dds: bytes, x: int, y: int) -> int:
    """Decode one DXT5 alpha sample independently of the marker encoder."""
    offset = 128 + (y // 4 * 480 + x // 4) * 16
    a, b, indices = unpack_from("<BB6s", dds, offset)
    shift = 3 * (4 * (y % 4) + x % 4)
    index = (int.from_bytes(indices, "little") >> shift) & 7
    if index < 2:
        return (a, b)[index]
    if a > b:
        return ((8 - index) * a + (index - 1) * b) // 7
    if index < 6:
        return ((6 - index) * a + (index - 1) * b) // 5
    return (0, 255)[index - 6]


class MarkerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.mod = Path(directory.name)
        self.page = self.mod / "common/bookmarks/bookmarks/test.txt"
        self.page.parent.mkdir(parents=True)

    def write(self, body):
        self.page.write_text("bm_test = {\n" + body + "\n}", encoding="utf-8-sig")

    def test_dds_format_and_off_grid_placement(self):
        self.write('character = { name = "leader" position = { 451 381 } }')
        (path, data), = generate(self.mod)
        self.assertEqual(path, "gfx/interface/bookmarks/bm_test_leader.dds")
        self.assertEqual(len(data), 128 + 1920 * 1080)
        self.assertEqual(unpack_from("<4sI", data), (b"DDS ", 124))
        self.assertEqual(unpack_from("<3I", data, 12), (1080, 1920, 1920 * 1080))
        self.assertEqual(unpack_from("<II4s", data, 76), (32, 4, b"DXT5"))
        self.assertEqual(unpack_from("<I", data, 108), (0x1000,))
        for x, y in [(451, 381), (0, 0), (1919, 1079), (381, 451)]:
            self.assertEqual(opacity(data, x, y), 0)
        for x, y in [(391, 381), (510, 381), (451, 321), (451, 440)]:
            self.assertGreater(opacity(data, x, y), 200)
        self.assertTrue(0 < opacity(data, 501, 381) < 60)
        self.assertEqual(next(generate(self.mod)), (path, data))
        self.assertFalse((self.mod / path).exists())

    def test_edges_clip_without_wrapping(self):
        self.write("""
            character = { name = west position = { 0 0 } }
            character = { name = east position = { 1919 1079 } }
        """)
        (_, west), (_, east) = generate(self.mod)
        self.assertEqual(len(west), len(east))
        self.assertGreater(opacity(west, 60, 0), 200)
        self.assertGreater(opacity(east, 1859, 1079), 200)
        self.assertEqual(opacity(west, 1860, 0), 0)
        self.assertEqual(opacity(east, 59, 1079), 0)

    def test_existing_art_and_hidden_cards_are_skipped(self):
        self.write("""
            character = { name = custom position = { 120 220 } }
            character = { name = hidden display = no }
        """)
        custom = self.mod / "gfx/interface/bookmarks/bm_test_custom.dds"
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b"authored")
        self.assertEqual(list(generate(self.mod)), [])
        self.assertEqual(custom.read_bytes(), b"authored")

    def test_bad_input_is_identified(self):
        for position in ("", "42", "20 30 40", "-1 0", "0 1080"):
            self.write("character = { name = leader position = { " + position + " } }")
            with self.assertRaisesRegex(ValueError, "leader.*position"):
                next(generate(self.mod))
        self.write("character = { name = leader position = { 20 40 } }\n" * 2)
        with self.assertRaisesRegex(ValueError, "duplicate bookmark marker"):
            list(generate(self.mod))

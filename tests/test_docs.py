from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.build import documentation
from tools.validate import HUMAN


class ReviewDocsTests(unittest.TestCase):
    def test_source_docs_have_release_paths(self):
        entries = list(documentation())
        self.assertEqual(len(dict(entries)), len(entries))
        for key in ("README.txt", "Documentation/Parliament.txt", "Documentation/WarMaster.txt",
                    "Documentation/RoyalStanding.txt", "Documentation/RealmSeats.csv"):
            self.assertIn(key, dict(entries))
        self.assertNotIn("Documentation/PlayerGuide.txt", dict(entries))
        self.assertNotIn("Documentation/README.md", dict(entries))

    def test_review_notes_stay_local_and_text_edits_ship(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for path in HUMAN.iterdir():
                if path.is_file() and path.suffix in {".txt", ".csv"}:
                    (folder / path.name).touch()
            review = folder / "Parliament.txt"
            original = ">> note\r\nBill £25\r\n  >> another note\n".encode("utf-8-sig")
            review.write_bytes(original)
            (folder / "private.txt").write_text("personal notes", encoding="utf-8")
            release = dict(documentation(folder))
            self.assertEqual(release["Documentation/Parliament.txt"], "Bill £25\r\n".encode("utf-8-sig"))
            self.assertNotIn("Documentation/private.txt", release)
            self.assertEqual(review.read_bytes(), original)

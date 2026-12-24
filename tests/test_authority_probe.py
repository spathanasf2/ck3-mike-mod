"""The authority comparison must remain isolated from the release."""
import tempfile
import unittest
from pathlib import Path

from tools import authority_probe as trial
from tools.build import MOD
from tools.script import blocks, read
from tools.validate import ROOT


class AuthorityProbeTests(unittest.TestCase):
    def test_reject_unrelated_directory(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            with self.assertRaises(ValueError):
                trial.variant(Path(folder), "remove")

    def test_only_the_cabinet_treatment_changes_the_law(self):
        workspace = ROOT/"build"
        workspace.mkdir(exist_ok=True)
        for case in trial.CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory(dir=workspace) as tmp:
                folder = Path(tmp)
                for name in (trial.GOV, trial.LAWS):
                    target = folder/name
                    target.parent.mkdir(parents=True)
                    target.write_bytes((MOD/name).read_bytes())
                trial.variant(folder, case)
                government = read(folder/trial.GOV)
                laws = dict(blocks(read(folder/trial.LAWS)))
                baseline = dict(blocks(read(MOD/trial.LAWS)))
                self.assertEqual("government_uses_crown_authority" in government, case == "legacy")
                authority = laws.pop("w20c_cabinet_authority")
                original = baseline.pop("w20c_cabinet_authority")
                self.assertEqual(laws, baseline)
                if case in ("release", "cabinet", "basic"):
                    self.assertIn("flag = authority_level_0", authority)
                    for flag in ("can_have_tributaries", "can_change_partition_succession_laws"):
                        self.assertEqual(f"flag = {flag}" in authority, case == "cabinet")
                    self.assertNotIn("title_revocation_allowed", authority)
                    self.assertNotIn("vassal_retraction_allowed", authority)
                else:
                    self.assertEqual(authority, original.replace("\n    flag = authority_level_0", ""))

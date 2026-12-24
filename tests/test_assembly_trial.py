import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import assembly_trial
from tools.script import blocks, read


class AssemblyTrialTests(unittest.TestCase):
    def test_only_stages_in_a_disposable_profile(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            game = root / "game"
            definitions = game / "common/defines/00_defines.txt"
            definitions.parent.mkdir(parents=True)
            data = 'NGovernment = { GOVERNMENT_TYPES = { "feudal_government" "republic_government" } }'
            definitions.write_text(data, encoding="utf-8-sig")
            profile = root / "profile"
            with self.assertRaisesRegex(ValueError, "disposable"):
                assembly_trial.stage(profile, "0.1.19", game)
            mod = profile / "mod/20th_Century_Wars_0.1.19"
            for path in ("common", "events", "localization/english"):
                (mod / path).mkdir(parents=True)
            (profile / "dlc_load.json").touch()
            (mod / "descriptor.mod").touch()
            assembly_trial.stage(profile, "0.1.19", game)
            self.assertEqual(read(definitions), data)
            scripts = list(mod.rglob("*.txt"))
            self.assertEqual(len(scripts), 7)
            for script in scripts:
                self.assertTrue(list(blocks(read(script))), script)
            trial = read(mod / "common/defines/zz_w20c_assembly_trial.txt")
            for key in ("feudal_government", "republic_government", "w20c_trial_government"):
                self.assertEqual(trial.count(key), 1)
            with self.assertRaises(FileExistsError):
                assembly_trial.stage(profile, "0.1.19", game)

    def test_character_flags_do_not_establish_native_membership(self):
        items = ["BEGIN", "lobby", "test_republic", "day 3 January, 1929", "control_seated"]
        items += ["marked_mp"] * 33 + ["marked_peer"] * 7
        items += [key + " yes" for key in assembly_trial._CHECKS]
        items += ["support yes", "oppose yes"]

        def check(lines):
            debug = "\n".join(f"[D]: W20C_ASSEMBLY {line}" for line in lines + ["END"])
            return assembly_trial.check(debug)

        self.assertIn("Expected 40 seated, observed 0", check(items))
        items += ["major"] * 33 + ["minor"] * 7 + ["seated"] * 40
        self.assertEqual(check(items), [])
        self.assertTrue(check(items + ["seated"]))
        self.assertTrue(check(items + ["king no"]))
        self.assertTrue(check([item for item in items if item != "control_seated"]))

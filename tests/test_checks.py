"""The runner takes its list from the README. Each entry must name a real tool."""
import unittest

from tools.checks import SKIP, commands
from tools.validate import ROOT


class CheckListTests(unittest.TestCase):
    def test_readme_lists_real_checks_once(self):
        found = commands((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertGreater(len(found), 40)
        # The runner must never start itself.
        self.assertNotIn("checks", {module for module, _ in found})
        self.assertEqual(len(found), len({(module, *options) for module, options in found}))
        for module, options in found:
            self.assertNotIn(module, SKIP)
            text = (ROOT / f"tools/{module}.py").read_text(encoding="utf-8")
            for option in options:
                if option.startswith("--"):
                    self.assertIn(f'"{option}"', text, module)

    def test_every_business_case_is_listed(self):
        from tools.business_probe import CASES
        found = commands((ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(set(CASES), {options[1] for module, options in found if module == "business_probe"})


if __name__ == "__main__":
    unittest.main()

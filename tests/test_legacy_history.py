"""Bound the legacy history filter to the exact two-start audit."""
import hashlib
import unittest

from tools import legacy
from tools.build import MOD


class LegacyHistoryTests(unittest.TestCase):
    def test_scope_effects_and_commented_lines_stay_untouched(self):
        fixture = b"""# employer = 9
    employer = { imprison = root }
    set_employer = character:5
    1788.4.1 = { employer = norwegian.1002 } # keep
    employer=ABC
    # employer = 10
"""
        self.assertEqual([m["command"] for m in legacy.APPOINTMENT.finditer(fixture)],
                         [b"employer = norwegian.1002", b"employer=ABC"])
        with self.assertWarns(UserWarning):
            self.assertEqual(legacy.render(fixture), fixture)

    def test_remove_only_the_836_rejected_scalar_assignments(self):
        original = (MOD/legacy.HISTORY).read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(), legacy.AUDITED)
        compiled = legacy.render(original)
        self.assertEqual(len(compiled),len(original))
        self.assertEqual(compiled.count(b"\n"),original.count(b"\n"))
        self.assertEqual(compiled.count(b"set_employer"),original.count(b"set_employer"))
        self.assertEqual(compiled.count(b"employer"),original.count(b"employer")-836)
        self.assertNotRegex(compiled,legacy.APPOINTMENT)
        # Restore the exact token spans. Any other change must fail.
        restored = bytearray(compiled)
        for m in legacy.APPOINTMENT.finditer(original):
            a,b = m.span("command")
            self.assertEqual(compiled[a:b],b" "*(b-a))
            restored[a:b] = original[a:b]
        self.assertTrue(restored == original)

import unittest

from tools import bill_probe
from tools.script import blocks


def trace():
    log = ["silk on", "gates", "blocked", "hook available", "hook spent", "paid once", "cap"]

    def roll(label, votes, totals, act):
        log.extend(f"{label} {n:02} {code}" for n, code in enumerate(votes, 1))
        log.extend([f"{label} totals {totals}", f"{label} act {act}"])

    for label in ("live", "repeat"):
        roll(label, "1"*23 + "2"*6 + "1220" + "1111122", "24 8 5 2 1 0", 1)
    log.append("cooldown")
    roll("tie", "1"*16 + "2"*17 + "0"*7, "16 17 0 0 0 0", 0)
    commons = "1"*17 + "2"*15 + "0"
    roll("veto", commons + "1112222", "17 15 3 4 0 0", 0)
    roll("enact", commons + "1111222", "17 15 4 3 1 0", 1)
    log.extend(["order open", "order paid once"])
    roll("retain", commons + "1112222", "17 15 3 4 0 1", 1)
    roll("repeal", commons + "1111222", "17 15 4 3 1 1", 0)
    log.extend(["new pledge", "handover", "END"])
    return log


class BillProbeTests(unittest.TestCase):
    def test_probe_generates_complete_events(self):
        event = bill_probe.probe()
        self.assertEqual(list(dict(blocks(event))), ["w20cbillprobe.1"])
        self.assertIn("id = w20cbillprobe.1 days = 1", bill_probe.ACTION)
        self.assertNotIn("$", event)
        self.assertIn("add_hook = { type = favor_hook target = character:1300000394 }", event)
        self.assertNotIn("use_hook =", event)
        self.assertNotIn("set_player_character", event)
        for label in ("live", "repeat", "tie", "veto", "enact", "retain", "repeal"):
            for seat in range(1, 41):
                self.assertEqual(event.count(f"W20C_BILL {label} {seat:02} "), 1)

    def test_all_observations_and_correct_dlc_are_required(self):
        log = trace()
        self.assertEqual(bill_probe.check(log), [])
        self.assertTrue(bill_probe.check(log, without_silk=True))
        self.assertEqual(bill_probe.check(["silk off", *log[1:]], without_silk=True), [])
        for i, line in enumerate(log):
            self.assertTrue(bill_probe.check(log[:i] + log[i+1:]), line)
        for file in ("w20c_statute", "w20c_whips", "w20c_bill_probe"):
            self.assertTrue(bill_probe.check(log, f"Error in {file}.txt"))

    def test_tallies_repeal_speaker_and_peer_calls(self):
        for before, after in [
            ("live totals 24 8 5 2 1 0", "live totals 24 8 6 1 1 0"),
            ("veto totals 17 15 3 4 0 0", "veto totals 17 15 3 4 1 0"),
            ("retain act 1", "retain act 0"), ("repeal act 0", "repeal act 1"),
            ("tie 33 2", "tie 33 0"), ("tie 34 0", "tie 34 2"),
            ("enact 33 0", "enact 33 2"), ("live 06 1", "live 05 1"),
        ]:
            log = trace()
            log[log.index(before)] = after
            self.assertTrue(bill_probe.check(log), before)

    def test_matching_totals_cannot_hide_defections_or_rerolls(self):
        for seat in (1, 3, 22, 23, 30, 5):
            log = trace()
            for label in (("live", "repeat") if seat != 5 else ("repeat",)):
                log[log.index(f"{label} {seat:02} 1")] = f"{label} {seat:02} 2"
                log[log.index(f"{label} 24 2")] = f"{label} 24 1"
            self.assertTrue(bill_probe.check(log), seat)

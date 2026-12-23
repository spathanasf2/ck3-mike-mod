import codecs
import re
import unittest

from tools.royal_tour_probe import check
from tools.script import blocks, read, scalar
from tools.validate import ROOT, SOURCE


MOD = SOURCE / "mod"
FILES = sorted(MOD.rglob("*royal_tour*.*"))
DECISION = MOD / "common/decisions/w20c_royal_tour_decisions.txt"
TRIGGERS = MOD / "common/scripted_triggers/w20c_royal_tour_triggers.txt"
EFFECTS = MOD / "common/scripted_effects/w20c_royal_tour_effects.txt"
MODIFIERS = MOD / "common/modifiers/w20c_royal_tour_modifiers.txt"
EVENTS = MOD / "events/w20c_royal_tour_events.txt"
ENGLISH = MOD / "localization/english/w20c_royal_tour_l_english.yml"
PROBE = ROOT / "tools/probe/zz_w20c_royal_tour_probe.txt"
ROUTES = {
    "north": ["c_north_riding", "c_durham", "c_lothian"],
    "west": ["c_gloucestershire", "c_monmouthshire", "c_glamorgan"],
}


class RoyalTourTests(unittest.TestCase):
    def setUp(self):
        self.decision = dict(blocks(read(DECISION)))["w20c_royal_tour_decision"]
        self.events = dict(blocks(read(EVENTS)))
        self.effects = dict(blocks(read(EFFECTS)))
        self.triggers = dict(blocks(read(TRIGGERS)))

    def test_free_review_and_human_only(self):
        self.assertEqual("0", scalar(self.decision, "ai_check_interval"))
        decision = dict(blocks(self.decision))
        self.assertIn("is_ai = no", decision["is_shown"])
        self.assertIn("w20c_parliament_crown_trigger = yes", decision["is_shown"])
        ready = self.triggers["w20c_royal_tour_ready_trigger"]
        for gate in ("w20c_parliament_crown_trigger = yes", "is_at_war = no",
                     "is_available_adult = yes", "gold >= 35", "has_variable = w20c_royal_tour_closed"):
            self.assertIn(gate, ready)
        self.assertIn("w20c_royal_tour_ready_trigger = yes", decision["is_valid"])
        self.assertIn("trigger_event = w20c_royal_tour.0001", decision["effect"])
        for event in self.events.values():
            self.assertIn("is_ai = no", dict(blocks(event))["trigger"])
        options = [opt for k, opt in blocks(self.events["w20c_royal_tour.0001"]) if k == "option"]
        self.assertEqual(len(options), 3)
        self.assertEqual(options[-1].strip(), "name = w20c_royal_tour.0001.decline")
        self.assertNotRegex(self.decision + read(EVENTS), r"remove_short_term_gold|add_county_modifier|set_variable")
        self.assertNotIn("_effect", self.events["w20c_royal_tour.0002"])

    def test_three_stops_in_realm_or_no_payment(self):
        stop = self.triggers["w20c_royal_tour_stop_trigger"]
        self.assertIn("exists = holder", stop)
        self.assertIn("holder.top_liege = title:e_britannia.holder", stop)
        self.assertIn("NOT = { has_county_modifier = w20c_royal_tour_modifier }", stop)
        for number, (route, counties) in enumerate(ROUTES.items(), start=1):
            prefix = f"w20c_royal_tour_{route}"
            option = next(opt for k, opt in blocks(self.events["w20c_royal_tour.0001"])
                          if k == "option" and scalar(opt, "name").endswith("." + route))
            action = dict(blocks(self.effects[prefix + "_effect"]))["if"]
            self.assertIn(prefix + "_effect = yes", option)
            for guard in (dict(blocks(action))["limit"], dict(blocks(option))["trigger"]):
                self.assertIn("w20c_royal_tour_ready_trigger = yes", guard)
                self.assertIn(prefix + "_trigger = yes", guard)
            self.assertIn(f"ROUTE = {number}", action)
            self.assertEqual(action.count("w20c_royal_tour_book_effect"), 1)
            for body, verb in ((self.triggers[prefix + "_trigger"], "stop_trigger"),
                               (action, "visit_effect")):
                targets = [key.removeprefix("title:") for key, content in blocks(body)
                           if f"w20c_royal_tour_{verb} = yes" in content]
                self.assertEqual(targets, counties)

    def test_shared_timer_and_local_modifier(self):
        booking = self.effects["w20c_royal_tour_book_effect"]
        self.assertEqual(scalar(booking, "remove_short_term_gold"), "35")
        title = dict(blocks(booking))["title:e_britannia"]
        self.assertIn("name = w20c_royal_tour_closed value = $ROUTE$ years = 3", title)
        visit = self.effects["w20c_royal_tour_visit_effect"]
        self.assertIn("modifier = w20c_royal_tour_modifier years = 2", visit)
        modifier = dict(blocks(read(MODIFIERS)))["w20c_royal_tour_modifier"]
        self.assertEqual("10", scalar(modifier, "popular_opinion_add"))
        self.assertIn("remove_variable = w20c_royal_tour_closed", read(PROBE))
        self.assertEqual(set(FILES), {DECISION, TRIGGERS, EFFECTS, MODIFIERS, EVENTS, ENGLISH})
        for path in FILES:
            self.assertTrue(path.read_bytes().startswith(codecs.BOM_UTF8), path)
            self.assertNotRegex(read(path), r"on_game_start|debug_log|remove_variable|add_gold|add_prestige")

    def test_localization_and_test_only_diagnostics(self):
        labels = re.findall(r'^ (\S+):0 "[^"\n]+"$', read(ENGLISH), re.M)
        self.assertEqual(len(labels), len(set(labels)))
        refs = set(re.findall(r"(?:desc|title|name|custom_tooltip|text) = (w20c_royal_tour[\w.]+)",
                              read(EVENTS) + read(DECISION) + read(TRIGGERS)))
        refs.update("w20c_royal_tour_decision" + suffix for suffix in ("", "_desc", "_confirm", "_tooltip"))
        refs.update(("w20c_royal_tour_modifier", "w20c_royal_tour_modifier_desc"))
        self.assertEqual(set(labels), refs)
        self.assertIn("w20c_royal_tour_probe", dict(blocks(read(PROBE))))
        sample = "\n".join("W20C_TOUR " + s for s in (
            "BEGIN", "insufficient funds blocked", "north paid three", "repeat blocked",
            "west paid three", "eligible 1 January, 1904", "balance restored", "END"))
        self.assertEqual(check(1901, sample), [])
        self.assertEqual(check(1929, sample.replace("1904", "1932")), [])
        for broken in ("", sample + "\n" + sample, sample.replace("repeat blocked", ""),
                       sample.replace("1904", "1903"), sample.replace("north paid three", "")):
            self.assertTrue(check(1901, broken))


if __name__ == "__main__":
    unittest.main()

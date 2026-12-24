"""Sign, keep and break the Liberal understanding in the House elected in May 1929."""
from pathlib import Path
import argparse

from .campaign_probe import Scenario

STATE = "title:e_britannia"
CROWN = "title:e_britannia.holder"
MACDONALD, LLOYD_GEORGE, CHURCHILL = "1300000358", "1300000240", "1300000394"
RETURN = f"{STATE} = {{ w20c_return_members_effect = yes w20c_first_labour_ministry_effect = yes }}"
FAMILIES = {"30": "c_nf_w20c_1929_040", "32": "c_nf_w20c_westminster_32", "31": "c_nf_w20c_westminster_31"}


def has(text):
    return f"{STATE} = {{ {text} }}"


def listed(name, seat, there=True):
    test = f"is_target_in_variable_list = {{ name = {name} target = title:{FAMILIES[seat]} }}"
    return has(test if there else f"NOT = {{ {test} }}")


def terms():
    """Only a new House can bargain. Both sides keep an earlier commitment."""
    test = Scenario("Liberal terms", player="c_nf_w20c_1929_158", root=MACDONALD)
    c = test.expect
    test.step(f"""
        w20c_liberal_works_effect = yes
        {c("no bargain in the old House", has("NOT = { has_variable = w20c_liberal_pact }"))}
        {RETURN}
        {c("MacDonald governs", "is_ai = no w20c_parliament_premier_trigger = yes w20c_liberal_open_trigger = yes")}
        add_prestige = 500
        w20c_liberal_works_effect = yes
        {c("signed", has("var:w20c_liberal_pact = 1 has_variable = w20c_liberal_term"))}
        w20c_liberal_reform_effect = yes
        {c("one bargain at a time", has("var:w20c_liberal_pact = 1"))}
        {STATE} = {{
            add_to_variable_list = {{ name = w20c_supply_voice_noes target = title:{FAMILIES["32"]} }}
            w20c_liberal_bind_effect = {{ AYES = w20c_supply_voice_ayes NOES = w20c_supply_voice_noes LIST = w20c_supply_voice_ayes }}
            w20c_liberal_bind_effect = {{ AYES = w20c_supply_voice_ayes NOES = w20c_supply_voice_noes LIST = w20c_supply_voice_ayes }}
            w20c_liberal_base_effect = {{ FREE = 56 PACT = 40 }}
        }}
        {c("Lloyd George bound", listed("w20c_supply_voice_ayes", "30"))}
        {c("earlier No stands", listed("w20c_supply_voice_ayes", "32", False) + " " + listed("w20c_supply_voice_noes", "32"))}
        {c("Simon free and harder", listed("w20c_supply_voice_ayes", "31", False) + " scope:w20c_liberal_base = 40")}
        {CROWN} = {{ w20c_parliament_vote_effect = {{ GRANT = 25 RESISTANCE = 0 }} }}
        {c("recorded", has("var:w20c_vote_30 = 1 var:w20c_vote_32 = 2 has_variable = w20c_supply_closed"))}
        {STATE} = {{ w20c_liberal_works_ordered_effect = yes }}
        {c("works count", has("has_variable = w20c_liberal_paid"))}
        {STATE} = {{ w20c_end_liberal_pact_effect = yes }}
        {c("clean end", has("NOR = { has_variable = w20c_liberal_pact has_variable = w20c_liberal_term has_variable = w20c_liberal_paid }"))}
        w20c_liberal_reform_effect = yes
        {c("reform", has("var:w20c_liberal_pact = 2"))}
    """)
    return test


def broken():
    """A year without works ends in a motion, and the House settles it."""
    test = Scenario("A broken promise", player=None, root=CHURCHILL)
    c = test.expect
    test.step(f"""
        {RETURN}
        character:{MACDONALD} = {{ w20c_liberal_works_effect = yes }}
        {STATE} = {{ remove_variable = w20c_liberal_term }}
        {CROWN} = {{ w20c_liberal_review_effect = yes }}
        {c("motion", has("has_variable = w20c_confidence_pending has_variable = w20c_liberal_closed NOT = { has_variable = w20c_liberal_pact }"))}
        character:{MACDONALD} = {{ w20c_liberal_works_effect = yes }}
        {c("no new terms", has("NOT = { has_variable = w20c_liberal_pact }"))}
    """)
    test.step(c("House decides", has("NOT = { has_variable = w20c_confidence_pending } has_variable = w20c_confidence_result")), days=30)
    return test


def kept():
    """Works ordered in time end the understanding quietly. A fallen ministry takes it along."""
    test = Scenario("A kept promise", player=None, root=CHURCHILL)
    c = test.expect
    test.step(f"""
        {RETURN}
        character:{MACDONALD} = {{ w20c_liberal_works_effect = yes }}
        {STATE} = {{ w20c_liberal_works_ordered_effect = yes remove_variable = w20c_liberal_term }}
        {CROWN} = {{ w20c_liberal_review_effect = yes }}
        {c("quiet end", has("NOR = { has_variable = w20c_confidence_pending has_variable = w20c_liberal_closed has_variable = w20c_liberal_pact }"))}
        character:{MACDONALD} = {{ w20c_liberal_works_effect = yes }}
        {c("signed again", has("has_variable = w20c_liberal_pact"))}
        character:{MACDONALD} = {{ w20c_parliament_step_down_effect = yes }}
        {c("ends with the ministry", has("NOR = { has_variable = w20c_liberal_pact has_variable = w20c_liberal_closed has_variable = w20c_labour_ministry }"))}
    """)
    return test


CASES = {"terms": terms, "broken": broken, "kept": kept}
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(CASES[args.case]().run(args.game, args.without_silk)))

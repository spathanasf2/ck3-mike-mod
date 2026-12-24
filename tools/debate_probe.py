"""Run timed Roads divisions as a member or in a CK3 calendar across a reload."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .government import titles
from .hiring_probe import division


OPEN = """w20c_debate_active_trigger = yes w20c_debate_first_week_trigger = yes
    title:e_britannia = { has_variable = w20c_debate_vote_day
        var:w20c_debate_id = 1 var:w20c_hiring_offer = 1 NOT = { has_variable = w20c_bill_closed } }
    character:1300000373 = { w20c_bill_open_trigger = yes w20c_can_call_bill_trigger = no }"""
ANSWERED = """w20c_debate_active_trigger = yes w20c_debate_first_week_trigger = no
    title:e_britannia = { var:w20c_hiring_offer = 2 NOT = { has_variable = w20c_bill_closed } }"""
CLOSED = """w20c_debate_active_trigger = no w20c_can_start_debate_trigger = no
    title:e_britannia = { has_variable = w20c_bill_closed
        NOR = { has_variable = w20c_debate_id has_variable = w20c_hiring_offer
                has_variable = w20c_order_closed has_variable = w20c_debate_vote_day } }"""


def opposition():
    test = Scenario("MacDonald schedules", player=titles()[21], root="1300000358")
    check = test.expect
    test.step(f"""
        {check("MacDonald", "is_ai = no w20c_can_start_debate_trigger = yes w20c_can_call_bill_trigger = no")}
        title:e_britannia.holder = {{ add_gold = 100 }}
        w20c_start_debate_effect = yes
        w20c_hiring_offer_effect = yes
        w20c_member_declare_effect = {{ LIST = w20c_declared_noes }}
        w20c_start_debate_effect = yes
        character:1300000373 = {{ w20c_bill_vote_effect = yes }}
        {check("scheduled once", OPEN+" w20c_can_start_debate_trigger = no")}
        {check("declared", "w20c_member_vote_trigger = { LIST = w20c_declared_noes }")}
    """)
    test.step(check("awaiting answer", OPEN), days=6)
    test.step(check("AI accepted", ANSWERED), days=2)
    test.step(check("no early division", ANSWERED), days=5)
    test.step(check("MacDonald stayed", CLOSED+""" is_ai = no title:e_britannia = {
        has_variable = w20c_hiring_last var:w20c_bill_22 = 2 }"""), days=2)
    return test


def reload_debate():
    test = Scenario("Debate reload", player=None)
    check = test.expect
    fixed = division(4).removesuffix(" w20c_bill_vote_effect = yes")
    # At startup no one is player-controlled yet. Stage the offer before
    # CK3 saves and reloads. Let its two production events run naturally.
    test.setup = f"""character:1300000373 = {{
        title:e_britannia = {{ holder = {{ add_gold = 100 }}
            set_variable = {{ name = w20c_hiring_offer value = 1 }} }}
        {fixed}
        w20c_schedule_division_effect = yes
        {check("before debate", OPEN)}
    }}"""
    test.step(check("after debate", OPEN))
    test.step(check("day six", OPEN), days=5)
    test.step(check("day eight", ANSWERED), days=2)
    test.step(check("day thirteen", ANSWERED), days=5)
    test.step(check("timed passage", CLOSED+""" title:e_britannia = {
        var:w20c_bill_ayes = 17 var:w20c_bill_contents = 4 has_variable = w20c_roads_act
        has_variable = w20c_hiring_last has_variable = w20c_hiring_due }"""), days=2)
    return test


def confidence():
    test = Scenario("Baldwin survives confidence")
    check = test.expect
    # Keep the same premier across the two sessions. Only their sequence
    # numbers can distinguish the stale callbacks from the live ones.
    test.step(f"""
        w20c_start_debate_effect = yes
        w20c_hiring_offer_effect = yes
        {check("opening", OPEN)}
        title:e_britannia = {{
            set_variable = {{ name = w20c_supply_passed value = 0 }}
            set_variable = {{ name = w20c_ayes value = 16 }}
            w20c_parliament_check_defeat_effect = yes
        }}
        {check("suspended", "w20c_parliament_challenge_trigger = yes w20c_can_start_debate_trigger = no title:e_britannia = { NOT = { has_variable = w20c_debate_id } }")}
        title:e_britannia = {{
            set_variable = {{ name = w20c_confidence_noes value = 16 }}
            w20c_parliament_confidence_return_effect = yes
        }}
        {check("survived", "w20c_can_start_debate_trigger = yes title:e_britannia = { var:w20c_confidence_result = 1 var:w20c_confidence_noes = 17 }")}
    """)
    test.step("w20c_start_debate_effect = yes\n" + check("fresh motion",
              OPEN.replace("w20c_debate_id = 1", "w20c_debate_id = 2")), days=3)
    test.step(check("old reply ignored", "w20c_debate_first_week_trigger = yes"), days=5)
    test.step(f"""
        {check("human controls reply", "w20c_debate_first_week_trigger = no w20c_can_accept_hiring_trigger = yes")}
        w20c_hiring_accept_effect = yes
        {check("accepted late", ANSWERED)}
    """, days=3)
    test.step(check("old vote ignored", ANSWERED), days=4)
    test.step(check("fresh vote counted", CLOSED+" title:e_britannia = { has_variable = w20c_hiring_last }"), days=3)
    return test


def handover():
    test = Scenario("Change premier", player=titles()[21], root="1300000358")
    check = test.expect
    test.step(f"""
        title:e_britannia.holder = {{ add_gold = 100 }}
        w20c_start_debate_effect = yes
        w20c_hiring_offer_effect = yes
        {check("Baldwin", OPEN)}
        character:1300000373 = {{ w20c_parliament_step_down_effect = yes }}
        {check("cancelled", "w20c_debate_active_trigger = no w20c_can_start_debate_trigger = yes w20c_can_offer_hiring_trigger = yes title:e_britannia = { NOR = { has_variable = w20c_debate_id has_variable = w20c_hiring_offer } }")}
    """)
    test.step(f"""
        w20c_hiring_offer_effect = yes
        w20c_start_debate_effect = yes
        {check("Chamberlain", "w20c_debate_first_week_trigger = yes title:e_britannia = { var:w20c_debate_id = 2 var:w20c_debate_premier = character:1300000339 }")}
    """, days=3)
    test.step(check("declined", """w20c_debate_active_trigger = yes
        title:e_britannia = { var:w20c_hiring_offer = 3 }"""), days=8)
    test.step(check("no old vote", "w20c_debate_active_trigger = yes"), days=4)
    test.step(check("plain vote", CLOSED+""" is_ai = no title:e_britannia = {
        has_variable = w20c_alternate_ministry NOT = { has_variable = w20c_hiring_last } }"""), days=3)
    return test


CASES = {"member": opposition, "reload": reload_debate, "confidence": confidence,
         "handover": handover}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(CASES[args.case]().run(args.game, args.without_silk))))

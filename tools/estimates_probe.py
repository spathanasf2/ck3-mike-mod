"""Run the seven-day Supply and Confidence requests on a live CK3 calendar."""
from pathlib import Path
import argparse

from .campaign_probe import Scenario
from .government import titles
from .labour_cabinet_probe import MACDONALD

PLAYER = "c_nf_w20c_1929_158"
SITTING = """w20c_estimates_active_trigger = yes w20c_can_start_debate_trigger = no
    w20c_can_schedule_election_trigger = no w20c_can_request_supply_trigger = no
    title:e_britannia = { var:w20c_estimates_id = 1 var:w20c_estimates_kind = 1
        NOT = { has_variable = w20c_supply_closed } }"""


def force_tie():
    # MacDonald declares in person. Fix 15 other Ayes + the Prime Minister.
    lines = []
    for n,title in enumerate(titles(),1):
        if n in (1,22) or n > 32:
            continue
        vote = "ayes" if n <= 16 else "noes"
        lines.append(f"add_to_variable_list = {{ name = w20c_supply_voice_{vote} target = title:{title} }}")
    return "\n".join(lines)


def sitting():
    test = Scenario("Supply to confidence", player=PLAYER, root=MACDONALD)
    check = test.expect
    test.step(f"""
        {check("able", "is_ai = no w20c_can_request_supply_trigger = yes w20c_can_request_confidence_trigger = no")}
        w20c_request_supply_effect = yes
        w20c_request_supply_effect = yes
        w20c_declare_supply_effect = {{ LIST = w20c_supply_voice_noes }}
        title:e_britannia = {{ {force_tie()} }}
        {check("booked once", SITTING)}
    """)
    test.step(check("day six", SITTING), days=6)
    test.step(f"""
        {check("supply lost", "w20c_can_request_confidence_trigger = yes w20c_estimates_active_trigger = no title:e_britannia = { var:w20c_supply_grant = 25 var:w20c_ayes = 16 var:w20c_noes = 17 var:w20c_vote_33 = 2 var:w20c_vote_22 = 2 has_variable = w20c_confidence_pending }")}
        w20c_declare_confidence_effect = {{ LIST = w20c_confidence_voice_ayes }}
        w20c_request_confidence_effect = yes
        {check("motion scheduled", "w20c_estimates_active_trigger = yes title:e_britannia = { var:w20c_estimates_id = 2 var:w20c_estimates_kind = 2 }")}
    """,days=2)
    test.step(check("motion resolved", """is_ai = no w20c_estimates_active_trigger = no
        title:e_britannia = { var:w20c_motion_22 = 1 var:w20c_vote_22 = 2
            has_variable = w20c_supply_closed NOR = { has_variable = w20c_confidence_pending
            has_variable = w20c_estimates_id has_variable_list = w20c_confidence_voice_ayes } }"""),days=8)
    return test


def reload_vote():
    test = Scenario("Supply startup reload",player=None,root=MACDONALD)
    check = test.expect
    test.setup = f"""character:{MACDONALD} = {{
        title:e_britannia = {{
            add_to_variable_list = {{ name = w20c_supply_voice_noes target = title:{PLAYER} }}
        }}
        w20c_schedule_estimates_effect = {{ KIND = 1 }}
        {check("before estimates", SITTING)}
    }}"""
    test.step(check("after estimates", SITTING))
    test.step(check("day six", SITTING),days=5)
    test.step(check("recorded", """w20c_estimates_active_trigger = no title:e_britannia = {
        var:w20c_vote_22 = 2 var:w20c_supply_grant = 25 has_variable = w20c_supply_closed
        NOR = { has_variable = w20c_estimates_id has_variable_list = w20c_supply_voice_noes } }"""),days=2)
    return test


def change_player():
    test = Scenario("Executive takes over",player=PLAYER,root=MACDONALD)
    check = test.expect
    test.step(f"""
        w20c_request_supply_effect = yes
        {check("booked", SITTING)}
        set_player_character = character:1300000373
        character:1300000373 = {{
            {check("manual", "is_ai = no w20c_estimates_active_trigger = no w20c_parliament_open_trigger = yes")}
        }}
    """)
    test.step(check("no auto vote", """title:e_britannia = {
        NOR = { has_variable = w20c_supply_closed has_variable = w20c_estimates_id } }"""),days=9)
    return test


CASES = {"sitting":sitting, "reload":reload_vote, "takeover":change_player}
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(CASES[args.case]().run(args.game, args.without_silk))))

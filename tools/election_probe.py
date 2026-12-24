"""Check the real June calendar, delayed handover and post-election divisions."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .government import titles
from .labour_cabinet_probe import JanuaryFormation, snapshot, GEORGE, MACDONALD
from .return_probe import CONTESTED


def calendar():
    test = Scenario("June calendar", player=None)
    check = test.expect
    # No human in this campaign. Seed only the request, then use the
    # unmodified calendar event and actual eligibility and transition code.
    test.step(f"""
        {check("January", "current_date = 1929.1.2 w20c_parliament_premier_trigger = yes")}
        title:e_britannia = {{
            set_variable = {{ name = w20c_election_requested value = 1 }}
            w20c_election_transfer_effect = yes
        }}
        {check("too early", "title:e_britannia = { NOT = { has_variable = w20c_new_house } }")}
    """)
    test.step(check("30 May", """current_date = 1929.5.30 w20c_parliament_premier_trigger = yes
        title:e_britannia = { has_variable = w20c_election_requested w20c_election_ready_trigger = no }"""), days=148)
    test.step(check("4 June", "current_date = 1929.6.4 w20c_parliament_premier_trigger = yes"), days=5)
    test.step(check("6 June", """current_date = 1929.6.6 w20c_parliament_premier_trigger = no
        title:e_britannia = { NOT = { has_variable = w20c_election_requested } var:w20c_ministry_term = 2 }""") +
              "\n" + snapshot(test, "June", GEORGE), days=2)
    test.step(snapshot(test, "July", GEORGE), days=30)
    return test


def votes():
    test = JanuaryFormation("New House divisions", player="c_nf_w20c_1929_158",
                            root=MACDONALD, cutoff="1929.1.2")
    check = test.expect
    # A named voter in every returned family. Seat 22 and the first
    # sixteen seats make 17. The members & party codes use different rolls.
    fixed = []
    for n, family in enumerate(titles(), 1):
        if n in (22, 33):
            continue
        if f"{n:02}" in CONTESTED:
            family = f"c_nf_w20c_return_{n:02}"
        side = "ayes" if n <= 16 or 34 <= n <= 37 else "noes"
        fixed.append(f"add_to_variable_list = {{ name = w20c_declared_{side} target = title:{family} }}")
    test.step(f"""
        {check("opposition", "is_ai = no w20c_can_form_trigger = yes w20c_parliament_premier_trigger = no")}
        w20c_hiring_offer_effect = yes
        w20c_member_declare_effect = {{ LIST = w20c_declared_noes }}
        title:e_britannia = {{ set_variable = w20c_confidence_pending }}
        w20c_form_government_effect = yes
        {check("blocked", "w20c_can_form_trigger = no title:e_britannia = { NOT = { has_variable = w20c_new_house } }")}
        title:e_britannia = {{ remove_variable = w20c_confidence_pending }}
        w20c_form_government_effect = yes
        w20c_form_government_effect = yes
        {check("first commission", "w20c_parliament_premier_trigger = yes is_ai = no w20c_member_free_trigger = no title:e_britannia = { var:w20c_ministry_term = 2 NOR = { has_variable_list = w20c_declared_noes has_variable = w20c_hiring_offer } }")}
        {check("cannot lobby self", "NOT = { w20c_pledge_available_trigger = { MEMBER = 1300000358 SEAT = 22 } }")}
        w20c_hiring_offer_effect = yes
        w20c_hiring_accept_effect = yes
        title:e_britannia = {{ {' '.join(fixed)} }}
        w20c_bill_vote_effect = yes
        {check("roads", "title:e_britannia = { has_variable = w20c_bill_new_house var:w20c_bill_ayes = 17 var:w20c_bill_contents = 4 var:w20c_bill_22 = 1 var:w20c_bill_16 = 1 var:w20c_bill_17 = 2 var:w20c_bill_20 = 2 has_variable = w20c_hiring_due }")}
        w20c_parliament_vote_effect = {{ GRANT = 25 RESISTANCE = 0 }}
        {check("supply", "title:e_britannia = { has_variable = w20c_vote_labour has_variable = w20c_vote_new_house var:w20c_vote_22 = 1 has_variable = w20c_vote_01 has_variable = w20c_vote_32 has_variable = w20c_vote_40 }")}
        title:e_britannia = {{ set_variable = w20c_confidence_pending }}
        w20c_parliament_challenge_effect = yes
        {check("confidence", "title:e_britannia = { has_variable = w20c_motion_new_house var:w20c_motion_22 = 2 has_variable = w20c_motion_01 has_variable = w20c_motion_32 has_variable = w20c_new_house has_variable = w20c_hiring_due has_variable = w20c_supply_closed has_variable = w20c_bill_closed }")}
    """)
    return test


def continuity():
    from .hiring_probe import division
    test = JanuaryFormation("Dated registers", cutoff="1929.1.3")
    check = test.expect
    test.step(f"""
        w20c_schedule_election_effect = yes
        {check("scheduled", "w20c_can_cancel_election_trigger = yes w20c_can_schedule_election_trigger = no")}
        w20c_cancel_election_effect = yes
        {check("cancelled", "w20c_can_schedule_election_trigger = yes")}
        title:e_britannia.holder = {{ add_gold = 100 }}
        {division(4)}
        w20c_roads_order_effect = yes
        w20c_parliament_vote_effect = {{ GRANT = 25 RESISTANCE = 0 }}
        title:e_britannia = {{
            save_scope_value_as = {{ name = w20c_previous_total value = var:w20c_ayes }}
            if = {{
                limit = {{ has_variable = w20c_confidence_pending }}
                set_variable = {{ name = w20c_confidence_noes value = 17 }}
                w20c_parliament_confidence_return_effect = yes
            }}
            holder = {{ save_scope_value_as = {{ name = w20c_cash value = gold }} }}
        }}
        {check("original", "title:e_britannia = { has_variable = w20c_supply_closed has_variable = w20c_order_closed var:w20c_bill_ayes = 17 }")}
    """)
    # Make both observations within one day after the transfer. Kingdom
    # income during a month tick is independent of parliamentary spending.
    test.step(f"""
        {check("eligible", "w20c_can_form_trigger = yes")}
        title:e_britannia.holder = {{ save_scope_value_as = {{ name = w20c_cash value = gold }} }}
        w20c_form_government_effect = yes
        {check("unchanged", "title:e_britannia = { has_variable = w20c_new_house var:w20c_ayes = scope:w20c_previous_total var:w20c_bill_10 = 1 var:w20c_bill_16 = 1 var:w20c_bill_ayes = 17 has_variable = w20c_supply_closed has_variable = w20c_order_closed has_variable = w20c_bill_closed has_variable = w20c_roads_act holder = { gold = scope:w20c_cash } NOR = { has_variable = w20c_vote_new_house has_variable = w20c_bill_new_house } } title:c_middlesex = { has_county_modifier = w20c_roads_modifier }")}
        set_player_character = character:1300019210
        character:1300019210 = {{
            {check("Bridgeman remains", "is_ai = no has_title = title:c_nf_w20c_westminster_10 w20c_parliament_reader_trigger = yes w20c_elector_trigger = no is_assembly_member = no w20c_member_free_trigger = no")}
        }}
    """)
    return test


CASES = {"calendar": calendar, "votes": votes, "continuity": continuity}
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(CASES[args.case]().run(args.game, args.without_silk))))

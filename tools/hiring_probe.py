"""Check the local hiring bargain, division record and first funded Middlesex order."""
from .campaign_probe import Scenario, arguments
from .government import titles


def division(contents, *, premier=1, commitments=False):
    """Seed only the remaining seats in the test copy, then use the real vote.

    With commitments, Churchill and Henderson pledged Aye and MacDonald
    declared No. Henderson supplies the seventeenth Aye in place of seat 17.
    """
    fixed = {premier, 33}
    if commitments:
        fixed.update((3, 22, 23))
    lines = ["title:e_britannia = {"]
    for n, family in enumerate(titles(), 1):
        if n in fixed:
            continue
        yes = n <= (16 if commitments else 17) or 34 <= n <= 33 + contents
        side = "ayes" if yes else "noes"
        lines.append(f"add_to_variable_list = {{ name = w20c_declared_{side} target = title:{family} }}")
    lines.append("} w20c_bill_vote_effect = yes")
    return "\n".join(lines)


def scenario():
    test = Scenario("Local hiring")
    check = test.expect
    # Only this disposable campaign shortens annual intervals. None of the
    # clause flags, vote totals, price checks or benefits are set by the probe.
    reopen = "title:e_britannia = { remove_variable = w20c_bill_closed }"
    amend = "w20c_hiring_offer_effect = yes w20c_hiring_accept_effect = yes"
    test.step(f"""
        {check("opening", "is_ai = no w20c_can_offer_hiring_trigger = yes w20c_can_accept_hiring_trigger = no")}
        w20c_hiring_offer_effect = yes
        {check("requested", "w20c_can_reject_hiring_trigger = yes title:e_britannia = { var:w20c_hiring_offer = 1 }")}
        w20c_hiring_reject_effect = yes
        w20c_hiring_accept_effect = yes
        w20c_hiring_offer_effect = yes
        {check("rejection final", "w20c_can_offer_hiring_trigger = no title:e_britannia = { var:w20c_hiring_offer = 3 }")}
        {division(3)}
        {check("ordinary defeat", "title:e_britannia = { var:w20c_bill_passed = 0 var:w20c_bill_contents = 3 NOR = { has_variable = w20c_hiring_last has_variable = w20c_hiring_offer } }")}
        {reopen}

        add_prestige = 100
        w20c_lobby_effect = {{ MEMBER = 1300000394 SEAT = 03 }}
        add_hook = {{ type = favor_hook target = character:1300000219 }}
        w20c_whip_effect = {{ MEMBER = 1300000219 SEAT = 23 }}
        save_scope_value_as = {{ name = after_pledges value = prestige }}
        set_player_character = character:1300000358
        character:1300000358 = {{
            {check("opposition", "is_ai = no w20c_can_offer_hiring_trigger = yes w20c_member_free_trigger = yes")}
            w20c_hiring_offer_effect = yes
            w20c_hiring_accept_effect = yes
            {check("offer unbound", "w20c_member_free_trigger = yes w20c_can_accept_hiring_trigger = no title:e_britannia = { var:w20c_hiring_offer = 1 }")}
            w20c_member_declare_effect = {{ LIST = w20c_declared_noes }}
            set_player_character = character:1300000373
        }}
        title:e_britannia = {{ set_variable = w20c_confidence_pending }}
        w20c_hiring_accept_effect = yes
        {check("challenge", "w20c_can_reject_hiring_trigger = no title:e_britannia = { var:w20c_hiring_offer = 1 }")}
        title:e_britannia = {{ remove_variable = w20c_confidence_pending }}
        w20c_hiring_accept_effect = yes
        w20c_hiring_reject_effect = yes
        w20c_lobby_effect = {{ MEMBER = 1300000358 SEAT = 22 }}
        {check("accepted", "is_ai = no prestige = scope:after_pledges character:1300000358 = { w20c_member_vote_trigger = { LIST = w20c_declared_noes } } title:e_britannia = { w20c_hiring_accepted_trigger = yes var:w20c_pledge_03 = 1 var:w20c_pledge_23 = 2 var:w20c_paid_count = 1 var:w20c_pledge_count = 2 }")}
        {division(3, commitments=True)}
        {check("protected votes", "title:e_britannia = { var:w20c_bill_03 = 1 var:w20c_bill_22 = 2 var:w20c_bill_23 = 1 var:w20c_bill_ayes = 17 var:w20c_bill_contents = 3 }")}
        {check("amended defeat", "title:e_britannia = { var:w20c_bill_passed = 0 has_variable = w20c_hiring_last NOR = { has_variable = w20c_roads_act has_variable = w20c_hiring_due has_variable = w20c_hiring_offer has_variable = w20c_pledge_count has_variable_list = w20c_declared_noes } }")}
        {reopen}

        w20c_hiring_offer_effect = yes
        w20c_parliament_step_down_effect = yes
        set_player_character = character:1300000339
        character:1300000339 = {{
            {check("offer expired", "is_ai = no w20c_can_offer_hiring_trigger = yes title:e_britannia = { has_variable = w20c_hiring_last NOT = { has_variable = w20c_hiring_offer } }")}
            {amend}
            {division(4, premier=2)}
            {check("amended passage", "title:e_britannia = { var:w20c_bill_passed = 1 var:w20c_bill_repeal = 0 var:w20c_bill_ayes = 17 var:w20c_bill_contents = 4 has_variable = w20c_hiring_last has_variable = w20c_hiring_due has_variable = w20c_roads_act }")}
            title:e_britannia = {{ set_variable = w20c_confidence_pending }}
            w20c_parliament_resignation_effect = yes
            set_player_character = character:1300000373
        }}
        {check("obligation survives", "is_ai = no w20c_parliament_premier_trigger = yes title:e_britannia = { has_variable = w20c_hiring_due has_variable = w20c_hiring_last }")}
        {reopen}
        {check("no repeal bargain", "w20c_bill_open_trigger = yes w20c_can_offer_hiring_trigger = no")}
        {division(3)}
        {check("failed repeal", "title:e_britannia = { var:w20c_bill_repeal = 1 var:w20c_bill_passed = 0 has_variable = w20c_hiring_due NOT = { has_variable = w20c_hiring_last } }")}
        {reopen}
        {division(4)}
        {check("repeal cancels", "w20c_order_open_trigger = no title:e_britannia = { var:w20c_bill_repeal = 1 var:w20c_bill_passed = 1 NOR = { has_variable = w20c_hiring_due has_variable = w20c_roads_act } }")}

        {reopen}
        {amend}
        {division(4)}
        title:e_britannia.holder = {{
            if = {{ limit = {{ gold > 24 }} remove_short_term_gold = {{ value = gold subtract = 24 }} }}
            else_if = {{ limit = {{ gold < 24 }} add_gold = {{ value = 24 subtract = gold }} }}
        }}
        save_scope_value_as = {{ name = premier_funds value = gold }}
        w20c_roads_order_effect = yes
        {check("24 insufficient", "w20c_order_open_trigger = no title:e_britannia = { holder = { gold = 24 } has_variable = w20c_hiring_due NOT = { has_variable = w20c_order_closed } } title:c_middlesex = { NOR = { has_county_modifier = w20c_hiring_modifier has_county_modifier = w20c_roads_modifier } }")}
        title:e_britannia.holder = {{ add_gold = 1 }}
        {check("25 sufficient", "w20c_order_open_trigger = yes")}
        w20c_roads_order_effect = yes
        w20c_roads_order_effect = yes
        {check("first order", "gold = scope:premier_funds title:e_britannia = { holder = { gold = 0 } has_variable = w20c_order_closed has_variable = w20c_hiring_last NOT = { has_variable = w20c_hiring_due } } title:c_middlesex = { has_county_modifier = w20c_hiring_modifier has_county_modifier = w20c_roads_modifier }")}
        title:e_britannia = {{ remove_variable = w20c_order_closed holder = {{ add_gold = 20 }} }}
        title:c_middlesex = {{
            remove_county_modifier = w20c_roads_modifier
            remove_county_modifier = w20c_hiring_modifier
        }}
        w20c_roads_order_effect = yes
        {check("ordinary order", "gold = scope:premier_funds title:e_britannia = { holder = { gold = 0 } has_variable = w20c_order_closed NOR = { has_variable = w20c_supply_closed has_variable = w20c_supply_grant } } title:c_middlesex = { has_county_modifier = w20c_roads_modifier NOT = { has_county_modifier = w20c_hiring_modifier } }")}
    """)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game, args.without_silk))))

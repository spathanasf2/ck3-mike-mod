"""Check weak hooks and binding family votes in one disposable 1929 campaign.

Exercise the interaction's guarded effect directly. CK3's run_interaction
examples do not specify a way to choose one of its four send options.
"""
from .campaign_probe import arguments
from .labour_cabinet_probe import JanuaryFormation
from .return_probe import CONTESTED, families
from .voice_probe import Ballot, EMPTY, OPENING, RETURNED


TITLES = {int(n): title for n, _, title, incoming in families() if incoming or n not in CONTESTED}
CLEAN = EMPTY + " NOR = { has_variable_list = w20c_supply_pressure has_variable_list = w20c_confidence_pressure }"
ROADS = """title:e_britannia = {
    w20c_hiring_accepted_trigger = yes var:w20c_pledge_23 = 1
    var:w20c_paid_count = 1 var:w20c_pledge_count = 1
    NOR = { has_variable = w20c_bill_closed has_variable = w20c_roads_act has_variable = w20c_hiring_due }
}"""


def target(person):
    return f"""save_scope_as = actor
        character:{person} = {{ save_scope_as = recipient }}
        add_hook = {{ type = favor_hook target = scope:recipient }}"""


def apply(division, side):
    return f"w20c_pressure_effect = {{ DIVISION = {division} SIDE = {side} }}"


def choices(division, sides):
    """Set the same four yes/no scopes the interaction's send options provide."""
    return "\n".join(
        f"save_scope_value_as = {{ name = w20c_pressure_{question}_{option} value = "
        + ("yes" if question == division and side in sides else "no") + " }"
        for question in ("supply", "confidence")
        for option, side in (("yes", "ayes"), ("no", "noes"))
    )


def pressure(test, label, seat, division, side):
    """The second, opposite request must leave the first commitment intact."""
    other = "noes" if side == "ayes" else "ayes"
    gate = f"w20c_can_pressure_trigger = {{ DIVISION = {division} }}"
    vote = f"""title:e_britannia = {{
        w20c_declared_vote_trigger = {{ LIST = w20c_{division}_pressure FAMILY = title:{TITLES[seat]} }}
        w20c_declared_vote_trigger = {{ LIST = w20c_{division}_voice_{side} FAMILY = title:{TITLES[seat]} }}
        NOT = {{ w20c_declared_vote_trigger = {{ LIST = w20c_{division}_voice_{other} FAMILY = title:{TITLES[seat]} }} }}
    }}"""
    ready = f"is_ai = no scope:recipient = {{ is_ai = yes }} has_usable_hook = scope:recipient {gate}"
    spent = f"NOT = {{ has_hook = scope:recipient }} NOT = {{ {gate} }} {vote}"
    return "\n".join((
        target(RETURNED[seat]), test.expect(label + " usable", ready),
        choices(division, (side, other)), test.expect(label + " ambiguous", "w20c_pressure_choice_trigger = no"),
        choices(division, (side,)), test.expect(label + " chosen", "w20c_pressure_choice_trigger = yes"),
        apply(division, side), test.expect(label + " spent", spent),
        apply(division, other), test.expect(label + " locked", spent),
        "clear_saved_scope = recipient clear_saved_scope = actor",
    ))


def refused(test, label, person, division):
    blocked = f"""is_ai = no has_usable_hook = scope:recipient
        NOT = {{ w20c_can_pressure_trigger = {{ DIVISION = {division} }} }}"""
    return "\n".join((target(person), test.expect(label + " unavailable", blocked),
                      apply(division, "ayes"), test.expect(label + " kept", blocked),
                      "clear_saved_scope = recipient clear_saved_scope = actor"))


def other_votes(division, compelled):
    """Fill only the other ordinary seats in the test copy to force two ties.

    The 16 odd seats vote Aye. MacDonald in seat 22 votes Aye on Supply
    and No on confidence, so seat 01 also votes No on Supply.
    """
    lines = ["title:e_britannia = {"]
    for n in range(1, 33):
        if n in (22, compelled):
            continue
        aye = n % 2 == 1 and (division != "supply" or n != 1)
        side = "ayes" if aye else "noes"
        lines.append(f"add_to_variable_list = {{ name = w20c_{division}_voice_{side} target = title:{TITLES[n]} }}")
    return "\n".join(lines + ["}"])


def opening(test):
    event = Ballot(test)
    event.act(f"""
        add_prestige = 100
        w20c_lobby_effect = {{ MEMBER = {OPENING[23]} SEAT = 23 }}
        w20c_hiring_offer_effect = yes
        w20c_hiring_accept_effect = yes
        save_scope_value_as = {{ name = pressure_prestige value = prestige }}
        {test.expect("Roads before", ROADS)}
        {target(OPENING[3])}
        {test.expect("eligible before switch", "has_usable_hook = scope:recipient w20c_can_pressure_trigger = { DIVISION = supply }")}
    """)
    # One human slot. Check the target gate separately while Churchill is human.
    event.switch(OPENING[3])
    human = """is_ai = no w20c_can_declare_supply_trigger = yes
        NOT = { w20c_pressure_target_trigger = { DIVISION = supply } }"""
    event.act(test.expect("human excluded", human))
    event.act("w20c_declare_supply_effect = { LIST = w20c_supply_voice_noes }")
    event.switch(OPENING[1])
    declared = """has_usable_hook = scope:recipient
        NOT = { w20c_can_pressure_trigger = { DIVISION = supply } }
        scope:recipient = { is_ai = yes w20c_member_vote_trigger = { LIST = w20c_supply_voice_noes }
            NOT = { w20c_member_vote_trigger = { LIST = w20c_supply_voice_ayes } } }
        title:e_britannia = { NOT = { has_variable_list = w20c_supply_pressure } }"""
    event.act(f"""
        {apply("supply", "ayes")}
        {test.expect("personal No stands", declared)}
        clear_saved_scope = recipient clear_saved_scope = actor
        {pressure(test, "premier to Henderson", 23, "supply", "noes")}
        {pressure(test, "premier to peer", 36, "supply", "ayes")}
        {test.expect("Roads after", "prestige = scope:pressure_prestige " + ROADS)}
    """)
    event.switch(OPENING[34])
    event.act(refused(test, "second actor", OPENING[23], "supply"))
    event.act(test.expect("still No", f"""character:{OPENING[23]} = {{
        w20c_member_vote_trigger = {{ LIST = w20c_supply_voice_noes }}
        NOT = {{ w20c_member_vote_trigger = {{ LIST = w20c_supply_voice_ayes }} }}
    }}"""))
    event.switch(test.root)
    test.step("\n".join(event.lines))


def returned_supply(test):
    event = Ballot(test)
    event.act("w20c_form_government_effect = yes")
    event.title("formation clears pressure", f"has_variable = w20c_new_house has_variable = w20c_labour_ministry {CLEAN}")
    event.act(test.expect("Baldwin now MP", "is_ai = no w20c_parliament_premier_trigger = no w20c_elector_trigger = yes"))
    event.act(refused(test, "outgoing family", OPENING[10], "supply"))
    event.title("outgoing family unbound", CLEAN)
    event.act(pressure(test, "MP to Clynes", 10, "supply", "noes"))
    event.switch(RETURNED[22])
    event.act(other_votes("supply", 10))
    event.act("w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }")
    event.title("returned Supply", f"""var:w20c_vote_10 = 2 var:w20c_vote_22 = 1 var:w20c_vote_33 = 2
        var:w20c_ayes = 16 var:w20c_noes = 17 has_variable = w20c_confidence_pending {CLEAN}""")
    event.switch(test.root)
    test.step("\n".join(event.lines))


def confidence(test):
    event = Ballot(test)
    event.act(refused(test, "peer on confidence", RETURNED[35], "confidence"))
    event.title("peer unbound", CLEAN)
    event.switch(RETURNED[34])
    event.act(pressure(test, "peer to MP", 5, "confidence", "ayes"))
    event.switch(RETURNED[22])
    event.act(other_votes("confidence", 5))
    event.act("w20c_parliament_challenge_effect = yes")
    event.title("confidence settled", f"""var:w20c_motion_05 = 1 var:w20c_motion_22 = 2 var:w20c_motion_33 = 2
        var:w20c_confidence_ayes = 16 var:w20c_confidence_noes = 17 var:w20c_confidence_result = 1
        NOT = {{ has_variable = w20c_confidence_pending }} has_variable = w20c_labour_ministry {CLEAN}""")
    return event.finish()


def scenario():
    test = JanuaryFormation("Hook pressure in both Houses", cutoff="1929.1.3")
    opening(test)
    returned_supply(test)
    return confidence(test)


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game.resolve(), args.without_silk))))

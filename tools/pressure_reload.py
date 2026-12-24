"""Check saved strong-hook cooldowns and forced votes in a disposable 1929 campaign."""
from .campaign_probe import Scenario, arguments
from .estimates_probe import MACDONALD, PLAYER, force_tie
from .pressure_probe import CLEAN, OPENING, TITLES, apply


CHURCHILL = OPENING[3]
COOLING = f"""has_strong_hook = character:{MACDONALD}
    NOT = {{ has_usable_hook = character:{MACDONALD} }}"""
SAVED = f"""{COOLING} has_strong_hook = character:{CHURCHILL}
    has_usable_hook = character:{CHURCHILL}
    title:e_britannia = {{
        w20c_declared_vote_trigger = {{ LIST = w20c_supply_pressure FAMILY = title:{PLAYER} }}
        w20c_declared_vote_trigger = {{ LIST = w20c_supply_voice_noes FAMILY = title:{PLAYER} }}
        NOT = {{ has_variable_list = w20c_supply_voice_ayes }}
    }}"""


def scenario():
    test = Scenario("Strong hooks through reload")
    check = test.expect
    ready = f"has_strong_hook = character:{MACDONALD} has_usable_hook = character:{MACDONALD}"
    # CK3 assigns the human slot after its startup save. Use the engine's hook
    # command and seed the two family records here. Exercise the guarded effect
    # with the second, unused hook once Baldwin is under human control.
    test.setup = f"""character:{test.root} = {{
        add_hook = {{ type = strong_favor_hook target = character:{MACDONALD} }}
        add_hook = {{ type = strong_favor_hook target = character:{CHURCHILL} }}
        {check("before use", ready)}
        use_hook = character:{MACDONALD}
        title:e_britannia = {{
            add_to_variable_list = {{ name = w20c_supply_pressure target = title:{PLAYER} }}
            add_to_variable_list = {{ name = w20c_supply_voice_noes target = title:{PLAYER} }}
        }}
        {check("before save", SAVED)}
    }}"""
    tied = f"""title:e_britannia = {{ var:w20c_vote_22 = 2 var:w20c_vote_33 = 2
        var:w20c_ayes = 16 var:w20c_noes = 17 has_variable = w20c_confidence_pending {CLEAN} }}"""
    test.step(f"""
        {check("after reload", "is_ai = no " + SAVED)}
        title:e_britannia = {{ {force_tie()} }}
        w20c_parliament_vote_effect = {{ GRANT = 25 RESISTANCE = 0 }}
        {check("saved No counted", tied)}
    """)

    # Supply has cleared. The same MP is now eligible for a different vote,
    # so the hook alone must prevent a second instruction.
    blocked = f"""{COOLING} w20c_pressure_pair_trigger = {{ DIVISION = confidence }}
        NOT = {{ w20c_can_pressure_trigger = {{ DIVISION = confidence }} }} {tied}"""
    bound = f"""has_strong_hook = scope:recipient NOT = {{ has_usable_hook = scope:recipient }}
        title:e_britannia = {{
            w20c_declared_vote_trigger = {{ LIST = w20c_confidence_pressure FAMILY = title:{TITLES[3]} }}
            w20c_declared_vote_trigger = {{ LIST = w20c_confidence_voice_noes FAMILY = title:{TITLES[3]} }}
            NOT = {{ has_variable_list = w20c_confidence_voice_ayes }}
        }}"""
    settled = f"""{COOLING} has_strong_hook = character:{CHURCHILL}
        NOT = {{ has_usable_hook = character:{CHURCHILL} }}
        title:e_britannia = {{ var:w20c_motion_03 = 2 var:w20c_vote_22 = 2
            NOT = {{ has_variable = w20c_confidence_pending }} {CLEAN} }}"""
    test.step(f"""
        character:{MACDONALD} = {{ save_scope_as = recipient }}
        {check("cooldown only", blocked)}
        {apply("confidence", "ayes")}
        {check("reuse denied", blocked)}
        clear_saved_scope = recipient
        character:{CHURCHILL} = {{ save_scope_as = recipient }}
        {check("unused hook ready", "w20c_can_pressure_trigger = { DIVISION = confidence }")}
        {apply("confidence", "noes")}
        {check("new cooldown", bound)}
        clear_saved_scope = recipient
        w20c_parliament_challenge_effect = yes
        {check("settled with both hooks retained", settled)}
    """)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game.resolve(), args.without_silk))))

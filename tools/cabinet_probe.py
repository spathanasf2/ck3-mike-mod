"""Test appointments, a confidence interruption, a royal succession and a change of premier."""
from .campaign_probe import Scenario, arguments


def scenario():
    test = Scenario("Cabinet")
    check = test.expect
    test.step(f"""
        {check("opening", "is_ai = no w20c_can_reshuffle_trigger = yes")}
        {check("reserved", "character:1300019233 = { w20c_cabinet_candidate_trigger = no } character:1300000339 = { w20c_cabinet_candidate_trigger = no }")}
        character:1300019218 = {{ save_scope_as = w20c_nominee }}
        w20c_review_minister_effect = yes
        {check("eligible", "w20c_reshuffle_choice_trigger = { POST = steward }")}
        title:e_britannia = {{ set_variable = w20c_confidence_pending }}
        w20c_reshuffle_effect = {{ POST = steward }}
        {check("suspended", "character:1300000394 = { has_council_position = councillor_steward }")}
        title:e_britannia = {{ remove_variable = w20c_confidence_pending }}
        w20c_reshuffle_effect = {{ POST = steward }}
        {check("new minister", "character:1300019218 = { has_council_position = councillor_steward w20c_cabinet_candidate_trigger = no } character:1300000394 = { is_assembly_member = yes NOT = { is_councillor_of = title:e_britannia.holder } }")}
        title:e_britannia.holder = {{ death = {{ death_reason = death_natural_causes }} }}

        {check("succession", "title:e_britannia.holder = { this = character:1300000560 diarch ?= character:1300000373 } character:1300019218 = { is_councillor_of = title:e_britannia.holder has_council_position = councillor_steward }")}
        character:1300019215 = {{ save_scope_as = w20c_nominee }}
        w20c_review_minister_effect = yes
        w20c_parliament_step_down_effect = yes
        w20c_reshuffle_effect = {{ POST = chancellor }}
        {check("old premier blocked", "is_ai = no w20c_can_reshuffle_trigger = no character:1300019204 = { has_council_position = councillor_chancellor }")}
        set_player_character = character:1300000339
        character:1300000339 = {{
            {check("stale review blocked", "w20c_can_reshuffle_trigger = yes NOT = { w20c_reshuffle_choice_trigger = { POST = chancellor } }")}
            w20c_review_minister_effect = yes
            w20c_reshuffle_effect = {{ POST = chancellor }}
            {check("successor", "character:1300019215 = { has_council_position = councillor_chancellor } character:1300019218 = { has_council_position = councillor_steward }")}
        }}
    """)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game, args.without_silk))))

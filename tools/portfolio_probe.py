"""Verify the individual Cabinet record through the end of succession and a monthly update."""
from .campaign_probe import Scenario, arguments


def scenario():
    test = Scenario("Portfolio continuity", player=None, root="1300000560")
    check = test.expect
    held = "character:1300019218 = { is_councillor_of = title:e_britannia.holder has_council_position = councillor_steward }"
    # No player present. Arrange the same position and stored nominee as
    # the human appointment tested separately by cabinet_probe.
    test.step(f"""
        character:1300019218 = {{ save_scope_as = w20c_nominee }}
        w20c_install_nominee_effect = {{ POST = steward }}
        title:e_britannia = {{ set_variable = {{ name = w20c_saved_councillor_steward value = scope:w20c_nominee }} }}
        {check("appointed", held)}
        title:e_britannia.holder = {{ death = {{ death_reason = death_natural_causes }} }}
    """)
    test.step(f"""
        {check("Edward", "this = title:e_britannia.holder diarch ?= character:1300000373")}
        {check("restored", held)}
    """,3)
    test.step(f"""
        {check("February", held)}
        {check("roll", "primary_title = { any_full_assembly_member = { count = 40 } }")}
    """,35)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario().run(args.game, args.without_silk))))

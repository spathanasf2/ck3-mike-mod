"""Check the election Cabinet in disposable campaigns with a January formation date."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .script import read
from .validate import ROOT


BALDWIN = "1300000373"
MACDONALD = "1300000358"
GEORGE = "1300000259"
EDWARD = "1300000560"
LABOUR = {
    "w20c_councillor_prime_minister": MACDONALD,
    "w20c_councillor_health": "1300029212",
    "councillor_chancellor": "1300000219",
    "councillor_steward": "1300000351",
    "councillor_marshal": "1300029211",
    "councillor_spymaster": "1300029210",
}
RETURN = {
    "w20c_councillor_prime_minister": BALDWIN,
    "w20c_councillor_health": "1300000339",
    "councillor_chancellor": "1300019204",
    "councillor_steward": "1300000394",
    "councillor_marshal": "1300019205",  # Hoare, since Bridgeman has left the roll.
    "councillor_spymaster": "1300019207",
}


class JanuaryFormation(Scenario):
    """Move only the formation boundary in the campaign copy prepared by Scenario.run."""

    def __init__(self, name, *, cutoff, **kwargs):
        super().__init__(name, **kwargs)
        self.cutoff = cutoff

    def stage(self, mod):
        path = mod / "common/scripted_triggers/w20c_election.txt"
        if not (path.resolve().is_relative_to((ROOT / "build").resolve())
                and (mod / "tests/w20c.txt").is_file()):
            raise ValueError("Expected an isolated CK3 campaign copy")
        source = read(path)
        for operator in (">=", "<"):
            guard = f"current_date {operator} 1929.6.5"
            if source.count(guard) != 1:
                raise ValueError(f"Check the formation boundary in {path.name} for {guard}")
            source = source.replace(guard, f"current_date {operator} {self.cutoff}")
        path.write_bytes(source.encode("utf-8-sig"))
        super().stage(mod)


def snapshot(test, label, king, *, labour=True):
    ministers = LABOUR if labour else RETURN
    premier = ministers["w20c_councillor_prime_minister"]
    party = "has_variable = w20c_labour_ministry"
    if not labour:
        party = "NOT = { " + party + " }"
    checks = [test.expect(label + " government", f"""title:e_britannia = {{
        has_variable = w20c_new_house {party}
        holder = {{ this = character:{king} has_diarchy_type = w20c_premiership
            diarch ?= character:{premier} }}
        any_full_assembly_member = {{ count = 33 is_major_assembly_member = yes }}
        any_full_assembly_member = {{ count = 7 is_major_assembly_member = no }}
    }}
    character:{premier} = {{ w20c_parliament_premier_trigger = yes
        w20c_parliament_executive_trigger = yes }}""")]
    for office, person in ministers.items():
        checks.append(test.expect(f"{label} {office}", f"""character:{person} = {{
            is_councillor_of = title:e_britannia.holder has_council_position = {office}
            is_assembly_member = yes w20c_elector_trigger = yes }}"""))
    for seat in ("10", "11", "12", "16", "17", "20", "21"):
        checks.append(test.expect(f"{label} seat {seat}", f"""
            character:13000292{seat} = {{ w20c_elector_trigger = yes is_assembly_member = yes }}
            character:13000192{seat} = {{ w20c_elector_trigger = no is_assembly_member = no }}"""))
    return "\n".join(checks)


def reload_cabinet():
    test = JanuaryFormation("Labour reload and succession", cutoff="1929.1.1",
                            player="c_nf_w20c_1929_158", root=MACDONALD)
    # No player has been assigned yet. Exercise the title effect before CK3's
    # startup save and use the normal player checks once play has begun.
    test.setup = "title:e_britannia = { w20c_election_transfer_effect = yes }\n" + snapshot(
        test, "before reload", GEORGE)
    active = "is_ai = no w20c_can_reshuffle_trigger = yes w20c_parliament_can_step_down_trigger = yes"
    test.step(f"""
        {snapshot(test, "after reload", GEORGE)}
        {test.expect("MacDonald controls Cabinet", active)}
        title:e_britannia.holder = {{ death = {{ death_reason = death_natural_causes }} }}
        {snapshot(test, "succession", EDWARD)}
        {test.expect("MacDonald under Edward", active)}
        w20c_parliament_step_down_effect = yes
        {snapshot(test, "resignation", EDWARD, labour=False)}
        {test.expect("MacDonald retained", "is_ai = no w20c_parliament_observer_trigger = yes w20c_can_reshuffle_trigger = no title:e_britannia = { var:w20c_confidence_result = 4 }")}
    """)
    return test


def baldwin():
    test = JanuaryFormation("Baldwin enters opposition", cutoff="1929.1.3")
    test.step(f"""
        w20c_form_government_effect = yes
        {test.expect("too early", "is_ai = no w20c_parliament_premier_trigger = yes w20c_can_form_trigger = no title:e_britannia = { NOT = { has_variable = w20c_new_house } }")}
    """)
    opposition = """is_ai = no w20c_parliament_premier_trigger = no
        w20c_parliament_observer_trigger = yes w20c_parliament_executive_trigger = no
        w20c_can_reshuffle_trigger = no w20c_parliament_can_step_down_trigger = no
        w20c_can_form_trigger = no character:1300000358 = { is_ai = yes }"""
    test.step(f"""
        {test.expect("formation available", "is_ai = no w20c_can_form_trigger = yes")}
        w20c_form_government_effect = yes
        {test.expect("Baldwin retained", opposition)}
        w20c_parliament_step_down_effect = yes
    """, days=2)
    test.step(snapshot(test, "opposition", GEORGE) + "\n" + test.expect("Baldwin blocked", opposition))
    return test


def vacancy():
    test = JanuaryFormation("Unavailable nominees", cutoff="1929.1.2")
    check = test.expect
    # Use the base game's council hiring restriction in this disposable copy.
    test.step(f"""
        character:1300000351 = {{ set_variable = {{ name = block_hire_councillor value = title:e_britannia.holder }} }}
        w20c_form_government_effect = yes
        {check("Snowden barred", "w20c_can_form_trigger = no w20c_parliament_premier_trigger = yes character:1300000394 = { has_council_position = councillor_steward } title:e_britannia = { NOT = { has_variable = w20c_new_house } }")}
        character:1300000351 = {{ remove_variable = block_hire_councillor }}
        w20c_form_government_effect = yes
        {snapshot(test,"available", GEORGE)}
        character:1300019205 = {{ set_variable = {{ name = block_hire_councillor value = title:e_britannia.holder }} }}
        character:1300000358 = {{ w20c_parliament_step_down_effect = yes }}
        {check("fallback", "w20c_parliament_premier_trigger = yes character:1300019208 = { has_council_position = councillor_marshal } character:1300029211 = { NOT = { is_councillor_of = title:e_britannia.holder } }")}
    """)
    return test


if __name__ == "__main__":
    cases = {"vacancy": vacancy, "reload": reload_cabinet, "baldwin": baldwin}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    parser.add_argument("--case", choices=cases)
    args = parser.parse_args()
    selected = [args.case] if args.case else cases
    results = [cases[name]().run(args.game.resolve(), args.without_silk) for name in selected]
    raise SystemExit(int(any(results)))

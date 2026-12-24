"""Check Assembly access and the packaged law and decree guards, without GUI clicks."""
from .campaign_probe import arguments
from .labour_cabinet_probe import BALDWIN, GEORGE, MACDONALD, JanuaryFormation
from .return_probe import CONTESTED, families
from .script import blocks, read
from .voice_probe import Ballot


class NativeAccess(JanuaryFormation):
    def stage(self, mod):
        # Use the rules actually shipped in the ZIP. Only the disposable copy
        # gains named wrappers so the test can evaluate them in character scope.
        common = mod / "common"
        access = dict(blocks(read(common / "scripted_triggers/w20c_constitution.txt")))
        if "w20c_assembly_access_trigger" not in access:
            raise ValueError("The packaged constitution has no Assembly access rule")
        laws = dict(blocks(read(common / "law_groups/w20c_constitution.txt")))
        decisions = dict(blocks(read(common / "decisions/w20c_decree.txt")))
        propose = dict(blocks(laws["w20c_expenditure_scrutiny"]))["can_propose"]
        decree = dict(blocks(decisions["w20c_london_relief_decree_decision"]))["is_shown"]
        if not propose.strip() or not decree.strip():
            raise ValueError("Expected nonempty Public accounts and London Relief guards")
        super().stage(mod)  # JanuaryFormation checks isolation before writing.
        path = common / "scripted_triggers/zz_w20c_trial_native_access.txt"
        with path.open("x", encoding="utf-8-sig") as output:
            output.write(f"w20c_trial_propose_trigger = {{{propose}}}\n")
            output.write(f"w20c_trial_decree_trigger = {{{decree}}}\n")


def yes(condition):
    return "yes" if condition else "no"


def expect_flag(trigger, present):
    return trigger if present else "NOT = { " + trigger + " }"


def snapshot(event, label, pm, *, returned, silk, challenged=False, finish=True):
    """Visit the sovereign and both benches, including both holders of each changed seat."""
    event.title(label + " assembly", f"""
        {expect_flag("has_variable = w20c_confidence_pending", challenged)}
        {expect_flag("has_variable = w20c_new_house", returned)}
        holder = {{
            this = character:{GEORGE} has_realm_law = w20c_houses_of_parliament
            has_realm_law = w20c_ordinary_scrutiny diarch ?= character:{pm}
        }}
        any_full_assembly_member = {{ count = 40 }}
        any_full_assembly_member = {{ count = 33 is_major_assembly_member = yes }}
        any_full_assembly_member = {{ count = 7 is_major_assembly_member = no }}
    """)
    check = event.test.expect
    event.switch(GEORGE)
    event.act(check(label + " Crown", f"""
        is_ai = no {expect_flag("has_dlc_feature = silk_and_silver", silk)}
        w20c_parliament_crown_trigger = yes is_assembly_member = no
        w20c_assembly_access_trigger = {yes(silk)}
        w20c_trial_propose_trigger = no w20c_trial_decree_trigger = {yes(silk)}
    """))
    for seat, person, family, incoming in families():
        # PM candidates, an ordinary MP, Speaker, peer and all rotating pairs.
        if seat not in ("01", "02", "22", "28", "33", "39") and seat not in CONTESTED:
            continue
        active = seat not in CONTESTED or incoming == returned
        rank = "is_major_assembly_member = " + yes(int(seat) <= 33) if active else ""
        event.switch(person)
        event.act(check(label + (" incoming " if incoming else " opening ") + seat, f"""
            is_ai = no has_title = title:{family} w20c_parliament_reader_trigger = yes
            w20c_elector_trigger = {yes(active)} is_assembly_member = {yes(active)} {rank}
            w20c_parliament_premier_trigger = {yes(person == pm)}
            w20c_assembly_access_trigger = {yes(silk and active)}
            w20c_trial_propose_trigger = {yes(silk and person == pm and not challenged)}
            w20c_trial_decree_trigger = no
        """))
    event.switch(event.test.root)
    if finish:
        event.test.step("\n".join(event.lines))


def divide(event, division, side):
    """Bind the 31 ordinary MPs in the test copy. MacDonald's seat stays automatic."""
    votes = [f"add_to_variable_list = {{ name = w20c_{division}_voice_{side} target = title:{title} }}"
             for seat, _, title, incoming in families()
             if int(seat) <= 32 and seat != "22" and (incoming or seat not in CONTESTED)]
    if len(votes) != 31:
        raise ValueError("Expected 31 elected Commons votes besides the Prime Minister")
    event.switch(MACDONALD)
    event.act("title:e_britannia = {\n" + "\n".join(votes) + "\n}")
    if division == "supply":
        event.act("w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }")
        event.title("supply defeated", "var:w20c_ayes = 1 var:w20c_noes = 31 var:w20c_supply_passed = 0")
    else:
        event.act("w20c_parliament_challenge_effect = yes")
        event.title("ministry defeated", """var:w20c_confidence_ayes = 31 var:w20c_confidence_noes = 1
            var:w20c_confidence_result = 2 has_variable = w20c_supply_closed""")


def scenario(without_silk=False):
    test = NativeAccess("Assembly access and proposal rights", cutoff="1929.1.3")
    silk = not without_silk
    snapshot(Ballot(test), "January", BALDWIN, returned=False, silk=silk)
    labour = Ballot(test)
    labour.act("w20c_form_government_effect = yes")
    snapshot(labour, "Labour", MACDONALD, returned=True, silk=silk)
    challenge = Ballot(test)
    divide(challenge, "supply", "noes")
    # Finish inside the same hidden event. A player-facing challenge can
    # pause the calendar between the two ballots in a headless campaign.
    snapshot(challenge, "challenge", MACDONALD, returned=True, silk=silk, challenged=True, finish=False)
    divide(challenge, "confidence", "ayes")
    snapshot(challenge, "Conservative return", BALDWIN, returned=True, silk=silk)
    return test


if __name__ == "__main__":
    args = arguments(__doc__)
    raise SystemExit(int(bool(scenario(args.without_silk).run(args.game.resolve(), args.without_silk))))

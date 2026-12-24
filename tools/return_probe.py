"""Check Westminster family membership in an isolated copy of the current ZIP."""
import argparse
from pathlib import Path

from .campaign_probe import Scenario
from .government import titles
from .westminster import seats


CONTESTED = ("10", "11", "12", "16", "17", "20", "21")
RETURN = "title:e_britannia = { w20c_return_members_effect = yes }"


def families():
    """The 40 January titles remain the canonical roll. Seven have alternatives."""
    for row, title in zip(seats(), titles(), strict=True):
        yield row["seat"], row["character_id"], title, False
    for seat in CONTESTED:
        yield seat, "13000292" + seat, "c_nf_w20c_return_" + seat, True


def snapshot(test, label, day, returned):
    """Test every identity as well as the native total, including both sets of MPs."""
    state = "has_variable = w20c_new_house"
    if not returned:
        state = "NOT = { " + state + " }"
    checks = [test.expect(label + " roll", f"""current_date = {day}
        title:e_britannia = {{
            {state}
            holder = {{ has_realm_law = w20c_houses_of_parliament is_assembly_member = no }}
            any_full_assembly_member = {{ count = 40 }}
            any_full_assembly_member = {{ count = 33 is_major_assembly_member = yes }}
            any_full_assembly_member = {{ count = 7 is_major_assembly_member = no }}
        }}""")]
    for seat, person, family, incoming in families():
        active = seat not in CONTESTED or incoming == returned
        member = "yes" if active else "no"
        commons = "yes" if active and int(seat) <= 33 else "no"
        lords = "yes" if int(seat) > 33 else "no"
        rank = f"is_major_assembly_member = {commons}" if active else ""
        key = label + (" incoming " if incoming else " original ") + seat
        checks.append(test.expect(key, f"""character:{person} = {{
            is_playable_character = yes is_house_head = yes liege = title:e_britannia.holder
            has_title = title:{family} any_held_title = {{ count = 1 is_noble_family_title = yes }}
            w20c_commons_seat_trigger = {commons} w20c_lords_seat_trigger = {lords}
            w20c_elector_trigger = {member} is_assembly_member = {member} {rank}
        }}"""))
    return "\n".join(checks)


def declarations(test, label, *, seed=False):
    # Observers cannot submit a personal vote. Set up both lists only in this
    # test copy and check the production lookups across the save and month tick.
    lines = []
    for n, seat in enumerate(CONTESTED):
        vote, reverse = ("ayes", "noes") if n % 2 == 0 else ("noes", "ayes")
        if seed:
            lines.append(f"""title:e_britannia = {{
                add_to_variable_list = {{ name = w20c_declared_{vote} target = title:c_nf_w20c_return_{seat} }}
            }}""")
        lines.append(f"""character:13000292{seat} = {{
            w20c_member_declare_effect = {{ LIST = w20c_declared_{reverse} }}
        }}""")
        lines.append(test.expect(f"{label} declaration {seat}", f"""
            character:13000292{seat} = {{
                is_ai = yes w20c_member_free_trigger = no
                w20c_member_vote_trigger = {{ LIST = w20c_declared_{vote} }}
                NOT = {{ w20c_member_vote_trigger = {{ LIST = w20c_declared_{reverse} }} }}
            }}
            title:c_nf_w20c_westminster_{seat}.holder = {{ w20c_member_declared_trigger = no }}"""))
    return "\n".join(lines)


def observer():
    test = Scenario("Assembly return and reload", player=None)
    # Exercise only the seating effect, independently of the election date.
    # Scenario checks that CK3 actually saves and reloads between these markers.
    test.setup = "\n".join((
        snapshot(test, "before opening", "1929.1.1", False),
        RETURN,
        snapshot(test, "before returned", "1929.1.1", True),
        declarations(test, "before", seed=True),
    ))
    test.step(snapshot(test, "after reload", "1929.1.2", True) + "\n" + declarations(test, "after"))
    test.step(snapshot(test, "month", "1929.2.2", True) + "\n" + declarations(test, "month"), days=31)
    return test


def member():
    test = Scenario("Incoming MP declares", player="c_nf_w20c_return_10", root="1300029210")
    declared = """is_ai = no w20c_member_free_trigger = no
        w20c_member_vote_trigger = { LIST = w20c_declared_ayes }
        NOT = { w20c_member_vote_trigger = { LIST = w20c_declared_noes } }"""
    test.step(f"""
        {snapshot(test, "opening", "1929.1.2", False)}
        w20c_member_declare_effect = {{ LIST = w20c_declared_noes }}
        {test.expect("outside", "is_ai = no w20c_member_free_trigger = no w20c_member_declared_trigger = no")}
        {RETURN}
        {snapshot(test, "returned", "1929.1.2", True)}
        {test.expect("seated", "is_ai = no w20c_member_free_trigger = yes")}
        w20c_member_declare_effect = {{ LIST = w20c_declared_ayes }}
        w20c_member_declare_effect = {{ LIST = w20c_declared_noes }}
        {test.expect("declared once", declared)}
    """)
    test.step(snapshot(test, "month", "1929.2.2", True) + "\n" + test.expect("still declared", declared), days=31)
    return test


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--without-silk", action="store_true")
    parser.add_argument("--case", choices=("observer", "member"), default="observer")
    args = parser.parse_args()
    case = observer if args.case == "observer" else member
    raise SystemExit(int(bool(case().run(args.game, args.without_silk))))

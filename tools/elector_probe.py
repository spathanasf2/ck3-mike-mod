"""Exercise all 40 player roles in a disposable, non-graphical CK3 test campaign."""
import argparse
import json
import re
from pathlib import Path

from . import continuity, government, playtest, premier, westminster
from .validate import SOURCE, version


def mark(key, condition):
    return f'if = {{ limit = {{ {condition} }} debug_log = "W20C_ELECTOR {key}" }}'


def stage(mod, start=1):
    action = """on_game_start = { on_actions = { w20c_test_electors } }
w20c_test_electors = {
    effect = { character:1300000373 = { trigger_event = { id = w20celector.1 days = 2 } } }
}
"""
    members = westminster.seats()
    player = members[start - 1]["character_id"]
    lines = ["""namespace = w20celector
w20celector.1 = {
    type = character_event
    hidden = yes
    immediate = {"""]
    expected = []

    def check(key, condition):
        expected.append(key)
        lines.append(mark(key, condition))

    def switch(person):
        nonlocal player
        lines.append(f"character:{player} = {{ set_player_character = character:{person} }}")
        player = person

    check("start", f"character:{player} = {{ is_ai = no w20c_elector_trigger = yes }}")
    if start != 1:
        switch(members[0]["character_id"])
    # Force a known split by using each player's own declaration effect.
    # The office votes Aye, the Speaker abstains and both Houses pass by one seat.
    check("premier", "is_ai = no w20c_member_free_trigger = no w20c_bill_open_trigger = yes")
    votes = {"01": 1, "33": 0}
    for row in members[1:]:
        switch(row["character_id"])
        seat = row["seat"]
        n = int(seat)
        lines.append(f"character:{player} = {{")
        if n == 33:
            check("speaker", "is_ai = no w20c_elector_trigger = yes w20c_member_free_trigger = no")
        else:
            yes = n <= 17 or 34 <= n <= 37
            desired, reverse = ("ayes", "noes") if yes else ("noes", "ayes")
            votes[seat] = 1 if yes else 2
            for choice in (desired, reverse):
                lines.append(f"w20c_member_declare_effect = {{ LIST = w20c_declared_{choice} }}")
            check(seat, f"""is_ai = no w20c_member_free_trigger = no
                w20c_member_vote_trigger = {{ LIST = w20c_declared_{desired} }}
                NOT = {{ w20c_member_vote_trigger = {{ LIST = w20c_declared_{reverse} }} }}""")
        lines.append("}")
    switch(members[0]["character_id"])
    check("locked", """is_ai = no
        NOT = { w20c_pledge_available_trigger = { MEMBER = 1300000394 SEAT = 03 } }
        NOT = { w20c_pledge_available_trigger = { MEMBER = 1300000358 SEAT = 22 } }""")
    lines.append("w20c_bill_vote_effect = yes")
    lines.append("title:e_britannia = {")
    check("roll", " ".join(f"var:w20c_bill_{seat} = {vote}" for seat, vote in votes.items()))
    check("law", """var:w20c_bill_ayes = 17 var:w20c_bill_noes = 15
        var:w20c_bill_contents = 4 var:w20c_bill_not_contents = 3
        has_variable = w20c_roads_act
        NOT = { has_variable_list = w20c_declared_ayes }
        NOT = { has_variable_list = w20c_declared_noes }""")
    lines.append("}")
    switch("1300000259")
    lines.append("title:e_britannia.holder = { add_gold = 100")
    decree = "can_execute_decision = w20c_london_relief_decree_decision"
    check("decree", f"is_ai = no w20c_order_open_trigger = no {decree}")
    lines.append("title:e_britannia = { set_variable = w20c_confidence_pending }")
    check("suspended", f"NOT = {{ {decree} }}")
    lines.append("title:e_britannia = { remove_variable = w20c_confidence_pending } }")
    switch(members[0]["character_id"])
    check("returned", "is_ai = no w20c_order_open_trigger = yes")
    lines.append('debug_log = "W20C_ELECTOR END" } }')
    (mod/"common/on_action/zz_w20c_probe.txt").write_bytes(action.encode("utf-8-sig"))
    (mod/"events/w20c_elector_test.txt").write_bytes(("\n".join(lines)+"\n").encode("utf-8-sig"))
    return expected + ["END"]


def run(game, start=1):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, diagnostics=False)
    print(profile, flush=True)
    expected = stage(continuity.isolate_scenarios(profile, release), start)
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_ELECTOR END",
                                   player=government.titles()[start - 1], disable_ai=True)
    debug, errors = [(profile/"logs"/name).read_text(encoding="utf-8-sig", errors="replace")
                     for name in ("debug.log","error.log")]
    found = re.findall(r": W20C_ELECTOR (.+)",debug)
    issues = [stop] if stop else []
    if expected != found:
        issues.append("Missing or out-of-order checks " + str(sorted(set(expected)-set(found))))
    if re.search(r"w20c_(?:declaration|member_|elector_test|london_relief|statute|whips)", errors):
        issues.append("Inspect electoral script errors")
    result = dict(release=release, year=1929, start=start, checks=found, issues=issues)
    (profile/"result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(len(found), "of", len(expected), "checks", issues,flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--start-seat", type=int, default=1, choices=range(1,41))
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), args.start_seat))))

"""Exercise the 1929 roads bill, Westminster pledges and county order in a fresh CK3 profile."""
import argparse
import json
from pathlib import Path
import re

from . import continuity, playtest, premier, westminster
from .validate import SOURCE, version


ACTION = """on_game_start = { on_actions = { w20c_bill_probe } }
w20c_bill_probe = {
    effect = {
        character:1300000373 = { trigger_event = { id = w20cbillprobe.1 days = 1 } }
    }
}
"""


def dump(label):
    """Read each seat separately, so a missing variable cannot masquerade as an abstention."""
    def value(key):
        return f"[{westminster.TITLE}.Var('w20c_bill_{key}').GetValue|0]"

    rows = []
    for n in range(1, 41):
        seat = f"{n:02}"
        rows.append(f"""if = {{
            limit = {{ has_variable = w20c_bill_{seat} }}
            debug_log = "W20C_BILL {label} {seat} {value(seat)}"
        }}""")
    keys = ("ayes", "noes", "contents", "not_contents", "passed", "repeal")
    totals = " ".join(map(value, keys))
    present = " ".join(f"has_variable = w20c_bill_{k}" for k in keys)
    rows.append(f"""if = {{
        limit = {{ {present} }}
        debug_log = "W20C_BILL {label} totals {totals}"
    }}
    if = {{ limit = {{ has_variable = w20c_roads_act }} debug_log = "W20C_BILL {label} act 1" }}
    else = {{ debug_log = "W20C_BILL {label} act 0" }}""")
    return "\n".join(rows)


def controlled(label, ayes, contents):
    # Exercise the production return at the boundaries regardless of the live random roll.
    # Seed the peers even on a tie to check that the return clears stale votes.
    rows = ["remove_variable = w20c_bill_closed"]
    for n in range(1, 41):
        if n != 33:
            yes = n <= ayes if n <= 32 else n <= 33 + contents
            rows.append(f"set_variable = {{ name = w20c_bill_{n:02} value = {1 if yes else 2} }}")
    rows.extend([f"set_variable = {{ name = w20c_bill_ayes value = {ayes} }}",
                 f"set_variable = {{ name = w20c_bill_contents value = {contents} }}",
                 "w20c_bill_return_effect = yes", dump(label)])
    return "\n".join(rows)


def probe():
    """Run after the engine assigns Baldwin. All setup is confined to the disposable copy."""
    cleared = " ".join(f"has_variable = w20c_pledge_{n:02}" for n in (3, 22, 23, 24, 25, 26, 27, 30))
    event = """namespace = w20cbillprobe
w20cbillprobe.1 = {
    type = character_event
    hidden = yes
    immediate = {
        if = { limit = { has_dlc_feature = silk_and_silver } debug_log = "W20C_BILL silk on" }
        else = { debug_log = "W20C_BILL silk off" }
        add_prestige = 100
        save_scope_value_as = { name = pm_prestige value = prestige }
        save_scope_value_as = { name = pm_gold value = gold }
        title:e_britannia.holder = {
            add_gold = 100
            save_scope_value_as = { name = royal_gold value = gold }
            save_scope_value_as = { name = royal_prestige value = prestige }
        }
        if = {
            limit = {
                is_ai = no w20c_parliament_premier_trigger = yes
                w20c_bill_open_trigger = yes w20c_order_open_trigger = no
                title:e_britannia.holder = { w20c_bill_open_trigger = yes }
                character:1300000339 = { w20c_bill_open_trigger = no }
                NOT = { has_hook = character:1300000394 }
                NOT = { w20c_can_whip_trigger = { MEMBER = 1300000394 SEAT = 03 } }
                NOT = { w20c_can_lobby_trigger = { MEMBER = 1300000358 SEAT = 03 } }
            }
            debug_log = "W20C_BILL gates"
        }
        character:1300000339 = { w20c_bill_vote_effect = yes }
        w20c_roads_order_effect = yes
        w20c_whip_effect = { MEMBER = 1300000394 SEAT = 03 }
        title:e_britannia = { set_variable = { name = w20c_confidence_pending value = 1 } }
        w20c_lobby_effect = { MEMBER = 1300000358 SEAT = 22 }
        w20c_bill_vote_effect = yes
        if = {
            limit = {
                w20c_bill_open_trigger = no
                title:e_britannia = {
                    NOT = { OR = { has_variable = w20c_bill_closed has_variable = w20c_bill_01
                        has_variable = w20c_order_closed has_variable = w20c_pledge_count } }
                }
                title:e_britannia.holder = { gold = scope:royal_gold }
                prestige = scope:pm_prestige
            }
            debug_log = "W20C_BILL blocked"
        }
        title:e_britannia = { remove_variable = w20c_confidence_pending }
        add_hook = { type = favor_hook target = character:1300000394 }
        if = {
            limit = {
                has_usable_hook = character:1300000394
                w20c_can_whip_trigger = { MEMBER = 1300000394 SEAT = 03 }
            }
            debug_log = "W20C_BILL hook available"
        }
        w20c_whip_effect = { MEMBER = 1300000394 SEAT = 03 }
        if = {
            limit = {
                NOT = { has_hook = character:1300000394 }
                prestige = scope:pm_prestige
                title:e_britannia = { var:w20c_pledge_03 = 2 var:w20c_pledge_count = 1
                    NOT = { has_variable = w20c_paid_count } }
            }
            debug_log = "W20C_BILL hook spent"
        }
        w20c_lobby_effect = { MEMBER = 1300000358 SEAT = 22 }
        w20c_lobby_effect = { MEMBER = 1300000358 SEAT = 22 }
        if = {
            limit = {
                prestige = { value = scope:pm_prestige subtract = 10 }
                NOT = { w20c_can_lobby_trigger = { MEMBER = 1300000358 SEAT = 22 } }
                w20c_can_lobby_trigger = { MEMBER = 1300000219 SEAT = 23 }
            }
            debug_log = "W20C_BILL paid once"
        }
        w20c_lobby_effect = { MEMBER = 1300000219 SEAT = 23 }
        w20c_lobby_effect = { MEMBER = 1300000240 SEAT = 30 }
        w20c_lobby_effect = { MEMBER = 1300000237 SEAT = 24 }
        if = {
            limit = {
                prestige = { value = scope:pm_prestige subtract = 30 }
                NOT = { w20c_can_lobby_trigger = { MEMBER = 1300000237 SEAT = 24 } }
                title:e_britannia = {
                    var:w20c_pledge_count = 4 var:w20c_paid_count = 3
                    var:w20c_pledge_03 = 2 var:w20c_pledge_22 = 1
                    var:w20c_pledge_23 = 1 var:w20c_pledge_30 = 1
                    NOT = { has_variable = w20c_pledge_24 }
                }
            }
            debug_log = "W20C_BILL cap"
        }
        w20c_bill_vote_effect = yes
        title:e_britannia = { $LIVE$ }
        w20c_bill_vote_effect = yes
        w20c_lobby_effect = { MEMBER = 1300000237 SEAT = 24 }
        title:e_britannia = { $REPEAT$ }
        if = {
            limit = {
                w20c_bill_open_trigger = no w20c_parliament_open_trigger = yes
                prestige = { value = scope:pm_prestige subtract = 30 }
                title:e_britannia = { has_variable = w20c_bill_closed $CLEARED$ }
            }
            debug_log = "W20C_BILL cooldown"
        }
        title:e_britannia = {
            if = { limit = { has_variable = w20c_roads_act } remove_variable = w20c_roads_act }
            $TIE$
            $VETO$
            $ENACT$
        }
        character:1300000339 = { w20c_roads_order_effect = yes }
        title:e_britannia = { set_variable = { name = w20c_confidence_pending value = 1 } }
        w20c_roads_order_effect = yes
        title:e_britannia = { remove_variable = w20c_confidence_pending }
        if = {
            limit = {
                w20c_order_open_trigger = yes
                title:e_britannia.holder = { gold = scope:royal_gold w20c_order_open_trigger = yes }
                character:1300000339 = { w20c_order_open_trigger = no }
            }
            debug_log = "W20C_BILL order open"
        }
        w20c_roads_order_effect = yes
        w20c_roads_order_effect = yes
        if = {
            limit = {
                w20c_order_open_trigger = no gold = scope:pm_gold
                title:e_britannia.holder = { gold = { value = scope:royal_gold subtract = 20 }
                    prestige = scope:royal_prestige }
                title:c_middlesex = { has_county_modifier = w20c_roads_modifier }
                title:e_britannia = { has_variable = w20c_order_closed has_variable = w20c_roads_act }
            }
            debug_log = "W20C_BILL order paid once"
        }
        title:e_britannia = {
            $RETAIN$
            $REPEAL$
            remove_variable = w20c_bill_closed
        }
        w20c_lobby_effect = { MEMBER = 1300000358 SEAT = 22 }
        if = {
            limit = { title:e_britannia = { var:w20c_pledge_22 = 1 var:w20c_paid_count = 1 } }
            debug_log = "W20C_BILL new pledge"
        }
        w20c_parliament_step_down_effect = yes
        if = {
            limit = {
                is_ai = no w20c_bill_open_trigger = no
                character:1300000339 = { w20c_bill_open_trigger = yes }
                title:c_middlesex = { has_county_modifier = w20c_roads_modifier }
                title:e_britannia = {
                    $CLEARED$
                    has_variable = w20c_order_closed
                    NOT = { OR = { has_variable = w20c_supply_grant has_variable = w20c_supply_closed
                        has_variable = w20c_vote_01 has_variable = w20c_confidence_pending } }
                }
            }
            debug_log = "W20C_BILL handover"
        }
        debug_log = "W20C_BILL END"
    }
}
"""
    event = event.replace("$CLEARED$", "NOT = { OR = { has_variable = w20c_pledge_count "
                          "has_variable = w20c_paid_count " + cleared + " } }")
    for label in ("live", "repeat"):
        event = event.replace(f"${label.upper()}$", dump(label))
    for label, ayes, contents in (("tie", 16, 7), ("veto", 17, 3), ("enact", 17, 4),
                                  ("retain", 17, 3), ("repeal", 17, 4)):
        event = event.replace(f"${label.upper()}$", controlled(label, ayes, contents))
    return event


def check(markers, errors="", *, without_silk=False):
    issues = []
    expected = ["silk off" if without_silk else "silk on", "gates", "blocked", "hook available",
                "hook spent", "paid once", "cap", "cooldown", "order open", "order paid once",
                "new pledge", "handover", "END"]
    rolls = {"live": None, "repeat": None, "tie": (16, 0), "veto": (17, 3), "enact": (17, 4),
             "retain": (17, 3), "repeal": (17, 4)}
    observed = [s for s in markers if s.partition(" ")[0] not in rolls]
    if observed != expected:
        issues.append(f"Expected {expected}, saw {observed}")
    if re.search(r"w20c_(bill|statute|roads|order|whip|lobby|pledge|can_whip|can_lobby|house|parliament)|w20cbillprobe", errors):
        issues.append("CK3 logged a Westminster or bill probe error")
    live = None
    for label, supplied in rolls.items():
        rows = [s.split()[1:] for s in markers if s.startswith(label + " ")]
        if (len(rows) != 42 or any(len(r) != 2 or r[0] != f"{n:02}" or r[1] not in ("0", "1", "2")
                                   for n, r in enumerate(rows[:40], 1))):
            issues.append(f"{label} incomplete or invalid roll")
            continue
        votes = "".join(r[1] for r in rows[:40])
        if label == "live":
            live = votes
        if label == "repeat" and votes != live:
            issues.append("Repeated bill changed the roll")
        ayes = votes[:32].count("1")
        contents = votes[33:].count("1")
        if "0" in votes[:32] or votes[0] != "1" or votes[32] != ("2" if ayes == 16 else "0"):
            issues.append(f"{label} incorrect MP, premier or Speaker vote")
        if votes[33:].count("0") != (7 if ayes < 17 else 0):
            issues.append(f"{label} peers called at wrong time")
        if supplied is None:
            if any(votes[n-1] != "1" for n in (3, 22, 23, 30)):
                issues.append(f"{label} broken pledge")
        elif (ayes, contents) != supplied:
            issues.append(f"{label} controlled division changed")
        passed = ayes >= 17 and contents >= 4
        repeal = label in ("retain", "repeal")
        totals = [ayes, votes[:33].count("2"), contents, votes[33:].count("2"), int(passed), int(repeal)]
        if rows[40:] != [["totals", *map(str, totals)], ["act", str(int(repeal != passed))]]:
            issues.append(f"{label} expected totals {totals} and act {repeal != passed}, saw {rows[40:]}")
    return issues


def run(game, without_silk=False):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, without_silk=without_silk, diagnostics=False)
    print(profile, flush=True)
    folder = continuity.isolate_scenarios(profile, release)
    (folder / "common/on_action/zz_w20c_probe.txt").write_bytes(ACTION.encode("utf-8-sig"))
    (folder / "events/w20c_bill_probe.txt").write_bytes(probe().encode("utf-8-sig"))
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_BILL END", player=premier.BALDWIN)

    def log(name):
        path = profile / "logs" / name
        return path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() else ""

    markers = re.findall(r": W20C_BILL (.+)", log("debug.log"))
    issues = ([stop] if stop else []) + check(markers, log("error.log"), without_silk=without_silk)
    report = dict(release=release, year=1929, without_silk=without_silk, bills=markers, issues=issues)
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print([s for s in markers if "totals" in s], issues, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), args.without_silk))))

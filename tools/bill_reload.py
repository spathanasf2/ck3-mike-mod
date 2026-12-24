"""Check pledges and all 40 ballots across CK3's campaign-start serialization."""
import argparse
import json
from pathlib import Path
import re

from . import bill_probe, continuity, government, playtest, premier
from .validate import SOURCE, version


def stage(profile, release, after, *, majority=False):
    mod = continuity.isolate_scenarios(profile, release)
    cast = """
        w20c_bill_vote_effect = yes
        title:e_britannia = {
            if = {
                limit = { has_variable = w20c_bill_closed var:w20c_bill_22 = 1
                    var:w20c_bill_30 = 1 NOT = { has_variable = w20c_pledge_count } }
                debug_log = "W20C_SAVE vote"
            }
        }
        if = { limit = { w20c_order_open_trigger = yes } w20c_roads_order_effect = yes }
    """
    # A separate test can commit enough family titles for a guaranteed Act.
    # No production thresholds or bill effects are changed.
    seats = government.titles()
    declarations = ""
    if majority:
        declarations = "title:e_britannia = {\n" + "\n".join(
            f"add_to_variable_list = {{ name = w20c_declared_ayes target = title:{seat} }}"
            for seat in seats[1:17] + seats[33:37]) + "\n}"
    pledges = """
        if = {
            limit = {
                w20c_bill_open_trigger = yes
                title:e_britannia = {
                    var:w20c_pledge_22 = 1 var:w20c_pledge_30 = 2
                    var:w20c_paid_count = 1 var:w20c_pledge_count = 2
                    NOT = { has_variable = w20c_bill_01 }
                }
                NOT = { has_hook = character:1300000240 }
            }
            debug_log = "W20C_SAVE pledged"
        }
    """
    snapshot = """
        title:e_britannia = {
            $DUMP$
            if = {
                limit = { has_variable = w20c_bill_closed
                    OR = {
                        AND = { var:w20c_bill_passed = 1 has_variable = w20c_roads_act
                            has_variable = w20c_order_closed
                            title:c_middlesex = { has_county_modifier = w20c_roads_modifier } }
                        AND = { var:w20c_bill_passed = 0
                            NOT = { OR = { has_variable = w20c_roads_act has_variable = w20c_order_closed } } }
                    }
                }
                debug_log = "W20C_SAVE outcome"
            }
        }
    """.replace("$DUMP$", bill_probe.dump("record"))
    action = """on_game_start = { on_actions = { w20c_save_setup } }
w20c_save_setup = {
    effect = {
        title:e_britannia.holder = { add_gold = 100 }
        character:1300000373 = {
            if = { limit = { prestige >= 30 } debug_log = "W20C_BUDGET ready" }
            else = { debug_log = "W20C_BUDGET short" }
            add_prestige = 100
            w20c_lobby_effect = { MEMBER = 1300000358 SEAT = 22 }
            add_hook = { type = favor_hook target = character:1300000240 }
            w20c_whip_effect = { MEMBER = 1300000240 SEAT = 30 }
            $SETUP$
            trigger_event = { id = w20csave.1 days = 1 }
            debug_log = "W20C_SAVE ready"
        }
    }
}
""".replace("$SETUP$", declarations + pledges + (cast + snapshot if after else ""))
    event = """namespace = w20csave
w20csave.1 = {
    type = character_event
    hidden = yes
    immediate = {
        if = { limit = { is_ai = no w20c_parliament_premier_trigger = yes }
            debug_log = "W20C_SAVE Baldwin" }
        $RESUME$
        # Force a loss of supply in this copy only, then settle the challenge.
        w20c_parliament_vote_effect = { GRANT = 75 RESISTANCE = 98 }
        if = {
            limit = {
                w20c_parliament_challenge_trigger = yes w20c_order_open_trigger = no
                title:e_britannia = { var:w20c_supply_passed = 0 has_variable = w20c_supply_closed }
            }
            debug_log = "W20C_SAVE challenged"
        }
        w20c_parliament_challenge_effect = yes
        if = {
            limit = { is_ai = no title:e_britannia = {
                has_variable = w20c_confidence_result has_variable = w20c_motion_01
                has_variable = w20c_bill_closed has_variable = w20c_supply_closed
                NOT = { has_variable = w20c_confidence_pending }
            } }
            debug_log = "W20C_SAVE confidence"
        }
        $FINAL$
        debug_log = "W20C_SAVE END"
    }
}
""".replace("$RESUME$", ("" if after else pledges + cast) + snapshot).replace("$FINAL$", snapshot)
    (mod / "common/on_action/zz_w20c_probe.txt").write_bytes(action.encode("utf-8-sig"))
    (mod / "events/w20c_reload.txt").write_bytes(event.encode("utf-8-sig"))


def check(debug, errors, after):
    before = ["pledged"] + (["vote", "outcome"] if after else [])
    resumed = [] if after else ["pledged", "vote"]
    expected = before + ["ready", "Baldwin"] + resumed + ["outcome", "challenged", "confidence", "outcome", "END"]
    markers = re.findall(r": W20C_SAVE (.+)", debug)
    issues = [] if markers == expected else [f"Unexpected milestones {markers}"]
    sequence = ["W20C_SAVE ready", "Savegame time", "Setting idler 'Load Save'",
                "CGameState::InitPostRead", "Setting idler 'In Game'", "W20C_SAVE Baldwin"]
    cursor = -1
    for key in sequence:
        cursor = debug.find(key, cursor + 1)
        if cursor < 0:
            issues.append("Reload sequence missing " + key)
            break
    records = re.findall(r": W20C_BILL record (.+)", debug)
    first = records[:42]
    if (len(first) != 42 or records != first * (3 if after else 2)
            or [v.split()[0] for v in first] != [f"{n:02}" for n in range(1, 41)] + ["totals", "act"]
            or first[21] != "22 1" or first[29] != "30 1"):
        issues.append("Bill record incomplete, changed or missing a pledged Aye")
    if re.search(r"w20c_(?:bill|reload|statute|order|whip|laws|lobby|roads|house|parliament)|w20csave\.", errors):
        issues.append("Westminster error in CK3 log")
    return markers, first, issues


def run(game, after, *, majority=False):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, diagnostics=False)
    print(profile, flush=True)
    stage(profile, release, after, majority=majority)
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_SAVE END", player=premier.BALDWIN)

    def log(name):
        path = profile / "logs" / name
        return path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""
    milestones, record, issues = check(log("debug.log"), log("error.log"), after)
    if majority and (not record or record[-1] != "act 1"):
        issues.append("The prepared majority failed to pass the Act and fund Middlesex")
    if stop:
        issues.append(stop)
    report = dict(release=release, year=1929, after_vote=after, majority=majority, milestones=milestones,
                  record=record, issues=issues)
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(milestones, record[-2:], issues, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--after-vote", action="store_true")
    parser.add_argument("--majority", action="store_true", help="Commit a test majority in each House")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), args.after_vote, majority=args.majority))))

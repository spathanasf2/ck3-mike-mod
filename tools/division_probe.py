"""Reconcile every named Westminster ballot with the game's own totals."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from . import continuity, playtest, premier
from .validate import SOURCE, version


def dump(kind):
    motion = kind == "motion"
    title = "GetTitleByKey('e_britannia').MakeScope"

    def value(key):
        return f"[{title}.Var('w20c_{key}').GetValue|0]"

    result = []
    for n in range(1, 34 if motion else 41):
        key = f"{'motion' if motion else 'vote'}_{n:02}"
        result.append(f"""if = {{
            limit = {{ has_variable = w20c_{key} }}
            debug_log = "W20C_ROLL {kind} {n:02} {value(key)}"
        }}""")
    fields = (["confidence_ayes", "confidence_noes"] if motion else
              ["ayes", "noes", "contents", "not_contents", "government_ayes", "opposition_ayes", "other_ayes"])
    counts = " ".join(map(value, fields))
    result.append(f'debug_log = "W20C_ROLL {kind} totals {counts}"')
    return "\n".join(result)


def probe():
    # Standalone diagnostic only. A second request in the same year and a
    # deliberately severe resistance penalty exercise uncalled peers.
    return """
on_game_start_after_lobby = { on_actions = { w20c_verify_roll } }
w20c_verify_roll = {
    effect = {
        character:1300000373 = {
            w20c_parliament_vote_effect = { GRANT = 25 RESISTANCE = 0 }
            title:e_britannia = {
                $ORDINARY$
                remove_variable = w20c_supply_closed
                remove_variable = w20c_confidence_pending
            }
            w20c_parliament_step_down_effect = yes
        }
        character:1300000339 = {
            if = {
                limit = { w20c_parliament_premier_trigger = yes }
                debug_log = "W20C_ROLL successor"
            }
            w20c_parliament_vote_effect = { GRANT = 75 RESISTANCE = 98 }
            title:e_britannia = {
                $EXPANDED$
            }
            w20c_parliament_challenge_effect = yes
            title:e_britannia = {
                $MOTION$
                set_variable = { name = w20c_confidence_pending value = 1 }
            }
        }
        title:e_britannia.holder = { w20c_parliament_resignation_effect = yes }
        title:e_britannia = {
            if = {
                limit = { has_variable = w20c_vote_01 has_variable = w20c_supply_closed
                    NOT = { OR = { $CLEARED$ } }
                }
                debug_log = "W20C_ROLL cleared motion only"
            }
        }
        debug_log = "W20C_ROLL END"
    }
}
""".replace("$ORDINARY$", dump("ordinary")).replace("$EXPANDED$", dump("expanded")).replace(
        "$MOTION$", dump("motion")).replace("$CLEARED$", " ".join(
            f"has_variable = w20c_motion_{n:02}" for n in range(1, 34)))


def check(markers):
    issues = []
    for expected in ["successor", "cleared motion only", "END"]:
        if markers.count(expected) != 1:
            issues.append("Missing " + expected)
    for kind, count, fixed, code in (("ordinary", 40, 1, "1"), ("expanded", 40, 2, "1"), ("motion", 33, 2, "2")):
        rows = [s.split()[1:] for s in markers if s.startswith(kind + " ")]
        if (len(rows) != count + 1 or rows[-1][0] != "totals" or
                any(len(r) != 2 or r[0] != f"{n:02}" or r[1] not in {"0", "1", "2"}
                    for n, r in enumerate(rows[:-1], 1))):
            issues.append(f"{kind} has an incomplete or invalid roll")
            continue
        ballots = "".join(r[1] for r in rows[:-1])
        if "0" in ballots[:32] or ballots[fixed-1] != code:
            issues.append(f"{kind} ordinary MP or fixed premier vote incorrect")
        if ballots[32] != ("2" if ballots[:32].count("1") == 16 else "0"):
            issues.append(f"{kind} incorrect casting vote")
        observed = [ballots[:33].count("1"), ballots[:33].count("2")]
        if kind != "motion":
            peers = Counter(ballots[33:])
            if peers["0"] != (7 if observed[0] < 17 else 0):
                issues.append(f"{kind} peers called at wrong time")
            if kind == "expanded" and peers["0"] != 7:
                issues.append("Expected a failed stress bill")
            observed += [peers["1"], peers["2"], ballots[:21].count("1"), ballots[21:29].count("1"),
                         ballots[29:32].count("1")]
        if list(map(str, observed)) != rows[-1][1:]:
            issues.append(f"{kind} roll {observed} disagrees with {rows[-1]}")
    return issues


def run(game, without_silk=False):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, without_silk=without_silk, diagnostics=False)
    print(profile, flush=True)
    folder = continuity.isolate_scenarios(profile, release)
    (folder / "common/on_action/zz_w20c_roll_probe.txt").write_bytes(probe().encode("utf-8-sig"))
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_ROLL END", player=premier.BALDWIN)
    debug = (profile / "logs/debug.log").read_text(encoding="utf-8-sig", errors="replace")
    markers = re.findall(r": W20C_ROLL (.+)", debug)
    issues = ([stop] if stop else []) + check(markers)
    report = dict(release=release, year=1929, without_silk=without_silk, rolls=markers, issues=issues)
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print([s for s in markers if "totals" in s], issues)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), args.without_silk))))

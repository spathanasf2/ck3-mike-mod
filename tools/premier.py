"""Exercise Baldwin's 1929 ministry and retention of player control on Windows."""
import argparse
import json
from pathlib import Path
import re

from .continuity import isolate_scenarios, run_calendar
from .playtest import prepare
from .script import read
from .validate import ROOT, SOURCE, version

BALDWIN = "c_nf_w20c_1929_173"
BOOKMARK = "1929_westminster"


def stage(profile, release, *, confidence=False):
    mod = isolate_scenarios(profile, release)
    flag = "add_character_flag = w20c_test_confidence" if confidence else ""
    action = f"""on_game_start = {{ on_actions = {{ w20c_test_baldwin }} }}
w20c_test_baldwin = {{
    effect = {{
        character:1300000373 = {{
            {flag}
            trigger_event = {{ id = w20cpremier.1 days = 1 }}
        }}
        debug_log = "W20C_PM scheduled"
    }}
}}
"""
    (mod / "common/on_action/zz_w20c_premier_probe.txt").write_bytes(action.encode("utf-8-sig"))
    event = "w20c_premier_events.txt"
    (mod / "events" / event).write_bytes(read(ROOT / "tools/probe" / event).encode("utf-8-sig"))


def check(debug, errors, *, confidence=False, without_silk=False):
    expected = [
        "scheduled", "date 2 January, 1929", "silk off" if without_silk else "silk on",
        "Baldwin in office",
        *(["Crown settled bill", "contested", "lost confidence"] if confidence else ["resigned before supply"]),
        "still Baldwin", "next 3 January, 1929", "office only", "switched to Chamberlain",
        "deadline held" if confidence else "successor proposed", "switched back", "END",
    ]
    markers = re.findall(r": W20C_PM ([^\r\n]+)", debug)
    issues = []
    if [m for m in markers if m != "domicile"] != expected:
        issues.append(f"Unexpected premier sequence. Expected {expected}, observed {markers}")
    positions = [debug.find(key) for key in ("W20C_PM scheduled", "Savegame time",
                 "Setting idler 'Load Save'", "CGameState::InitPostRead",
                 "Setting idler 'In Game'", "W20C_PM date")]
    if min(positions) < 0 or sorted(positions) != positions or "file: tests/" in debug:
        issues.append("Missing clean internal reload before the handover")
    if re.search(r"w20c_parliament|w20c_premier_events|w20cpremier\.|w20c_test_baldwin", errors):
        issues.append("CK3 logged a Westminster or premier probe error")
    return issues


def run(game, *, confidence=False, without_silk=False):
    release = version(SOURCE / "mod")
    profile = prepare(game, 1929, release, without_silk=without_silk, diagnostics=False)
    print(profile, flush=True)
    stage(profile, release, confidence=confidence)
    stop = run_calendar(game, profile, BOOKMARK, b"W20C_PM END", player=BALDWIN)
    logs = profile / "logs"

    def log(name):
        p = logs / name
        return p.read_text(encoding="utf-8-sig", errors="replace") if p.is_file() else ""

    debug = log("debug.log")
    issues = check(debug, log("error.log"), confidence=confidence, without_silk=without_silk)
    if stop:
        issues.insert(0, stop)
    report = dict(release=release, year=1929, player=BALDWIN, confidence=confidence,
                  without_silk=without_silk, premier=re.findall(r": W20C_PM (.+)", debug), issues=issues)
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report["premier"], issues, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--confidence", action="store_true", help="Use a controlled loss instead of resigning")
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), confidence=args.confidence,
                                  without_silk=args.without_silk))))

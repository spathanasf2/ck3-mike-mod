"""Check the internal CK3 reload, first day and next supply vote on Windows."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time

from .playtest import analyze, prepare
from .script import read
from .validate import ROOT, SOURCE, version


def stage(profile, release):
    folder = profile / f"mod/20th_Century_Wars_{release}"
    # Some CLI configurations load built-in scripted scenarios, including tests
    # that kill historical characters. Keep them out of this campaign.
    for descriptor in (folder.parent / (folder.name + ".mod"),
                       folder / "descriptor.mod"):
        with descriptor.open("ab") as f:
            f.write(b'\nreplace_path="tests"\n')
    tests = folder / "tests"
    tests.mkdir()
    (tests / "w20c.txt").write_bytes("# This profile uses its own dated events.\n".encode("utf-8-sig"))
    probes = ROOT / "tools/probe"
    with (folder / "common/on_action/zz_w20c_probe.txt").open("ab") as f:
        f.write(("\n" + read(probes / "zz_w20c_continuity.txt")).encode("utf-8"))
    events = "w20c_continuity_events.txt"
    (folder / "events" / events).write_bytes(read(probes / events).encode("utf-8-sig"))


def check(debug, year, *, first_day=False):
    markers = ["W20C_CONTINUITY recorded", "Savegame time", "Setting idler 'Load Save'",
               "CGameState::InitPostRead", "Setting idler 'In Game'", "W20C_CONTINUITY lobby",
               f"W20C_CONTINUITY date 2 January, {year}",
               "W20C_CONTINUITY crown", "W20C_CONTINUITY division",
               "W20C_CONTINUITY destinations", "W20C_CONTINUITY first day"]
    if not first_day:
        markers += [
               f"W20C_CONTINUITY before 31 December, {year}", "W20C_CONTINUITY still closed",
               f"W20C_CONTINUITY anniversary 1 January, {year + 1}", "W20C_CONTINUITY reopened",
               "W20C_CONTINUITY voted again", f"W20C_CONTINUITY after 2 January, {year + 1}",
               "W20C_CONTINUITY new record", "W20C_CONTINUITY END"]
    start = 0
    if "file: tests/" in debug:
        return ["Unexpected scripted scenario ran during the calendar check"]
    for marker in markers:
        pos = debug.find(marker, start)
        if pos < 0:
            return [f"Continuity missing or out of order: {marker}"]
        start = pos + len(marker)
    return []


def run(game, year, *, first_day=False, without_silk=False, disable_ai=False, seed=12345):
    release = version(SOURCE / "mod")
    profile = prepare(game, year, release, without_silk=without_silk)
    print(profile, flush=True)
    stage(profile, release)
    exe = game.parent / "binaries/ck3.exe"
    key = "1901_europe_07" if year == 1901 else "1929_europe_04"
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    log = profile / "logs/debug.log"
    args = [str(exe), f"-userdir={profile}", "-nographics", "-skip", "-debug_mode",
            "-suppress_error_log", f"-random_seed={seed}", "-gdpr-compliant",
            "-play=e_britannia", "-save_every=1", f"-bookmark=bm_w20c_{key}"]
    if disable_ai:
        args.append("-disable_ai")
    stop = None
    done = b"W20C_CONTINUITY first day" if first_day else b"W20C_CONTINUITY END"
    with subprocess.Popen(args, cwd=exe.parent, startupinfo=startup,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        deadline = time.monotonic() + 300
        try:
            offset = 0
            while proc.poll() is None:
                if time.monotonic() > deadline:
                    stop = "Calendar check exceeded five minutes"
                    break
                if log.exists():
                    if time.time() - log.stat().st_mtime > 55:
                        stop = "No CK3 log progress for 55 seconds"
                        break
                    with log.open("rb") as stream:
                        stream.seek(offset)
                        if done in stream.read():
                            break
                        offset = max(0, stream.tell() - 64)
                time.sleep(1)
        finally:
            # Only stop the child started by this test.
            if proc.poll() is None:
                proc.terminate()
    issues = analyze(profile, year, release)
    debug = log.read_text(encoding="utf-8-sig", errors="replace")
    issues.extend(check(debug, year, first_day=first_day))
    if stop:
        issues.append(stop)
    report = profile / "result.json"
    data = json.loads(read(report))
    data.update(continuity=re.findall(r": W20C_CONTINUITY (.+)", debug), issues=issues,
                ai=not disable_ai, seed=seed, first_day_only=first_day,
                months=re.findall(r"\[gamestate.cpp:1559\]: (.+)", debug))
    report.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(data["continuity"], issues, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=(1901, 1929))
    parser.add_argument("--first-day", action="store_true", help="Stop at 2 January instead of testing the anniversary")
    parser.add_argument("--without-silk", action="store_true")
    parser.add_argument("--disable-ai", action="store_true")
    parser.add_argument("--seed", type=int, default=12345)
    args = parser.parse_args()
    issues = []
    for year in [args.year] if args.year else (1901, 1929):
        issues.extend(run(args.game.resolve(), year, first_day=args.first_day, without_silk=args.without_silk,
                          disable_ai=args.disable_ai, seed=args.seed))
    raise SystemExit(int(bool(issues)))

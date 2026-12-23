"""Run headless start checks on an isolated copy of a locally built archive."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from . import realm_check
from .script import read
from .validate import ROOT, SOURCE, version


def prepare(game, year, release):
    workspace = ROOT / "build"
    workspace.mkdir(exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix=f"v{release}-{year}-", dir=workspace))
    archive = ROOT / "releases" / f"20th_Century_Wars_v{release}.zip"
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if name.startswith("mod/"):
                bundle.extract(name, profile)
    folder = f"mod/20th_Century_Wars_{release}"
    settings = {"disabled_dlcs": [], "enabled_mods": [folder + ".mod"]}
    (profile / "dlc_load.json").write_text(json.dumps(settings), encoding="utf-8")
    probe = ROOT / "tools/probe/zz_w20c_probe.txt"
    action = profile / folder / "common/on_action" / probe.name
    action.parent.mkdir(exist_ok=True)
    action.write_bytes((read(probe) + realm_check.generate(game, year)).encode("utf-8-sig"))
    return profile


def analyze(profile, year, release):
    logs = profile / "logs"
    debug = (logs / "debug.log").read_text(encoding="utf-8-sig", errors="replace")
    errors = (logs / "error.log").read_text(encoding="utf-8-sig", errors="replace")
    probes = re.findall(r": W20C_PROBE (.+)", debug)
    counties = re.findall(r": W20C_COUNTY (\S+) (\w+)", debug)
    distribution = Counter(v for _, v in counties)
    issues = []
    expected_heir = "heir Albert_Edward" if year == 1901 else "heir Edward"
    for expected in [f"date {year}", "crown Victoria" if year == 1901 else "crown George",
                     "empire primary_independent", "capital London", "London crown_domain",
                     expected_heir, "player_heir matches", "government feudal",
                     "c_faereyar Danish_domain", "c_shetland indirect_via_d_northern_isles",
                     "c_suffolk direct" if year == 1901 else "c_suffolk indirect_via_d_norfolk"]:
        if expected not in probes:
            issues.append("Missing " + expected)
    if "Completed generating game state from bookmark task" not in debug:
        issues.append("History setup incomplete")
    if f"20th_Century_Wars_{release}.mod|Enabled" not in debug:
        issues.append("Expected mod was not enabled")
    if len(counties) != 95 or len(dict(counties)) != 95:
        issues.append("Expected exactly 95 county observations")
    for county, status in counties:
        if status not in {"domain", "direct", "indirect"}:
            issues.append(county + " " + status)
    categories = Counter(re.findall(r"\[([\w_.]+\.cpp:\d+)\]", errors))
    report = {"release": release, "year": year, "probes": probes,
              "expected_primary_heir_observed": expected_heir in probes,
              "distribution": dict(distribution), "issues": issues,
              "engine_messages_by_source": dict(categories.most_common()),
              "counties": dict(sorted(counties))}
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(profile, probes, distribution, "Issues:", issues, sep="\n", flush=True)
    return issues


def run(game, year, release):
    profile = prepare(game, year, release)
    exe = game.parent / "binaries/ck3.exe"
    key = "1901_europe_07" if year == 1901 else "1929_europe_04"
    print(f"Checking {year} in {profile}", flush=True)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    subprocess.run([str(exe), f"-userdir={profile}", "-nographics", "-skip", "-debug_mode",
                    "-shutdown_after_history", "-suppress_error_log", "-disable_ai",
                    "-random_seed=12345", "-gdpr-compliant", "-play=e_britannia",
                    f"-bookmark=bm_w20c_{key}"], cwd=exe.parent, startupinfo=startup,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=420, check=True)
    return analyze(profile, year, release)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=(1901, 1929))
    args = parser.parse_args()
    release = version(SOURCE / "mod")
    failures = []
    for year in ([args.year] if args.year else (1901, 1929)):
        failures.extend(run(args.game.resolve(), year, release))
    raise SystemExit(int(bool(failures)))

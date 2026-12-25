"""Run headless start checks on an isolated copy of a locally built archive."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from . import parliament_probe, realm_check, royal_probe, royal_tour_probe, switch_check
from .script import read
from .realms import table
from .validate import HUMAN, ROOT, SOURCE, version


def realm_seats(year):
    """Where every ruler above a count sits: heads of state, then governors of provinces."""
    seats = {}
    for name in ("RealmSeats.csv", "ProvinceSeats.csv"):
        with (HUMAN / name).open(encoding="utf-8-sig", newline="") as f:
            seats.update({r["title"]: r[f"county_{year}"] for r in csv.DictReader(f) if r[f"county_{year}"]})
    return seats


def stage_bookmark(profile, name, data):
    """Share immutable texture bytes only among disposable CK3 checks."""
    target = profile / name
    if not target.resolve().is_relative_to(profile.resolve()):
        raise ValueError("Unsafe bookmark archive path")
    target.parent.mkdir(parents=True, exist_ok=True)
    pool = profile.parent / "probe-textures"
    pool.mkdir(exist_ok=True)
    if pool.resolve().parent != profile.parent.resolve():
        raise ValueError("Unexpected probe cache path")
    cached = pool / (hashlib.sha256(data).hexdigest() + ".dds")
    try:
        with cached.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        # An unfinished write, a modified texture or a link must not leak
        # into other runs. Use a private copy from the release instead.
        if cached.is_symlink() or cached.read_bytes() != data:
            target.write_bytes(data)
            return
    try:
        target.hardlink_to(cached)
    except OSError:  # Filesystem has no hardlink support.
        target.write_bytes(data)


def prepare(game, year, release, succession=False, without_silk=False, *, diagnostics=True):
    workspace = ROOT / "build"
    workspace.mkdir(exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix=f"v{release}-{year}-", dir=workspace))
    archive = ROOT / "releases" / f"20th_Century_Wars_v{release}.zip"
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if not name.startswith("mod/"):
                continue
            if name.startswith(f"mod/20th_Century_Wars_{release}/gfx/interface/bookmarks/") and name.endswith(".dds"):
                stage_bookmark(profile, name, bundle.read(name))
            else:
                bundle.extract(name, profile)
    folder = f"mod/20th_Century_Wars_{release}"
    settings = {"disabled_dlcs": [], "enabled_mods": [folder + ".mod"]}
    if without_silk:
        settings["disabled_dlcs"].append("dlc/dlc031_ep5/dlc031.dlc")
    (profile / "dlc_load.json").write_text(json.dumps(settings), encoding="utf-8")
    if not diagnostics:
        return profile
    probe = ROOT / "tools/probe/zz_w20c_probe.txt"
    action = profile / folder / "common/on_action" / probe.name
    action.parent.mkdir(exist_ok=True)
    extra = read(probe.with_name("zz_w20c_succession_probe.txt")) if succession else ""
    action.write_bytes((read(probe) + realm_check.generate(game, year)
                        + "\n" + read(probe.with_name("zz_w20c_britain_probe.txt"))
                        + switch_check.generate(profile / folder, year, realm_seats(year))
                        + royal_probe.generate(profile / folder, year)
                        + "\n" + read(probe.with_name("zz_w20c_parliament_probe.txt"))
                        + "\n" + read(probe.with_name("zz_w20c_royal_tour_probe.txt"))
                        + "\n" + extra).encode("utf-8-sig"))
    return profile


def analyze(profile, year, release, succession=False):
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
                     expected_heir, "player_heir matches", "government feudal" if year == 1901 else "government constitutional",
                     "c_faereyar Danish_vassal", "c_shetland indirect_via_d_northern_isles",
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
    with (HUMAN / "CountyChecks.csv").open(encoding="utf-8-sig", newline="") as f:
        expected_counties = {r["county"]: r[f"{year}_01_01_holder_relationship_to_crown"]
                             for r in csv.DictReader(f)}
    observed = dict(counties)
    for county, status in sorted(expected_counties.items()):
        if observed.get(county) != status:
            issues.append(f"{county} expected {status}, found {observed.get(county)}")
    if len(expected_counties) != 95:
        issues.append("CountyChecks.csv must have 95 distinct counties")
    categories = Counter(re.findall(r"\[([\w_.]+\.cpp:\d+)\]", errors))
    for title in sorted(set(re.findall(r"primary title (\S+) has no capital", errors))):
        issues.append(f"{title} has no capital")
    for barony in sorted(set(re.findall(r"holds '([^']+)' after history, but has higher titles", errors))):
        issues.append(f"{barony} holder lacks its county")
    switches = switch_check.parse(debug)
    mod = profile / f"mod/20th_Century_Wars_{release}"
    rulers = switch_check.targets(mod, year)
    seats = realm_seats(year)
    # Tibet had an emperor above it in 1901, although CK3 gives it imperial rank.
    vassals = {r["title"] for r in table("states.csv") if r["overlord"] and r["year"] in ("both", str(year))}
    for key in rulers:
        required = {"matched", "alive", "ruler", "landed", "county", "capital", "own_capital", "playable"}
        if key in seats:
            required.add("seat")
        if key.startswith(("e_", "h_")) and key not in vassals:
            required.add("independent")
        missing = required - switches.get(key, set())
        if missing:
            issues.append(f"{key} missing {sorted(missing)}")
    issues.extend(royal_probe.check(mod, year, debug))
    issues.extend(parliament_probe.check(year, debug))
    issues.extend(royal_tour_probe.check(year, debug))
    britain = re.findall(r": W20C_BRITAIN (.+)", debug)
    if year == 1901 and "no Westminster bulletins or Assembly" not in britain:
        issues.append("Missing 1901 exclusion check for the Westminster bulletins and Assembly")
    issues.extend(realm_check.check_britain(year, britain))
    if json.loads(read(profile / "dlc_load.json"))["disabled_dlcs"] and "W20C_PARLIAMENT silk off" not in debug:
        issues.append("Expected Silk & Silver to be disabled in this test")
    transfer = re.findall(r": W20C_SUCCESSION (.+)", debug)
    if succession:
        for expected in ("BEGIN", "monarch died", "heir inherited", "independent playable",
                         "London retained", "parliament retained", "ministry retained", "tour retained", "END"):
            if expected not in transfer:
                issues.append("Succession missing " + expected)
    report = {"release": release, "year": year, "probes": probes,
              "succession": transfer, "distinct_rulers": len(set(rulers.values())),
              "parliament": re.findall(r": W20C_PARLIAMENT (.+)", debug),
              "tour": re.findall(r": W20C_TOUR (.+)", debug),
              "britain": britain,
              "royal_checks": debug.count("W20C_ROYAL "),
              "rulers": {key: sorted(flags) for key, flags in switches.items()},
              "expected_primary_heir_observed": expected_heir in probes,
              "distribution": dict(distribution), "issues": issues,
              "engine_messages_by_source": dict(categories.most_common()),
              "counties": dict(sorted(counties))}
    (profile / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(profile, probes, distribution, f"Issues ({len(issues)})", issues[:10], sep="\n", flush=True)
    return issues


def run(game, year, release, succession=False, without_silk=False):
    profile = prepare(game, year, release, succession, without_silk)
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
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=420, check=True,
                   creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    return analyze(profile, year, release, succession)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=(1901, 1929))
    parser.add_argument("--succession", action="store_true",
                        help="Simulate royal succession after the regular checks in the disposable copy")
    parser.add_argument("--without-silk", action="store_true",
                        help="Disable Silk & Silver in the disposable test profile only")
    args = parser.parse_args()
    release = version(SOURCE / "mod")
    failures = []
    for year in ([args.year] if args.year else (1901, 1929)):
        failures.extend(run(args.game.resolve(), year, release, args.succession, args.without_silk))
    raise SystemExit(int(bool(failures)))

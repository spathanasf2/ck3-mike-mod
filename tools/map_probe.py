"""Ask a running CK3 who holds every county, and what its de jure liege is.

Each start loads once in a disposable copy. Nothing here touches a player's game.
"""
import argparse
from pathlib import Path
import re

from . import continuity
from .map_check import history
from .realms import STATELESS, YEARS, build, table

SEEN = [("Constantinople", "c_byzantion", 1901), ("Danzig", "c_danzig", 1929)]


def script(titles, year):
    """One line for every county whose ruler or de jure liege differs from the plan."""
    states = {r["owner"]: r for r in table("states.csv") if r["year"] in ("both", str(year))}
    lines = []
    plan = build()[1][year]
    for r in table("counties.csv"):
        c, owner = r["county"], r[f"owner_{year}"]
        if owner in STATELESS:
            test = f"title:{c}.holder = {{ is_independent_ruler = yes }}"
        else:
            state = states[owner]
            while state["overlord"]:
                state = states[state["overlord"]]
            # A crown shared by two states has one wearer, so compare people.
            test = f"title:{c}.holder.top_liege = title:{state['title']}.holder"
        lines.append(f'if = {{ limit = {{ NOT = {{ {test} }} }} debug_log = "W20C_MAP ruler {c}" }}')
        lord = titles[c][year]["de_jure_liege"]
        if lord != "0" and c not in plan.frozen:
            lines.append(f'if = {{ limit = {{ NOT = {{ title:{c}.de_jure_liege = title:{lord} }} }} debug_log = "W20C_MAP dejure {c}" }}')
    for t, dated in titles.items():
        lord = dated[year]["de_jure_liege"]
        if t[0] in "dke" and t not in plan.frozen and lord != "0" and dated[year]["holder"] != "0":
            lines.append(f'if = {{ limit = {{ NOT = {{ title:{t}.de_jure_liege = title:{lord} }} }} debug_log = "W20C_MAP dejure {t}" }}')
    for owner, r in states.items():
        lines.append(f"title:{r['title']}.holder = {{ if = {{ limit = {{ vassal_count > vassal_limit }} "
                     f'debug_log = "W20C_MAP limit {owner}" }} '
                     f'if = {{ limit = {{ NOT = {{ is_playable_character = yes }} }} debug_log = "W20C_MAP unplayable {owner}" }} }}')
    lines.append("w20c_clear_old_claims_effect = yes set_global_variable = { name = w20c_claims value = 0 } every_living_character = { limit = { any_claim = { count >= 1 } } "
                 "change_global_variable = { name = w20c_claims add = 1 } } "
                 "debug_log = \"W20C_MAP claims [GetGlobalVariable('w20c_claims').GetValue]\"")
    for owner in ("GBR", "CHN", "RUS"):
        lines.append(f"title:{states[owner]['title']}.holder = {{ set_global_variable = {{ name = w20c_v value = vassal_count }} "
                     "set_global_variable = { name = w20c_l value = vassal_limit } } "
                     f"debug_log = \"W20C_MAP size {owner} [GetGlobalVariable('w20c_v').GetValue] of [GetGlobalVariable('w20c_l').GetValue]\"")
    for label, c, y in SEEN:
        if y == year:
            lines.append(f"debug_log = \"W20C_MAPNAME {label} [GetTitleByKey('{c}').GetNameNoTooltip]\"")
    body = "\n\t".join(lines)
    return ("on_game_start = { on_actions = { w20c_map_probe } }\n"
            f"w20c_map_probe = {{ effect = {{\n\t{body}\n\tdebug_log = \"W20C_MAP END\"\n}} }}\n")


def run(game, year):
    text, profile_seen = script(history(), year), []
    original = continuity.run_calendar

    def calendar(game, profile, key, done, **options):
        profile_seen.append(profile)
        folder = next((profile / "mod").glob("20th_Century_Wars_*/common"))
        (folder / "on_action/zz_w20c_map_probe.txt").write_bytes(("\ufeff" + text).encode())
        return original(game, profile, key, b"W20C_MAP END", **options)

    continuity.run_calendar = calendar
    try:
        continuity.run(game, year, first_day=True, disable_ai=True)
    finally:
        continuity.run_calendar = original
    log = (profile_seen[0] / "logs/debug.log").read_text(encoding="utf-8-sig", errors="replace")
    found = re.findall(r": W20C_MAP (.+)", log)
    issues = [line for line in found if line != "END" and not line.startswith(("limit", "size", "claims"))]
    if "END" not in found:
        issues.append("The map probe did not finish")
    for label, shown in re.findall(r"W20C_MAPNAME (\w+) (.+)", log):
        if label not in shown:
            issues.append(f"{label} shows as {shown}")
    print(f"MAP {year}", len(issues), "issues", issues[:60], "| over the vassal limit:", [x[6:] for x in found if x.startswith("limit")],
          "|", [x for x in found if x.startswith(("size", "claims"))])
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=YEARS, default=1929)
    options = parser.parse_args()
    raise SystemExit(bool(run(options.game, options.year)))

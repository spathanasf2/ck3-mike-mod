"""Observe the 1929 Assembly, Cabinet and royal succession in one disposable campaign."""
import argparse
from collections import Counter
from pathlib import Path
import json
import re

from . import continuity, playtest, premier, westminster
from .validate import SOURCE, version


def conditions(stage):
    changed = stage in ("handover", "heir")
    pm, health = ("1300000339","1300000373") if changed else ("1300000373","1300000339")
    result = {
        "crown": "this = character:" + ("1300000560" if stage == "heir" else "1300000259"),
        "pandemic": "has_global_variable = black_death_happened",
        "government": "has_government = w20c_constitutional_government",
        "capital": "is_independent_ruler = yes capital_province.barony = title:b_london",
        "law": "has_realm_law = w20c_houses_of_parliament",
        "threshold": "has_realm_law = w20c_parliamentary_majority",
        "authority": "has_realm_law = w20c_cabinet_authority",
        "oversight": "has_realm_law = w20c_ordinary_scrutiny",
        "diarchy": "has_diarchy_type = w20c_premiership",
        "minister": f"diarch ?= character:{pm}",
        "commons": "primary_title = { any_full_assembly_member = { count = 33 is_major_assembly_member = yes } }",
        "peers": "primary_title = { any_full_assembly_member = { count = 7 is_major_assembly_member = no } }",
        "crown_out": "is_assembly_member = no",
        "premier": f"character:{pm} = {{ w20c_parliament_premier_trigger = yes is_assembly_member = yes }}",
    }
    if stage != "heir":
        result["heir"] = "primary_heir = character:1300000560 player_heir = primary_heir"
    for key, person in [("w20c_councillor_prime_minister",pm),("w20c_councillor_health",health),
                        ("councillor_steward","1300000394"),("councillor_chancellor","1300019204"),
                        ("councillor_marshal","1300019210"),("councillor_spymaster","1300019207")]:
        result[key] = f"character:{person} = {{ is_councillor_of = title:e_britannia.holder has_council_position = {key} }}"
    return result


def snapshot(stage):
    parts = [f'debug_log = "W20C_STATE {stage} [GetCurrentDate.GetString]"']
    for key, condition in conditions(stage).items():
        parts.append(f'if = {{ limit = {{ {condition} }} debug_log = "W20C_OK {stage} {key}" }}')
    if stage == "opening":
        parts.append("diarch = { save_scope_as = proposer }")
    for row in westminster.seats():
        seat, member = row["seat"], row["character_id"]
        major = "yes" if int(seat) <= 33 else "no"
        if stage == "opening":
            for proposal in ("committee","treasury"):
                parts.append(f"""character:{member} ?= {{
                    if = {{ limit = {{ w20c_{proposal}_approval > 20 }} debug_log = "W20C_LEAN {proposal} for {seat}" }}
                    else_if = {{ limit = {{ w20c_{proposal}_approval < -20 }} debug_log = "W20C_LEAN {proposal} against {seat}" }}
                    else = {{ debug_log = "W20C_LEAN {proposal} undecided {seat}" }}
                }}""")
        parts.append(f"""character:{member} ?= {{
            if = {{ limit = {{ is_playable_character = yes is_house_head = yes
                any_held_title = {{ is_noble_family_title = yes }}
                w20c_elector_trigger = yes is_assembly_member = yes is_major_assembly_member = {major} }}
                debug_log = "W20C_SEAT {stage} {seat}" }}
        }}""")
    return "title:e_britannia.holder = {\n" + "\n".join(parts) + "\n}"


def stage_profile(folder):
    action = """on_game_start = { on_actions = { w20c_schedule_ministry_check } }
w20c_schedule_ministry_check = {
 effect = { character:1300000560 = { trigger_event = { id = w20ccheck.1 days = 2 } } }
}
"""
    events = """namespace = w20ccheck
w20ccheck.1 = {
 type = character_event
 hidden = yes
 immediate = {
  $opening$
  trigger_event = { id = w20ccheck.2 days = 38 }
 }
}
w20ccheck.2 = {
 type = character_event
 hidden = yes
 immediate = {
  $month$
  character:1300000373 = { w20c_parliament_step_down_effect = yes }
  $handover$
  title:e_britannia.holder = { death = { death_reason = death_natural_causes } }
  $heir$
  character:1300000339 = { death = { death_reason = death_natural_causes } }
  trigger_event = { id = w20ccheck.3 days = 3 }
 }
}
w20ccheck.3 = {
 type = character_event
 hidden = yes
 immediate = {
  if = {
   limit = {
    title:e_britannia.holder = {
     this = character:1300000560
     has_diarchy_type = w20c_premiership
     diarch ?= character:1300000373
    }
    character:1300000373 = {
     w20c_parliament_premier_trigger = yes
     has_council_position = w20c_councillor_prime_minister
    }
   }
   debug_log = "W20C_STATE vacancy filled"
  }
  debug_log = "W20C_STATE END"
 }
}
"""
    for key in ("opening","month","handover","heir"):
        events = events.replace("$"+key+"$",snapshot(key))
    (folder/"common/on_action/zz_w20c_probe.txt").write_bytes(action.encode("utf-8-sig"))
    (folder/"events/w20c_check.txt").write_bytes(events.encode("utf-8-sig"))


def check(log):
    issues = []
    if ": W20C_STATE vacancy filled" not in log:
        issues.append("The surviving candidate did not take office after the premier died")
    for stage in ("opening","month","handover","heir"):
        present = re.findall(f": W20C_OK {stage} (.+)",log)
        seats = re.findall(f": W20C_SEAT {stage} (.+)",log)
        missing = set(conditions(stage))-set(present)
        if missing:
            issues.append(f"{stage} failed {sorted(missing)}")
        if len(set(seats)) != 40 or len(seats) != 40:
            issues.append(f"{stage} missing seats {sorted({r['seat'] for r in westminster.seats()}-set(seats))}")
    for proposal in ("committee","treasury"):
        votes = re.findall(f": W20C_LEAN {proposal} (\\w+) (\\d+)", log)
        if (len(votes) != 40 or {v for v,_ in votes} != {"for", "against", "undecided"}
                or ("for", "01") not in votes):
            issues.append(f"Check opening {proposal} support in the log")
    return issues


def run(game, without_silk=False):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, without_silk=without_silk, diagnostics=False)
    print(profile, flush=True)
    stage_profile(continuity.isolate_scenarios(profile, release))
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_STATE END", disable_ai=True)
    debug = (profile/"logs/debug.log").read_text(encoding="utf-8-sig", errors="replace")
    issues = ([stop] if stop else []) + check(debug)
    errors = (profile/"logs/error.log").read_text(encoding="utf-8-sig", errors="replace")
    faults = re.findall(r"^.*(?:w20c_(?:minist|premier|constitut|cabinet|public_accounts|committee|treasury|councillor|elector|decree|period|london_relief|check\.txt|westminster_)|w20cministry\.).*$", errors, re.M)
    if faults:
        issues.append("CK3 logged government errors " + repr(faults[:3]))
    markers = re.findall(r": W20C_STATE (.+)", debug)
    counts = dict(Counter(re.findall(r": W20C_SEAT (\w+)", debug)))
    leans = dict(Counter(re.findall(r": W20C_LEAN (\w+ \w+)", debug)))
    report = dict(release=release, year=1929, without_silk=without_silk, ministry=markers,
                  seats=counts, leans=leans, issues=issues)
    (profile/"result.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(markers, counts, leans, issues)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--without-silk", action="store_true")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(),args.without_silk))))

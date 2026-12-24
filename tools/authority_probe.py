"""Compare proposed 1929 authority rules in disposable CK3 profiles only."""
import argparse
import json
from pathlib import Path
import re

from . import continuity, ministry_probe, playtest, premier
from .script import read
from .validate import SOURCE, version


CASES = ("release", "remove", "cabinet", "basic", "legacy")
GOV = "common/governments/w20c_constitution.txt"
LAWS = "common/laws/w20c_constitution.txt"
FLAGS = ("authority_level_0", "authority_level_1", "title_revocation_allowed",
         "vassal_retraction_allowed", "can_have_tributaries", "can_change_partition_succession_laws")
CHECKS = {
    **{flag: f"has_realm_law_flag = {flag}" for flag in FLAGS},
    "crown_law": "has_realm_law = crown_authority_1",
    "lowest": "realm_law_authority_level_0 = yes",
    "eligible_vassal": "any_vassal = { has_government = feudal_government realm_law_use_government_authority = yes }",
    "liberty": """any_vassal = {
        has_government = feudal_government
        realm_law_use_government_authority = yes
        has_valid_realm_laws_for_liberty_faction_trigger = { TARGET = title:e_britannia.holder }
    }""",
    "ireland": """title:k_ireland.holder = {
        liege = title:e_britannia.holder
        vassal_contract_obligation_level:feudal_government_taxes = 0
        vassal_contract_obligation_level:feudal_government_levies = 0
        vassal_contract_obligation_level:title_revocation_rights = 1
    }""",
    "premier_can_legislate": "diarch ?= { w20c_bill_open_trigger = yes }",
}


def variant(mod, case):
    """Apply one change to the extracted test copy. Leave the installed game untouched."""
    if case not in CASES or not mod.resolve().is_relative_to((SOURCE.parent / "build").resolve()):
        raise ValueError("Expected an extracted authority trial under build/")
    if case == "release":
        return
    path = mod / GOV
    government = read(path)
    flag = "government_uses_crown_authority"
    marker = "government_uses_legitimacy"
    if marker not in government:
        raise ValueError("Review the current British government")
    updated = government.replace(flag + " ", "")
    if case == "legacy":
        updated = updated.replace(marker, flag + " " + marker)
    path.write_bytes(updated.encode("utf-8-sig"))
    path = mod / LAWS
    laws = read(path).replace("\n    flag = authority_level_0", "")
    key = "w20c_cabinet_authority = {"
    if laws.count(key) != 1:
        raise ValueError("Review the current Cabinet law")
    text = key
    if case in ("cabinet", "basic"):
        text += "\n    flag = authority_level_0"
    if case == "cabinet":
        text += "\n    flag = can_have_tributaries\n    flag = can_change_partition_succession_laws"
    path.write_bytes(laws.replace(key,text).encode("utf-8-sig"))


def stage(mod, case):
    variant(mod, case)
    ministry_probe.stage_profile(mod)
    path = mod / "events/w20c_check.txt"
    events = read(path)
    for point in ("opening","month","heir"):
        marker = f'debug_log = "W20C_STATE {point} [GetCurrentDate.GetString]"'
        if events.count(marker) != 1:
            raise ValueError(f"Missing ministry snapshot {point}")
        lines = [marker]
        for key, condition in CHECKS.items():
            lines.append(f'if = {{ limit = {{ {condition} }} debug_log = "W20C_POWER {point} {key} yes" }}')
            lines.append(f'else = {{ debug_log = "W20C_POWER {point} {key} no" }}')
        events = events.replace(marker, "\n".join(lines))
    path.write_bytes(events.encode("utf-8-sig"))


def run(game, case):
    release = version(SOURCE / "mod")
    profile = playtest.prepare(game, 1929, release, diagnostics=False)
    print(case, profile, flush=True)
    stage(continuity.isolate_scenarios(profile, release), case)
    stop = continuity.run_calendar(game, profile, premier.BOOKMARK, b"W20C_STATE END", disable_ai=True)
    debug, errors = [(profile/"logs"/name).read_text(encoding="utf-8-sig", errors="replace")
                     for name in ("debug.log","error.log")]
    issues = ([stop] if stop else []) + ministry_probe.check(debug)
    if re.search(r"w20c_(?:check|constitution|ministers|cabinet|premiership)|w20ccheck\.",errors):
        issues.append("Review government errors in CK3 log")
    samples = {}
    for point in ("opening","month","heir"):
        observed = dict(re.findall(f": W20C_POWER {point} (\\w+) (yes|no)", debug))
        if set(observed) != set(CHECKS):
            issues.append(f"{point} missing checks")
        samples[point] = observed
    if case == "release":
        for point, data in samples.items():
            expected = {"lowest": "yes", "liberty": "no", "ireland": "yes",
                        "eligible_vassal": "yes", "premier_can_legislate": "yes",
                        "title_revocation_allowed": "no", "vassal_retraction_allowed": "no",
                        "can_change_partition_succession_laws": "no", "can_have_tributaries": "no"}
            for key, value in expected.items():
                if data.get(key) != value:
                    issues.append(f"{point} expected {key} {value}")
    report = dict(release=release, case=case, samples=samples, issues=issues)
    (profile/"result.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")
    print(samples["opening"], "stable", len({str(d) for d in samples.values()}) == 1, issues, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    results = [run(args.game.resolve(), case) for case in ([args.case] if args.case else CASES)]
    raise SystemExit(int(any(results)))

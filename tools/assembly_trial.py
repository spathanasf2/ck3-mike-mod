"""Test CK3's native Assembly with a hereditary British Crown in isolated 1929 profiles."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from . import continuity, playtest
from .script import read
from .validate import SOURCE, version


STEAM_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game")


GOVERNMENT = """
w20c_trial_government = {
    mechanic_type = feudal
    royal_court = any
    primary_holding = castle_holding
    required_county_holdings = { castle_holding church_holding city_holding }
    vassal_contract_group = feudal_vassal
    government_rules = {
        uses_assembly = yes
        noble_families = yes
        rulers_should_have_dynasty = yes
        legitimacy = yes
        create_cadet_branches = yes
    }
    flags = {
        w20c_trial_crown government_has_assembly government_is_feudal
        government_uses_crown_authority government_uses_domain_limit
        government_is_settled government_is_settled_non_tribal
        government_uses_legitimacy government_uses_royal_court
    }
    color = { 108 42 98 }
}
"""

GROUPS = """
w20c_trial_seats = {
    required_government_flag = { w20c_trial_crown }
    default = w20c_trial_houses
    flag = republican_law
    flag = republican_assembly_law
}
w20c_trial_majorities = {
    required_government_flag = { w20c_trial_crown }
    flag = voting_threshold
    default = w20c_trial_majority
}
"""

LAWS = """
w20c_trial_houses = {
    law_group_type = w20c_trial_seats
    index = 1
    voting_session = { always = yes }
    assembly = {
        major = {
            sources = { vassals }
            limit = { has_character_flag = w20c_trial_mp }
        }
        minor = {
            sources = { vassals }
            limit = { has_character_flag = w20c_trial_peer }
        }
    }
    on_after_pass = { update_assembly = yes }
}
w20c_trial_majority = {
    law_group_type = w20c_trial_majorities
    assembly_voting_thresholds = {
        law_votes = { value = 0.51 }
        decree_votes = { value = 0.51 }
    }
}
"""


def _decision(name: str, approval: int) -> str:
    return f"""
w20c_trial_{name} = {{
    decision_group_type = realm
    ai_check_interval = 0
    picture = {{ reference = "gfx/interface/illustrations/decisions/decision_realm.dds" }}
    is_shown = {{ OR = {{ has_government = w20c_trial_government has_government = republic_government }} }}
    is_valid = {{ always = yes }}
    requires_approve = {{ always = yes }}
    ai_approval = {{ value = {approval} }}
    effect = {{ debug_log = "W20C_ASSEMBLY executed_{name}" }}
}}
"""


_CHECKS = {
    "silk": "has_dlc_feature = silk_and_silver",
    "government": "has_government = w20c_trial_government",
    "rule": "this = highest_liege_matching_rule:uses_assembly",
    "composition": "has_realm_law = w20c_trial_houses",
    "threshold": "has_realm_law = w20c_trial_majority",
    "king": "this = character:1300000259 is_playable_character = yes is_independent_ruler = yes",
    "heir": "primary_heir = character:1300000560 player_heir = primary_heir",
    "capital": "capital_province.barony = title:b_london",
    "pm": "character:1300000373 = { is_playable_character = yes }",
    "pm_liege": "character:1300000373 = { liege = title:e_britannia.holder }",
    "chamberlain": "character:1300000339 = { is_playable_character = yes }",
    "chamberlain_liege": "character:1300000339 = { liege = title:e_britannia.holder }",
    "pm_member": "character:1300000373 = { is_assembly_member = yes is_major_assembly_member = yes }",
    "crown_out": "is_assembly_member = no",
    "marked_33": "any_vassal = { count = 33 has_character_flag = w20c_trial_mp }",
    "marked_7": "any_vassal = { count = 7 has_character_flag = w20c_trial_peer }",
    "total_40": "primary_title = { any_full_assembly_member = { count = 40 } }",
    "major_33": "primary_title = { any_full_assembly_member = { count = 33 is_major_assembly_member = yes } }",
    "minor_7": "primary_title = { any_full_assembly_member = { count = 7 is_major_assembly_member = no } }",
}

# can_execute_decision is a predicate, not a ballot. Compare opposite inputs
# without assuming this predicate actually checks approval on this game build.
_ELIGIBILITY = {
    "support": "can_execute_decision = w20c_trial_support",
    "oppose": "can_execute_decision = w20c_trial_oppose",
}


def _probe() -> str:
    return """
on_game_start = { on_actions = { w20c_trial_begin } }
w20c_trial_begin = {
    trigger = { game_start_date = 1929.1.1 }
    effect = {
        debug_log = "W20C_ASSEMBLY BEGIN"
        title:e_britannia.holder ?= {
            change_government = w20c_trial_government
        }
    }
}
on_game_start_after_lobby = { on_actions = { w20c_trial_lobby } }
w20c_trial_lobby = {
    effect = {
        title:e_britannia.holder ?= {
            debug_log = "W20C_ASSEMBLY lobby"
            character:1300000373 = { add_character_flag = w20c_trial_mp }
            character:1300000339 = { add_character_flag = w20c_trial_mp }
            ordered_vassal = {
                limit = { is_adult = yes NOT = { has_character_flag = w20c_trial_mp } }
                order_by = diplomacy
                max = 31
                add_character_flag = w20c_trial_mp
            }
            ordered_vassal = {
                limit = { is_adult = yes NOT = { has_character_flag = w20c_trial_mp } }
                order_by = stewardship
                max = 7
                add_character_flag = w20c_trial_peer
            }
            update_assembly = yes
            if = {
                limit = {
                    any_ruler = {
                        has_government = republic_government
                        primary_title = { any_full_assembly_member = { count > 0 } }
                    }
                }
                random_ruler = {
                    limit = {
                        has_government = republic_government
                        primary_title = { any_full_assembly_member = { count > 0 } }
                    }
                    add_character_flag = w20c_trial_control
                    debug_log = "W20C_ASSEMBLY existing_republic"
                }
            }
            else = {
                title:k_sweden.holder = {
                    change_government = republic_government
                    add_realm_law_skip_effects = republic_assembly_composition_parliament
                    update_assembly = yes
                    add_character_flag = w20c_trial_control
                    debug_log = "W20C_ASSEMBLY test_republic"
                }
            }
            trigger_event = { id = w20ctrial.1 days = 2 }
        }
    }
}
"""


def _event() -> str:
    output = ["""
namespace = w20ctrial
w20ctrial.1 = {
    type = character_event
    hidden = yes
    immediate = {
        debug_log = "W20C_ASSEMBLY day [GetCurrentDate.GetString]"
        every_ruler = {
            limit = { has_character_flag = w20c_trial_control }
            if = {
                limit = {
                    has_government = republic_government
                    primary_title = { any_full_assembly_member = { count > 0 } }
                }
                debug_log = "W20C_ASSEMBLY control_seated"
            }
            if = { limit = { can_execute_decision = w20c_trial_support } debug_log = "W20C_ASSEMBLY control_support yes" }
            else = { debug_log = "W20C_ASSEMBLY control_support no" }
            if = { limit = { can_execute_decision = w20c_trial_oppose } debug_log = "W20C_ASSEMBLY control_oppose yes" }
            else = { debug_log = "W20C_ASSEMBLY control_oppose no" }
        }
        title:e_britannia.holder ?= {
            every_vassal = {
                if = { limit = { has_character_flag = w20c_trial_mp } debug_log = "W20C_ASSEMBLY marked_mp" }
                if = { limit = { has_character_flag = w20c_trial_peer } debug_log = "W20C_ASSEMBLY marked_peer" }
                if = { limit = { is_assembly_member = yes } debug_log = "W20C_ASSEMBLY seated" }
            }
            primary_title = {
                every_full_assembly_member = {
                    if = { limit = { is_major_assembly_member = yes } debug_log = "W20C_ASSEMBLY major" }
                    else = { debug_log = "W20C_ASSEMBLY minor" }
                }
            }
"""]
    for key, condition in (_CHECKS | _ELIGIBILITY).items():
        output.append(f'''            if = {{ limit = {{ {condition} }} debug_log = "W20C_ASSEMBLY {key} yes" }}
            else = {{ debug_log = "W20C_ASSEMBLY {key} no" }}
''')
    output.append("""
        }
        debug_log = "W20C_ASSEMBLY END"
    }
}
""")
    return "".join(output)


def stage(profile: Path, release: str, game: Path = STEAM_GAME) -> None:
    """Call once after playtest.prepare(game, 1929, release). No launch required here."""
    mod = profile / "mod" / f"20th_Century_Wars_{release}"
    if not (profile / "dlc_load.json").is_file() or not (mod / "descriptor.mod").is_file():
        raise ValueError("Expected a prepared disposable profile")
    defines = read(game / "common/defines/00_defines.txt")
    keys = re.search(r'\bGOVERNMENT_TYPES\s*=\s*\{([^}]*)\}', defines)
    if not keys:
        raise ValueError("Missing NGovernment.GOVERNMENT_TYPES")
    governments = re.findall(r'"(\w+_government)"', keys[1])
    governments.append("w20c_trial_government")
    names = " ".join(f'"{name}"' for name in governments)
    for folder, script in {
        "defines": f"NGovernment = {{ GOVERNMENT_TYPES = {{ {names} }} }}\n",
        "governments": GOVERNMENT,
        "law_groups": GROUPS,
        "laws": LAWS,
        "decisions": _decision("support", 100) + _decision("oppose", -100),
        "on_action": _probe(),
    }.items():
        target = mod / "common" / folder / "zz_w20c_assembly_trial.txt"
        target.parent.mkdir(exist_ok=True)
        with target.open("x", encoding="utf-8-sig") as stream:
            stream.write(script)
    with (mod / "events/zz_w20c_assembly_trial.txt").open("x", encoding="utf-8-sig") as stream:
        stream.write(_event())
    localization = mod / "localization/english/w20c_trial_l_english.yml"
    with localization.open("x", encoding="utf-8-sig") as stream:
        stream.write("l_english:\n")
        for decision in ("support", "oppose"):
            for suffix in ("", "_desc", "_tooltip", "_confirm"):
                stream.write(f' w20c_trial_{decision}{suffix}: "Trial {decision}"\n')


def _markers(debug: str) -> list[str]:
    return re.findall(r"(?m)\bW20C_ASSEMBLY ([^\r\n]+)", debug)


def check(debug: str) -> list[str]:
    """Check the native seat counts, independent of the approval observations."""
    observations = _markers(debug)
    counts = Counter(observations)
    issues = []
    if (observations[:2] != ["BEGIN", "lobby"] or observations[3:4] != ["day 3 January, 1929"]
            or observations[-1:] != ["END"]):
        issues.append("Missing or unordered 1929 Assembly run markers")
    if counts["control_seated"] != 1:
        issues.append("Stock republic control failed to return any Assembly members")
    for key, expected in (("marked_mp", 33), ("marked_peer", 7), ("seated", 40),
                          ("major", 33), ("minor", 7)):
        if counts[key] != expected:
            issues.append(f"Expected {expected} {key}, observed {counts[key]}")
    for key in _CHECKS:
        if counts[f"{key} yes"] != 1 or counts[f"{key} no"]:
            issues.append(f"Expected {key} yes")
    return issues


def run(game: Path, release: str) -> list[str]:
    profile = playtest.prepare(game, 1929, release, diagnostics=False)
    print(profile, flush=True)
    continuity.isolate_scenarios(profile, release)
    stage(profile, release, game)
    stop = continuity.run_calendar(game, profile, "1929_europe_04", b"W20C_ASSEMBLY END",
                                   player="e_britannia")
    log = profile / "logs/debug.log"
    debug = log.read_text(encoding="utf-8-sig", errors="replace") if log.exists() else ""
    issues = ([stop] if stop else []) + check(debug)
    data = {"release": release, "year": 1929, "markers": dict(Counter(_markers(debug))),
            "approval": "Eligibility probes only. No vote was held.",
            "issues": issues}
    (profile / "result.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(data, flush=True)
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--release", help="Built ZIP version. Defaults to the source version.")
    args = parser.parse_args()
    raise SystemExit(int(bool(run(args.game.resolve(), args.release or version(SOURCE / "mod")))))

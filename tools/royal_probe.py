"""Read-only CK3 diagnostics for the disposable playtest profile."""
import re
from collections import defaultdict
from pathlib import Path

from .script import blocks, read, scalar


def profiles(mod: Path, year: int) -> dict[str, dict[str, int]]:
    """Read the same dated targets the engine sees, including unlanded royals."""
    path = mod / "common/on_action/00_w20c_royal_standing.txt"
    action = dict(blocks(read(path)))["w20c_royal_standing"]
    result = {}
    for branch, body in blocks(dict(blocks(action))["effect"]):
        if branch not in ("if", "else_if") or scalar(body, "game_start_date") != f"{year}.1.1":
            continue
        for target, data in blocks(body.replace("?=", "=")):
            if target == "limit":
                continue
            if target in result:
                raise ValueError(f"Duplicate {year} royal target {target}")
            fields = ("FAME", "PRESTIGE") if target.startswith("character:") else (
                "SPLENDOR", "RENOWN", "FAMILY_PRESTIGE")
            result[target] = {key: int(scalar(data, key)) for key in fields}
            if perks := re.findall(r"add_dynasty_perk = (\w+)", data):
                result[target]["LEGACIES"] = perks
    if not result:
        raise ValueError(f"No royal targets for {year}")
    return result


def _checks(mod: Path, year: int):
    for target, data in profiles(mod, year).items():
        if target.startswith("dynasty:"):
            yield target, "splendor", f"dynasty_prestige_level = {data['SPLENDOR']}"
            yield target, "renown", f"dynasty_prestige >= {data['RENOWN']}"
            for perk in data.get("LEGACIES", ()):
                yield target, perk, f"has_dynasty_perk = {perk}"
            yield target, "family", (
                "any_dynasty_member = { is_alive = yes } "
                # A young kinsman made up for a family without an heir starts from nothing.
                "NOT = { any_dynasty_member = { is_alive = yes NOT = { has_character_flag = w20c_kinsman } "
                f"prestige < {data['FAMILY_PRESTIGE']} }} }}")
        else:
            yield target, "fame", f"is_alive = yes prestige_level >= {data['FAME']}"
            yield target, "prestige", f"prestige >= {data['PRESTIGE']}"


def generate(mod: Path, year: int) -> str:
    """Check selector levels exactly and spendable balances as lower bounds."""
    lines = ["", "on_game_start = { on_actions = { w20c_royal_probe } }",
             "w20c_royal_probe = {", f"    trigger = {{ game_start_date = {year}.1.1 }}",
             "    effect = {"]
    for target, field, condition in _checks(mod, year):
        label = f"W20C_ROYAL {target} {field}"
        lines.extend([
            f"        {target} ?= {{",
            f'            if = {{ limit = {{ {condition} }} debug_log = "{label} pass" }}',
            f'            else = {{ debug_log = "{label} fail" }}',
            "        }",
        ])
    return "\n".join(lines + ["    }", "}", ""])


def check(mod: Path, year: int, debug: str) -> list[str]:
    """Missing or repeated observations fail as well as explicit mismatches."""
    found = defaultdict(list)
    for target, field, status in re.findall(r"W20C_ROYAL (\S+) (\w+) (\w+)", debug):
        found[target, field].append(status)
    return [f"Royal {target} {field}: {found[target, field] or 'missing'}"
            for target, field, _ in _checks(mod, year) if found[target, field] != ["pass"]]

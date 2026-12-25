"""The money of the industrial age: defines, and the prices that rise with the two new eras.

    python -m tools.industry_prices --game "$game"            compare the files with the tables and with CK3
    python -m tools.industry_prices --game "$game" --write    write them again

data/industry/economy_defines.csv holds CK3's own constants that the mod changes. data/industry/price_steps.csv
names the prices that CK3 already raises from era to era, with a step for each new era. This tool copies
each of those values from the installed game and adds the two steps, so that no whole file of the
game has to be replaced. Run it again after every CK3 update.

What an era itself adds to a ruler's costs stands in data/industry/era_prices.csv. The era file carries it.
"""
import argparse
import csv
from pathlib import Path
import re

from .script import read
from .validate import ROOT, SOURCE

DATA = ROOT / "data/industry"
MOD = SOURCE / "mod"
DEFINES = MOD / "common/defines/zz_w20c_industry.txt"
PRICES = MOD / "common/script_values/zz_w20c_industry_prices.txt"
ENGLISH = MOD / "localization/english/w20c_industry_prices_l_english.yml"
EARLY, LATE, LAST = "culture_era_w20c_early_industrial", "culture_era_w20c_late_industrial", "culture_era_late_medieval"
PURSES = {"populist_faction": 25, "escalated_peasant_faction": 25, "peasant_faction": 10}   # CK3's own, 1.21.2
_PARTS = re.compile(r'"[^"\n]*"|#[^\n]*|[{}]|' + LAST + r"\b")


def table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def close(text, start):
    """The end of the block that opens after start. Braces in comments and names do not count."""
    depth = 0
    for part in _PARTS.finditer(text, start):
        depth += {"{": 1, "}": -1}.get(part[0], 0)
        if part[0] == "}" and depth == 0:
            return part.end()
    raise ValueError("A block has no end")


def entry(text, key):
    """One value of a script file exactly as it is written."""
    m = re.search(rf"(?m)^{re.escape(key)}[ \t]*=\s*(\{{)?", text)
    if not m:
        raise ValueError(f"CK3 has no {key}")
    return text[m.start():close(text, m.end() - 1)] if m[1] else text[m.start():].split("\n")[0].split("#")[0].rstrip()


def ladders(text):
    """Start of every "if" that asks for the Late Medieval era in its own limit."""
    above, found = [], []
    for part in _PARTS.finditer(text):
        if part[0] == "{":
            name = re.search(r"([\w:.]+)\s*\??=\s*$", text[:part.start()])
            above.append((name[1], name.start()))
        elif part[0] == "}":
            above.pop()
        elif part[0] == LAST:
            word, start = next((a for a in reversed(above) if a[0] in ("if", "else_if")), ("", 0))
            if word != "if":
                raise ValueError("The Late Medieval step is not the first of its ladder")
            found.append(start)
    return found


def ladder(text, row):
    """Put two steps on top of the Late Medieval one."""
    spots = ladders(text)
    if not spots:
        raise ValueError(f"{row['value']}: no Late Medieval step")
    for start in reversed(spots):
        end = close(text, start)
        step = text[start:end]
        half = close(step, step.index("limit"))
        head, tail = step[:half], step[half:]
        numbers = re.findall(r"(?<![\w.])[\d.]+(?![\w.])", tail)
        if len(numbers) != 1:
            raise ValueError(f"{row['value']}: expected one number in the Late Medieval step, found {numbers}")
        tab = re.search(r"[ \t]*$", text[:start])[0]
        rungs = [word + re.sub(LAST, era, head + tail.replace(f" {numbers[0]}", f" {value}"))[2:]
                 for word, era, value in (("if", LATE, row["late"]), ("else_if", EARLY, row["early"]))]
        text = text[:start] + f"\n{tab}".join([*rungs, "else_" + step]) + text[end:]
    return text


def by_era(row, scope, action, tab="\t"):
    """Two steps where CK3 has none."""
    lines = []
    for word, era, value in (("if", LATE, row["late"]), ("else_if", EARLY, row["early"])):
        lines += [f"{word} = {{", "\tlimit = {", f"\t\t{scope} ?= {{ has_cultural_era_or_later = {era} }}", "\t}", f"\t{action} = {value}", "}"]
    return "".join(f"{tab}{line}\n" for line in lines)


def actor(text, row):
    """A price that CK3 does not raise with the era. The giver's culture decides."""
    return text[:-1] + "\n\t# Prices of the industrial age\n" + by_era(row, "scope:actor.culture", "multiply") + "}"


def attacker(text, row):
    """A value of wars that somebody chooses to start. Risings and factions do not read these."""
    return text[:-1] + "\n\t# Wars of the industrial age\n" + by_era(row, "scope:attacker.culture", "multiply") + "}"


def limit(text, row):
    """A sum of gold above which CK3 stops counting."""
    new = f"\tmax = {{\n\t\tvalue = {row['now_early']}\n{by_era(row, 'culture', 'value', chr(9) * 2)}\t}}"
    text, n = re.subn(rf"(?m)^\tmax = {row['now_early']}\s*?$", lambda m: new, text)
    if n != 1:
        raise ValueError(f"{row['value']}: the old limit is not {row['now_early']}")
    return text


def share(text, row):
    """What the computer spends on regiments. CK3 raises it at fixed incomes that everybody now passes."""
    anchor = re.search(r"(?m)^\tif = \{\n\t\tlimit = \{\n\t\t\thas_character_flag = vassal_directive_build_maa", text)
    if not anchor:
        raise ValueError(f"{row['value']}: the order to build regiments has moved")
    new = (f"\t# The industrial age: regiments are dear, and the lords below a king keep few\n\tif = {{\n\t\tlimit = {{\n"
           f"\t\t\tculture ?= {{ has_cultural_era_or_later = {EARLY} }}\n\t\t}}\n"
           f"\t\tif = {{\n\t\t\tlimit = {{\n\t\t\t\tprimary_title ?= {{ tier >= tier_kingdom }}\n\t\t\t}}\n\t\t\tmax = {row['late']}\n\t\t}}\n"
           f"\t\telse = {{\n\t\t\tmax = {row['early']}\n\t\t}}\n\t}}\n")
    return text[:anchor.start()] + new + text[anchor.start():]


def number(text, row):
    key, old = map(str.strip, text.split("="))
    if old != row["now_early"]:
        raise ValueError(f"{key}: CK3 now has {old}")
    return f"{key} = {row['late']}"


SHAPES = {"ladder": ladder, "actor": actor, "attacker": attacker, "limit": limit, "share": share, "number": number}


def purse():
    """The gold that a rising gets on top of CK3's own, so that dearer soldiers do not weaken it."""
    levy = next(r for r in table("era_prices.csv") if r["modifier"] == "levy_maintenance")
    first, *rest = PURSES.items()
    lines = ["# Rebel leaders start with a small purse. Upkeep has risen with the era, so the purse rises too.",
             "w20c_rising_purse_value = {", f"\tvalue = {PURSES['peasant_faction']}"]
    lines += ["\tif = {", "\t\tlimit = {", "\t\t\tOR = {"]
    lines += [f"\t\t\t\tis_leading_faction_type = {k}" for k, v in PURSES.items() if v == first[1]]
    lines += ["\t\t\t}", "\t\t}", f"\t\tvalue = {first[1]}", "\t}"]
    row = {"early": f"{float(levy['early_total']):g}", "late": f"{float(levy['late_total']):g}"}
    return "\n".join(lines) + "\n" + by_era(row, "culture", "multiply") + "\telse = {\n\t\tmultiply = 0\n\t}\n}\n"


def defines():
    lines, block = ["# Written by tools/industry_prices.py from data/industry/economy_defines.csv. Change the table, not this file."], ""
    for r in table("economy_defines.csv"):
        if r["block"] != block:
            lines += ["}"] * bool(block) + ["", f"{r['block']} = {{"]
            block = r["block"]
        lines += [f"\t# {r['why']}", f"\t{r['key']} = {r['value']}"]
    return "\n".join([*lines, "}", ""])


def prices(game):
    out = ["# Written by tools/industry_prices.py from CK3 1.21.2 and data/industry/price_steps.csv. Change the table, not this file.",
           "# Each value is CK3's own with a step for the Early and the Late Industrial era. This file loads last and replaces them one by one.", ""]
    texts = {}
    for r in table("price_steps.csv"):
        text = texts.setdefault(r["file"], read(game / "common/script_values" / r["file"]))
        out += [f"# {r['what']} ({r['file']})", SHAPES[r["shape"]](entry(text, r["value"]), r), ""]
    return "\n".join(out) + "\n" + purse()


def english():
    names = [f' {era}_salary_mod:0 "#V ${era}$#! [era|E]"' for era in (EARLY, LATE)]
    return "l_english:\n" + "\n".join(names) + "\n"


def stale(game):
    """Constants that CK3 has changed since the table was made."""
    text = re.sub(r"#[^\n]*", "", "\n".join(read(game / "common/defines" / f) for f in ("00_defines.txt", "ai/00_ai.txt")))
    squeeze = lambda value: " ".join(value.split())
    found = []
    for r in table("economy_defines.csv"):
        body = entry(text, r["block"])
        m = re.search(rf"(?<!\w){r['key']}\s*=\s*(\{{[^}}]*\}}|\S+)", body)
        if not m or squeeze(m[1]) != squeeze(r["vanilla"]):
            found.append(f"{r['block']}.{r['key']}: the table says {r['vanilla']}, CK3 has {m and squeeze(m[1])}")
    return found


def outputs(game):
    return {DEFINES: defines(), PRICES: prices(game), ENGLISH: english()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    errors = stale(options.game)
    for path, text in outputs(options.game).items():
        if options.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("\ufeff" + text).encode())
        elif not path.is_file() or read(path) != text:
            errors.append(f"{path.name} is not in step. Run it with --write.")
    print("\n".join(errors) or ("Written." if options.write else "The files, the tables and CK3 agree."))
    raise SystemExit(bool(errors))

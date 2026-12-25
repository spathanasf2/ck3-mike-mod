"""The Early and Late Industrial eras and their thirty innovations.

    python -m tools.industry --write
    python -m tools.industry --sums
    python -m tools.industry --game "C:/.../Crusader Kings III/game"

data/industry/innovations.csv holds one innovation in each row. Its effects stand
in five columns, as "modifier value", several of them parted by a semicolon.

    ruler      rulers of the culture
    county     counties of the culture
    holding    every holding in those counties
    culture    the culture itself
    regiments  "type stat value", for example "skirmishers damage 4"

data/industry/modifiers.csv lists every modifier that may stand there, with the
least and the greatest value and a line where CK3 itself uses it. To use another
one, find it in the game's own files first and add a row.

data/industry/era_prices.csv says what each era adds to a ruler's prices.

--sums shows the flat taxes of each era, and with --game the tool checks names,
pictures and keys against the installed game.
"""
import argparse
import csv
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"
DATA = ROOT / "data/industry"
PICTURES = "gfx/interface/icons/culture_innovations"
ERA_FILE = MOD / "common/culture/eras/01_w20c_eras.txt"
INNOVATIONS = MOD / "common/culture/innovations"
ENGLISH = MOD / "localization/english/w20c_industry_l_english.yml"
CORRECTIONS = MOD / "localization/english/replace/w20c_eras_l_english.yml"

ERAS = {
    "early": ("culture_era_w20c_early_industrial", 1760, "Early Industrial",
              "The Early Industrial Era begins with coal, the mill and the steam engine. Railways and the telegraph draw "
              "the realm together, and the citizen called to the colours takes the place of the hired soldier."),
    "late": ("culture_era_w20c_late_industrial", 1870, "Late Industrial",
             "The Late Industrial Era is the age of steel, electric power and chemistry, and of wars fought by whole "
             "nations. It is the last Era. A [culture|E] that knows all its [innovations|E] has nothing further to discover."),
}

# ---------------------------------------------------------------------------
# PRICES OF EACH ERA stand in data/industry/era_prices.csv, with the columns
# modifier, early_total, late_total, why. 2.0 means +200%, so three times the old
# price. Every figure is the TOTAL while the era is the latest one reached.
# ---------------------------------------------------------------------------
# CK3 seems to keep the effects of every era a culture has reached and to add them
# up. The later era then only needs the difference. If a test shows that just the
# latest era counts, write False and both eras get their full figure.
ERAS_ADD_UP = True
# Lines shown among the effects of an era, for prices that rise in other files. The steps stand in
# data/industry/price_steps.csv. CK3's own lines (more_expensive_court_positions and
# increased_activity_cost) say "+25%", which is not true of ours.
ERA_LINES = {"early": ("w20c_era_dearer_life",), "late": ("w20c_era_dearer_life",)}
LINES = {"w20c_era_dearer_life": "Wages at court, [activities|E], gifts and bribes: #negative_value dearer#!"}
# ---------------------------------------------------------------------------

# These prices follow the people of the place and not the ruler: a British governor builds in Kano at
# Kano's prices. CK3 itself uses build_gold_cost this way (culture/pillars/00_ethos.txt:155).
LOCAL_PRICES = ("build_gold_cost",)

# As in the medieval eras. Rulers of these governments gain nothing from an era and
# pay none of its prices.
BARRED = ("tribal_government", "nomad_government", "herder_government", "wanua_government")
BLOCKS = {"ruler": "character_modifier", "county": "county_modifier", "holding": "province_modifier", "culture": "culture_modifier"}
SKILLS = {"diplomacy", "martial", "stewardship", "intrigue", "learning"}
REGIMENTS = {"skirmishers", "archers", "heavy_infantry", "pikemen", "gunpowder", "light_cavalry", "heavy_cavalry", "siege_weapon"}
LEAD = 5        # The computer seldom chooses an innovation this many years or more before its time.
FIRST_START = 1901
HEAD = "# Written by tools/industry.py from data/industry/innovations.csv. Change the table, not this file.\n"


def table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return "innovation_w20c_" + row["key"]


def effects(row, block):
    """The entries of one column, as (modifier, value) or (type, stat, value) with the value as written."""
    parts = [x.split() for x in row[block].split(";") if x.strip()]
    size = 3 if block == "regiments" else 2
    for p in parts:
        if len(p) != size or not re.fullmatch(r"[+-]?\d+(\.\d+)?", p[-1]):
            raise ValueError(f"{row['key']}: cannot read \"{' '.join(p)}\" in column {block}")
    return [(*p[:-1], p[-1].lstrip("+")) for p in parts]


def problems(rows=None):
    """Everything in the tables that would break the game or the plan."""
    rows, found = rows or table("innovations.csv"), []
    limits = {(r["modifier"], r["block"]): (float(r["low"]), float(r["high"])) for r in table("modifiers.csv")}
    for r in rows:
        name = r["key"]
        if r["era"] not in ERAS or r["group"] not in ("military", "civic") or r["skill"] not in SKILLS:
            found.append(f"{name}: unknown era, group or skill")
        if not 0 < len(r["name"]) <= 22:
            found.append(f"{name}: the name must fit in 22 characters")
        if '"' in r["name"] + r["description"] or not r["description"]:
            found.append(f"{name}: no description, or a double quotation mark in it")
        if r["era"] in ERAS and int(r["year"]) < ERAS[r["era"]][1]:
            found.append(f"{name}: {r['year']} lies before its era")
        count = 0
        for block in (*BLOCKS, "regiments"):
            seen = set()
            for *path, value in effects(r, block):
                count += 1
                modifier = path[-1]
                if block == "regiments" and path[0] not in REGIMENTS:
                    found.append(f"{name}: unknown regiment type {path[0]}")
                if tuple(path) in seen:
                    found.append(f"{name}: {modifier} stands twice in column {block}")
                seen.add(tuple(path))
                low, high = limits.get((modifier, block), (None, None))
                if low is None:
                    found.append(f"{name}: {modifier} is not allowed in column {block}, see modifiers.csv")
                elif not low <= float(value) <= high or not float(value):
                    found.append(f"{name}: {modifier} {value} is outside {low} to {high}")
        if not count:
            found.append(f"{name}: no effect")
    for column in ("key", "name", "icon"):
        values = [r[column] for r in rows]
        found += [f"{column} {v} stands twice" for v in sorted({v for v in values if values.count(v) > 1})]
    for era in ERAS:
        for group, wanted in (("military", 7), ("civic", 8)):
            have = sum(r["era"] == era and r["group"] == group for r in rows)
            if have != wanted:
                found.append(f"{era} {group}: {have} innovations instead of {wanted}")
    return found


def number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".")


def totals():
    """modifier -> total extra cost in the early and in the late era, from the price list."""
    found, known = {}, {r["modifier"] for r in table("modifiers.csv") if r["block"] == "ruler"}
    for r in table("era_prices.csv"):
        if r["modifier"] not in known or r["modifier"] in found:
            raise ValueError(f"era_prices.csv: {r['modifier']} is unknown or stands twice")
        found[r["modifier"]] = float(r["early_total"]), float(r["late_total"])
    return found


def prices(era):
    """modifier -> what the script of one era must say."""
    late = era == "late"
    found = {k: b - a if late and ERAS_ADD_UP else b if late else a for k, (a, b) in totals().items()}
    return {k: round(v, 4) for k, v in found.items() if round(v, 4)}


def era_script():
    out = ["# Written by tools/industry.py. The prices stand in data/industry/era_prices.csv.\n"
           "# Ten innovations of an era open the next one, as in CK3's own eras.\n"]
    for era, (name, year, _, _) in ERAS.items():
        out.append(f"\n{name} = {{\n\tyear = {year}\n")
        out += [f"\tinvalid_for_government = {g}\n" for g in BARRED]
        extra = prices(era)
        for block, local in (("character_modifier", False), ("province_modifier", True)):
            lines = [f"\t\t{k} = {number(v)}\n" for k, v in extra.items() if (k in LOCAL_PRICES) == local]
            if lines:
                out.append(f"\n\t{block} = {{\n{''.join(lines)}\t}}\n")
        out += [f"\tcustom = {line}\n" for line in ERA_LINES[era]]
        out.append("}\n")
    return "".join(out)


def innovation(row):
    era, year = ERAS[row["era"]][0], int(row["year"]) - LEAD
    out = [f"\n# {row['job']}\n{key(row)} = {{\n\tskill = {row['skill']}\n\tgroup = culture_group_{row['group']}\n"
           f"\tculture_era = {era}\n\ticon = \"{PICTURES}/{row['icon']}.dds\"\n"]
    for block, script in BLOCKS.items():
        found = effects(row, block)
        if found:
            out.append(f"\n\t{script} = {{\n" + "".join(f"\t\t{k} = {v}\n" for k, v in found) + "\t}\n")
    regiments = {}
    for kind, stat, value in effects(row, "regiments"):
        regiments.setdefault(kind, []).append(f"\t\t{stat} = {value}\n")
    out += [f"\n\tmaa_upgrade = {{\n\t\ttype = {kind}\n{''.join(lines)}\t}}\n" for kind, lines in regiments.items()]
    out.append(f"\n\tflag = w20c_industrial\n\tflag = w20c_{row['era']}_industrial\n\n\tai_weight_for_fascination = {{\n\t\tvalue = 100\n"
               f"\t\tif = {{\n\t\t\tlimit = {{\n\t\t\t\tNOT = {{\n\t\t\t\t\thas_cultural_era_or_later = {era}\n\t\t\t\t}}\n\t\t\t}}\n\t\t\tmultiply = 0\n\t\t}}\n")
    if year > FIRST_START:
        out.append(f"\t\tif = {{\n\t\t\tlimit = {{ current_year < {year} }}\n\t\t\tmultiply = 0.1\n\t\t}}\n")
    return "".join(out) + "\t}\n}\n"


def english(rows):
    words = {}
    for name, _, title, text in ERAS.values():
        words[name], words[name + "_desc"] = title, text
    for r in rows:
        words[key(r)], words[key(r) + "_desc"] = r["name"], r["description"]
    words.update(LINES)
    return "l_english:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in words.items())


# CK3's own help says that half of an era's innovations open the next one. The game counts ten.
HELP = """l_english:
 game_concept_era_desc:1 "[innovations|E] can only be discovered if the [culture|E] has reached the requisite Era. The next Era can only start past a certain year, and if at least #V 10#! Innovations of the previous Era have been discovered. It then takes hold the sooner, the greater the [prosperity|E] of the culture's [counties|E].\\n\\nRulers with [tribal_government|E] and [nomadic_government|E] can only make use of Tribal Era Innovations."
"""


def outputs():
    rows = table("innovations.csv")
    wrong = problems(rows)
    if wrong:
        raise ValueError("\n".join(wrong))
    files = {ERA_FILE: era_script(), ENGLISH: english(rows), CORRECTIONS: HELP}
    for era in ERAS:
        body = "".join(innovation(r) for g in ("military", "civic") for r in rows if (r["era"], r["group"]) == (era, g))
        files[INNOVATIONS / f"w20c_{era}_industrial.txt"] = HEAD + body
    return files


def sums(rows=None):
    """era -> tax -> gold a month that all its innovations add to each holding."""
    found = {era: {} for era in ERAS}
    for r in rows or table("innovations.csv"):
        for name, value in effects(r, "holding"):
            if name.startswith("monthly_") and name.endswith("_tax"):
                found[r["era"]][name] = round(found[r["era"]].get(name, 0) + float(value), 4)
    return found


def installed(game):
    """Compare names, pictures and keys with the installed game."""
    found, rows = [], table("innovations.csv")
    text = "\n".join(p.read_text(encoding="utf-8-sig") for p in (game / "common/modifier_definition_formats").glob("*.txt"))
    known = set(re.findall(r"(?m)^([\w$]+)\s*=", text))
    if not known:
        raise ValueError("--game must point to the CK3 game directory")
    used = {r["modifier"] for r in table("modifiers.csv") if r["block"] != "regiments"}
    found += [f"CK3 has no modifier {m}" for m in sorted(used - known)]
    for r in table("modifiers.csv"):
        path, line = r["vanilla_line"].rsplit(":", 1)
        source = game / path
        lines = source.read_text(encoding="utf-8-sig").splitlines() if source.is_file() else []
        if len(lines) < int(line) or r["modifier"] not in lines[int(line) - 1]:
            found.append(f"{r['modifier']}: CK3 changed {r['vanilla_line']}")
    for r in rows:
        name = f"{PICTURES}/{r['icon']}.dds"
        if not (MOD / name).is_file() and not (game / name).is_file():
            found.append(f"{r['key']}: no picture {name}")
    ours = {key(r) for r in rows} | {e[0] for e in ERAS.values()}
    for p in (game / "common/culture").rglob("*.txt"):
        found += [f"{k}: CK3 has the same key" for k in sorted(ours & set(re.findall(r"(?m)^(\w+)\s*=", p.read_text(encoding="utf-8-sig"))))]
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--sums", action="store_true")
    parser.add_argument("--game", type=Path)
    options = parser.parse_args()
    changed = 0
    for path, text in outputs().items():
        data = ("\ufeff" + text).encode()
        if not path.is_file() or path.read_bytes() != data:
            changed += 1
            if options.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    print(f"{changed} files {'written' if options.write else 'differ'}")
    if options.sums:
        for era, taxes in sums().items():
            print(f"{ERAS[era][2]}: {sum(taxes.values()):.2f} gold a month in each holding, " + ", ".join(f"{k[8:-4]} {v:.2f}" for k, v in taxes.items()))
    if options.game:
        wrong = installed(options.game)
        print("\n".join(wrong) or "Everything is in the installed game")
        raise SystemExit(bool(wrong))

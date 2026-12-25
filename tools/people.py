"""Build the people, houses and dynasties of both starts from data/people.

    python -m tools.people          report
    python -m tools.people --write  rewrite the runtime files

people.csv      name, house, traits and skills of everyone already in the mod
newcomers.csv   further figures of the time, each at a court
houses.csv      houses and the dynasty each belongs to, often one of CK3's own
dynasties.csv   the mod's own dynasties, and better names for CK3's roots
standing.csv    splendor, renown and legacies of the great families per start
figures.csv     personal fame per start
"""
import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

from .script import blocks, read, scalar

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/people"
MOD = ROOT / "src/mod"
YEARS = (1901, 1929)
SKILLS = ("diplomacy", "martial", "stewardship", "intrigue", "learning", "prowess")
EDITED = [MOD / f"history/characters/{n}" for n in (
    "00_w20c_people.txt", "02_w20c_electors.txt", "03_w20c_return.txt")]
NEWCOMERS = MOD / "history/characters/05_w20c_newcomers.txt"
DYNASTIES = MOD / "common/dynasties/00_w20c_dynasties.txt"
HOUSES = MOD / "common/dynasty_houses/00_w20c_houses.txt"
STANDING = MOD / "common/on_action/00_w20c_royal_standing.txt"
ENGLISH = MOD / "localization/english/w20c_houses_l_english.yml"
ROOTS = MOD / "localization/english/replace/w20c_dynasty_roots_l_english.yml"
FORMATS = MOD / "localization/english/replace/w20c_full_names_l_english.yml"
NICKNAME = MOD / "common/nicknames/w20c_family_name.txt"
BIRTHS = MOD / "common/on_action/06_w20c_births.txt"
ARMS = MOD / "common/coat_of_arms/coat_of_arms/95_w20c_family_arms.txt"
CARDS = MOD / "common/bookmarks/bookmarks/00_w20c_bookmarks.txt"


def table(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def day(stamp):
    return tuple(map(int, stamp.split(".")))


def dynasty_of():
    return {r["house"]: r["dynasty"] for r in table("houses.csv")}


def character(row):
    """Skills and traits as history lines."""
    lines = [f"{s} = {n}" for s, n in zip(SKILLS, row["skills"].split())]
    return lines + [f"trait = {t}" for t in row["traits"].split()]


def gained(row, birth):
    """Traits a person took on later, and a mark that the name is written whole."""
    pairs = [entry.split() for entry in row["later"].split(";") if entry.strip()]
    return [f"{birth} = {{ effect = {{ add_character_flag = w20c_full_name }} }}"] + [
        f"{stamp} = {{ trait = {trait} }}" for stamp, trait in pairs]


def rewrite(text, rows):
    """Replace name, first house, skills and traits. Leave family, faith and dates alone."""
    def person(match):
        row = rows.get(match[1])
        if not row:
            return match[0]
        kept, dated = [], False
        for line in match[2].splitlines():
            if re.fullmatch(r"\t[\d.]+ = \{ (trait = \w+|effect = \{ add_character_flag = w20c_full_name \}) \}", line):
                continue
            dated = dated or re.match(r"\t\d+\.\d+\.\d+ = \{", line)
            field = re.match(r"\t(\w+) = ", line)
            if dated or not field or field[1] not in ("name", "dynasty_house", "trait", *SKILLS):
                kept.append(line)
            elif field[1] == "name":
                kept += [f'\tname = "{row["name"]}"'] + ([f'\tdynasty_house = {row["house"]}'] if row["house"] else [])
                kept += [f"\t{line}" for line in character(row)]
        birth = re.search(r"([\d.]+) = \{\s*birth", match[2])[1]
        kept += [f"\t{line}" for line in gained(row, birth)]
        return f"{match[1]} = {{\n" + "\n".join(kept) + "\n}\n"
    return re.sub(r"^(13\d+) = \{\n(.*?)\n\}\n", person, text, flags=re.M | re.S)


def court(home, year, realms):
    """The ruler whose court a newcomer lives at: the state's, or its governor on the spot."""
    owner, _, county = home.partition(" ")
    r = realms[year]
    lord = r.holder[r.top[owner]]
    if not county:
        return lord
    title, seen = county, r.holder[county]
    while title and r.holder[title] != lord:
        seen, title = r.holder[title], r.liege.get(title)
    return seen if title else lord


def newcomers(realms):
    out = []
    for r in table("newcomers.csv"):
        body = [f'name = "{r["name"]}"', f'dynasty_house = {r["house"]}']
        body += [f"{role} = {r[role]}" for role in ("father", "mother") if r[role]]
        body += ["female = yes"] if r["sex"] == "female" else []
        body += [f'faith = {r["faith"]}'] + ([f'rite = {r["rite"]}'] if r["rite"] else [])
        body += [f'culture = "{r["culture"]}"', *character(r), "disallow_random_traits = yes",
                 f'{r["birth"]} = {{ birth = yes }}']
        for wedding in filter(None, r["married"].split(";")):
            date, spouse = wedding.split()
            body.append(f"{date} = {{ add_spouse = {spouse} }}")
        for y in YEARS:
            if r[f"court_{y}"]:
                body.append(f'{y}.1.1 = {{ employer = {court(r[f"court_{y}"], y, realms)} }}')
        body += [*gained(r, r["birth"]), f'{r["death"]} = {{ death = yes }}']
        out.append(f'{r["id"]} = {{\n' + "".join(f"\t{line}\n" for line in body) + "}\n")
    return "\n".join(out)


def standing(people):
    """Splendor, renown and legacies for families, fame for persons."""
    out = ["# Shared CK3 dynasties appear once per bookmark. See Documentation/RoyalStanding.txt.\n"
           "# Written by tools/people.py from data/people.\n"
           "on_game_start = { on_actions = { w20c_royal_standing } }\n\nw20c_royal_standing = {\n\ttrigger = {\n"
           "\t\tOR = {\n\t\t\tgame_start_date = 1901.1.1\n\t\t\tgame_start_date = 1929.1.1\n\t\t}\n"
           "\t\tNOT = { has_global_variable = w20c_royal_standing_applied }\n\t}\n\teffect = {\n"
           "\t\tset_global_variable = w20c_royal_standing_applied\n"]
    families, figures = table("standing.csv"), table("figures.csv")
    for branch, y in zip(("if", "else_if"), YEARS):
        out.append(f"\t\t{branch} = {{\n\t\t\tlimit = {{ game_start_date = {y}.1.1 }}\n")
        for r in families:
            if not r[f"splendor_{y}"]:
                continue
            level = int(r[f"splendor_{y}"])
            # CK3 takes renown for every legacy, so the family's reserve is set after them.
            out.append(f'\t\t\tdynasty:{r["dynasty"]} ?= {{ '
                       + "".join(f"add_dynasty_perk = {p} " for p in r[f"legacies_{y}"].split())
                       + f'w20c_royal_family = {{ SPLENDOR = {level} RENOWN = {r[f"renown_{y}"]} '
                       f'FAMILY_PRESTIGE = {level * 50} }} }} # {r["label"]}\n')
        out.append("\n\t\t\t# Sovereigns, statesmen and other public figures\n")
        for r in figures:
            if r["year"] == str(y):
                out.append(f'\t\t\tcharacter:{r["id"]} ?= {{ w20c_royal_figure = {{ FAME = {r["fame"]} '
                           f'PRESTIGE = {r["prestige"]} }} }} # {people[r["id"]]["name"]}\n')
        out.append("\t\t}\n")
    return "".join(out) + "\t}\n}\n"


def offices(person, year, cache={}):
    """What someone holds on a date, highest first."""
    if not cache:
        from .map_check import history
        for t, d in history().items():
            for y in YEARS:
                if d[y]["holder"].startswith("13"):
                    cache.setdefault((d[y]["holder"], y), []).append(t)
    return sorted(cache.get((person, year), ()), key=lambda t: ("hekdcb".index(t[0]), t))


def cards(text, people):
    """Keep the bookmark cards on the same house and splendor as history."""
    home, year = dynasty_of(), None
    level = {(r["dynasty"], y): r[f"splendor_{y}"] or "1" for r in table("standing.csv") for y in YEARS}
    dated = {}
    for path in EDITED:
        for key, body in blocks(rewrite(read(path), people)):
            dated[key] = [(day(s), scalar(b, "dynasty_house")) for s, b in blocks(body) if scalar(b, "dynasty_house")]
    out = []
    for line in text.splitlines(keepends=True):
        if found := re.search(r"start_date = (\d{4})", line):
            year = int(found[1])
        out.append(line)
        if found := re.search(r"history_id = (\d+)", line):
            person = found[1]
            if person not in people:
                continue
            house = people[person]["house"]
            for when, later in sorted(dated.get(person, [])):
                house = later if when <= (year, 1, 1) else house
            start = max(i for i, x in enumerate(out) if re.search(r"\bcharacter = \{", x))
            office = offices(person, year)
            for i in range(start, len(out)):
                title = re.search(r"\btitle = (\S+)", out[i])
                if title and office and title[1] not in office:
                    out[i] = out[i].replace(title[0], f"title = {office[0]}")
                out[i] = re.sub(r"(dynasty_house = )\S+", rf"\g<1>{house}", out[i])
                out[i] = re.sub(r"(dynasty_splendor_level = )\S+", rf"\g<1>{level.get((home[house], year), '1')}", out[i])
    return "".join(out)


def name_format(key, text):
    """Names in this mod are written whole, so CK3 must not add a family name.

    CK3 gives these texts no person to ask about. Only a nickname knows who
    bears it, so children born in play carry their family name as one.
    """
    if key == "CHARACTER_TITLED_HOUSE_NAME":
        return text
    first = re.search(r"\$(HOUSE|DYNASTY)\$.*\$NAME\$", text)
    text = re.sub(r"\s*\$PATRONYM\$|\s*\$(HOUSE|DYNASTY)\$", "", text).strip()
    text = text.replace("'$NICK$'", "$NICK$")
    return text.replace("$NAME$ $NICK$", "$NICK$ $NAME$") if first else text


BIRTH = """# Children born in play show their family name after their own. A child of a
# king or emperor does not: CK3 already calls it a prince or princess.
on_birth_child = { on_actions = { w20c_name_child } }

w20c_name_child = {
\teffect = {
\t\tif = {
\t\t\tlimit = {
\t\t\t\texists = house
\t\t\t\thas_any_nickname = no
\t\t\t\tNOT = { has_character_flag = w20c_full_name }
\t\t\t\tNOT = { any_parent = { highest_held_title_tier >= tier_kingdom } }
\t\t\t}
\t\t\tgive_nickname = nick_w20c_family_name
\t\t}
\t}
}
"""


def family_titles(people, names):
    """A landless family's title is called after the family: the Churchill Family."""
    from .map_check import history
    held = {t: next((d[y]["holder"] for y in YEARS if d[y]["holder"] != "0"), "0") for t, d in history().items()}
    words = {}
    for path in sorted((MOD / "common/landed_titles").glob("*.txt")):
        for key, _ in blocks(read(path)):
            if key.startswith("c_nf_w20c_"):
                person = people.get(held.get(key))
                if not person and (number := re.fullmatch(r"c_nf_w20c_(1901|1929)_(\d+)", key)):
                    # The head of this family has a province now. The title waits for his heirs.
                    person = people.get(f"13{int(number[2]) + (200 if number[1] == '1929' else 0):08d}")
                words[key] = names[person["house"] if person else key.replace("c_nf_", "house_", 1)] + " Family"
                words[f"{key}_article"] = "$DEFAULT_TITLE_NAME_ARTICLE$"
    return words


def shields(houses):
    """CK3 invents a shield for every house. Use the dynasty's own where CK3 has drawn one."""
    chosen = set(re.findall(r"(?m)^(\w+) = ", read(ARMS.with_name("94_w20c_houses.txt"))))
    drawn = {r["dynasty"] for r in table("ck3_dynasties.csv") if r["arms"]}
    return "# Houses of CK3's own dynasties carry the dynasty's shield.\n" + "".join(
        f'{r["house"]} = {r["dynasty"]}\n' for r in houses if r["dynasty"] in drawn and r["house"] not in chosen)


def outputs(realms):
    """Every file this module owns. A test compares these with what is on disk."""
    rows = {r["id"]: r for r in table("people.csv")}
    everyone = {**rows, **{r["id"]: r for r in table("newcomers.csv")}}
    houses, dynasties = table("houses.csv"), table("dynasties.csv")
    own = [r for r in dynasties if not r["key"]]
    words = {r["house"]: r["name"] for r in houses}
    words |= {f'dynn_w20c_{r["dynasty"]}': r["name"] for r in own}
    words |= family_titles(rows, words)
    words |= {"nick_w20c_family_name": "[CHARACTER.GetHouse.GetBaseNameNoTooltip]",
              "nick_w20c_family_name_desc": "The family name of [CHARACTER.GetFirstNameNoTooltip]."}
    formats = {r["key"]: name_format(r["key"], r["ck3"]) for r in table("name_formats.csv")}
    yml = lambda pairs: "l_english:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in sorted(pairs.items()))
    return {
        **{path: rewrite(read(path), rows) for path in EDITED},
        NEWCOMERS: newcomers(realms),
        DYNASTIES: "\n".join(f'{r["dynasty"]} = {{\n\tname = "dynn_w20c_{r["dynasty"]}"\n\tculture = "{r["culture"]}"\n}}\n' for r in own),
        HOUSES: "\n".join(f'{r["house"]} = {{\n\tname = "{r["house"]}"\n\tdynasty = {r["dynasty"]}\n}}\n' for r in houses),
        ENGLISH: yml(words),
        ROOTS: yml({r["key"]: r["name"] for r in dynasties if r["key"]}),
        STANDING: standing(everyone),
        FORMATS: yml(formats),
        NICKNAME: "# Not a nickname to the player. It prints the bearer's family name.\nnick_w20c_family_name = {\n}\n",
        BIRTHS: BIRTH,
        ARMS: shields(houses),
        CARDS: cards(read(CARDS), rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    from .realms import build
    changed = 0
    for path, text in outputs(build()[1]).items():
        data = ("\ufeff" + text).encode()
        if not path.is_file() or path.read_bytes() != data:
            changed += 1
            print("changed", path.relative_to(ROOT).as_posix())
            if options.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    print(f"{changed} files {'written' if options.write else 'differ'}")


if __name__ == "__main__":
    main()

"""Who knows what on 1 January 1901 and 1929: one history/cultures file for every living culture.

    python -m tools.industry_history                        report
    python -m tools.industry_history --write                rewrite the history files and the two tables
    python -m tools.industry_history --scan "<game folder>" take CK3's own files over again after an update

data/industry/adoption.csv              one row for each people and innovation, with year and evidence
data/industry/peoples.csv               the people each culture follows
data/industry/evidence.csv              figures and sources for each people and start (for reading only)
data/industry/medieval_innovations.csv  what happens to each of CK3's own innovations
data/industry/medieval_tracks.csv       when the medieval eras came to each part of the world
data/industry/ck3_culture_history.csv   copy of CK3's own culture history (written by --scan)
data/industry/ck3_innovation_regions.csv  counties of the regions that lock an innovation (written by --scan)

In adoption.csv "basis" says what the mark rests on: a source, no checked source, or the floor,
which lifts every culture with land to four early innovations in 1901 and six in 1929. "year_from"
says where the year comes from: checked in the source, from memory, or estimated.

A year in adoption.csv stands for the middle of that year. Up to 1900 it counts for both
starts, from 1901 to 1928 for 1929 only. A date such as 1901.3.4 is taken as it stands.
The Late Industrial era is joined on the day after the tenth early innovation, and not
before 1870. Late innovations of a people with fewer than ten are held back.
"""
import argparse
import csv
import re
from datetime import date, timedelta
from pathlib import Path

from .script import blocks, read

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"
DATA = ROOT / "data/industry"
MAP = ROOT / "data/map"
HISTORY = MOD / "history/cultures"
PROVINCES = MOD / "history/provinces/00_w20c_consolidated_province_history.txt"
CULTURES_TABLE = ROOT / "human/IndustryCultures.csv"
COUNTIES_TABLE = ROOT / "human/IndustryCounties.csv"
STARTS = {1901: date(1901, 1, 1), 1929: date(1929, 1, 1)}
VANILLA_END = 1178                          # CK3's own files say nothing after this year
MEDIEVAL = ("culture_era_tribal", "culture_era_early_medieval", "culture_era_high_medieval", "culture_era_late_medieval")
EARLY_ERA, LATE_ERA = "culture_era_w20c_early_industrial", "culture_era_w20c_late_industrial"
ERAS = {MEDIEVAL[0]: 0, MEDIEVAL[1]: 843, MEDIEVAL[2]: 1050, MEDIEVAL[3]: 1200, EARLY_ERA: 1760, LATE_ERA: 1870}
EARLY = ("national_conscription", "rifled_arms", "breech_loading_artillery", "general_staff", "ironclad_steamers",
         "field_hospitals", "modern_arsenals",
         "steam_engine", "coke_iron", "factory_system", "railways", "electric_telegraph", "vaccination",
         "joint_stock_companies", "steam_press")
LATE = ("magazine_rifles", "machine_guns", "quick_firing_artillery", "field_signals", "trench_warfare", "aeroplanes", "tanks",
        "cheap_steel", "electric_power", "motor_car", "wireless", "mass_production", "compulsory_schooling",
        "central_banking", "chemical_industry")
PREFIX = "innovation_w20c_"
GATE = 10                                   # early innovations needed for the Late Industrial era
FLOOR = {1901: 4, 1929: 6}                  # least number of early innovations of a culture with land
REGION_SHARE, OWN_SHARE = 0.1, 0.4          # CK3's NCulture defines: a culture meets a region lock with either
SURE_SHARE = 0.5                            # asked of an innovation that CK3 itself did not give
SPANS = 5                                   # dates over which the missing innovations of an era are spread


def table(name, folder=DATA):
    with (folder / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def day(stamp):
    """A bare year means the middle of the year."""
    parts = tuple(map(int, stamp.split(".")))
    return date(*parts) if len(parts) == 3 else date(parts[0], 7, 1)


def stamp(d):
    return f"{d.year}.{d.month}.{d.day}"


def county_cultures():
    """county -> culture, read from the mod's own province history. It is the same at both starts."""
    home = {r["barony"]: r["county"] for r in table("ck3_baronies.csv", MAP)}
    base, dated, place = {}, {}, {}
    depth, county, province, when = 0, None, None, None
    for line in read(PROVINCES).splitlines():
        code, _, note = line.partition("#")
        if depth == 0:
            if not code.strip():
                named = re.search(r"\b([bc]_[\w\-'.]+)", note)
                if named:
                    county = home.get(named[1], county) if named[1][0] == "b" else named[1]
            opened = re.match(r"\s*(\d+)\s*=\s*\{", code)
            if opened:
                province = opened[1]
                place.setdefault(province, county)
        elif depth == 1:
            opened = re.match(r"\s*(\d+\.\d+\.\d+)\s*=\s*\{", code)
            if opened:
                when = day(opened[1])
        found = re.search(r"(?<!\S)culture\s*=\s*(\w+)", code)
        if found and depth == 1 and "{" not in code:
            base[province] = found[1]
        elif found and when <= STARTS[1901]:
            dated.setdefault(province, []).append((when, found[1]))
        elif found and when <= STARTS[1929]:
            raise ValueError(f"Province {province} changes culture in {when.year}; one file per culture no longer fits both starts")
        depth += code.count("{") - code.count("}")
    result = {}
    for province in base.keys() | dated.keys():
        culture = max(dated.get(province, ()), default=(None, base.get(province)))[1]
        if result.setdefault(place[province], culture) != culture:
            raise ValueError(f"{place[province]} has two cultures")
    return result


def adoption():
    """people -> innovation -> day it came into use."""
    result = {}
    for r in table("adoption.csv"):
        known = result.setdefault(r["people"], {})
        if r["innovation"] in known or r["innovation"] not in EARLY + LATE:
            raise ValueError(f"{r['people']}: {r['innovation']} is unknown or stands twice")
        known[r["innovation"]] = day(r["since"])
    return result


def industrial(marks):
    """Dates of the two eras and of every innovation, and the late ones that must wait."""
    early = {k: max(marks[k], date(1760, 1, 2)) for k in EARLY if k in marks}
    entries = {min(early.values()).replace(month=1, day=1): [EARLY_ERA]}
    for key, when in early.items():
        entries.setdefault(when, []).append(PREFIX + key)
    late = [k for k in LATE if k in marks]
    if len(early) < GATE:
        return entries, late
    joined = max(sorted(early.values())[GATE - 1] + timedelta(1), date(1870, 1, 1))
    while joined in entries:                # the day the era begins stays free of anything else
        joined += timedelta(1)
    entries[joined] = [LATE_ERA]
    for key in late:
        entries.setdefault(max(marks[key], joined + timedelta(1)), []).append(PREFIX + key)
    return entries, []


class Locks:
    """Which cultures may hold an innovation that CK3 ties to a region or a heritage."""

    def __init__(self, counties, heritage):
        self.heritage, self.counties = heritage, {}
        for county, culture in counties.items():
            self.counties.setdefault(culture, set()).add(county)
        self.regions = {r["innovation"]: set(r["counties"].split()) & counties.keys() for r in table("ck3_innovation_regions.csv")}

    def open(self, rule, culture, own=OWN_SHARE):
        kind, *keys = rule["lock"].split()
        if kind == "heritage":
            return self.heritage[culture] in keys
        if kind != "region":
            return False
        land, region = self.counties.get(culture, set()), self.regions[rule["innovation"]]
        inside = len(land & region)
        return bool(inside) and (inside / len(land) >= own or inside / len(region) >= REGION_SHARE)


def medieval(culture, own, track, rules, locks, until):
    """CK3's own entries that still fit, then everything missing, spread over the time of its era."""
    known, joins, entries = set(), {MEDIEVAL[0]: 0}, {}
    for when, era, keys in own:
        keep = [k for k in keys if rules[k]["rule"] == "all" or rules[k]["rule"] != "never" and
                culture not in rules[k]["not_for"].split() and locks.open(rules[k], culture)]
        if era:
            joins[era] = when.year
        entries[when] = [era] * bool(era) + keep
        known.update(keep)
    for era, name in zip(MEDIEVAL[1:], ("early", "high", "late")):
        if era not in joins:
            joins[era] = max(int(track[name]), VANILLA_END + 2, ERAS[era])
            entries.setdefault(date(joins[era], 1, 1), []).insert(0, era)
    complete = min(int(track["complete"]), until - 1)
    ends = {**{a: joins[b] for a, b in zip(MEDIEVAL, MEDIEVAL[1:])}, MEDIEVAL[3]: complete}
    for era in MEDIEVAL:
        missing = [k for k, r in rules.items() if r["era"] == era and r["rule"] == "all" and k not in known]
        first = max(joins[era], VANILLA_END) + 1
        last = max(ends[era], joins[MEDIEVAL[3]] if ends[era] <= first else 0)
        if last <= first or list(joins.values()) != sorted(set(joins.values())):
            raise ValueError(f"{culture}: no room for {era} before {last}; look at medieval_tracks.csv and the first industrial year")
        spans = min(SPANS, last - first)
        for i, key in enumerate(missing):
            entries.setdefault(date(first + (last - first) * (i * spans // len(missing)) // spans, 1, 1), []).append(key)
    for key, r in rules.items():
        if r["rule"] == "give" and key not in known and culture not in r["not_for"].split() and locks.open(r, culture, SURE_SHARE):
            entries.setdefault(date(max(int(r["since"]), joins[r["era"]] + 1), 1, 1), []).append(key)
    return entries


def render(culture, people, entries):
    lines = [f"# {people}. Written by tools/industry_history.py from data/industry. Change the tables there, not this file."]
    marks = {MEDIEVAL[1]: "Middle Ages", EARLY_ERA: "Early Industrial era", LATE_ERA: "Late Industrial era"}
    for when in sorted(entries):
        joins = [k for k in entries[when] if k in ERAS]
        found = [k for k in entries[when] if k not in ERAS]
        if not joins + found:
            continue
        lines += ["", *(f"# {marks[k]}" for k in joins if k in marks), f"{stamp(when)} = {{",
                  *(f"\tjoin_era = {k}" for k in joins), *(f"\tdiscover_innovation = {k}" for k in found), "}"]
    return "\n".join(lines) + "\n"


def histories():
    """culture -> text of its file, and people -> late innovations held back."""
    peoples, tracks = table("peoples.csv"), {r["medieval"]: r for r in table("medieval_tracks.csv")}
    rules = {r["innovation"]: r for r in table("medieval_innovations.csv")}
    locks = Locks(county_cultures(), {r["culture"]: r["heritage"] for r in peoples})
    own = {}
    for r in table("ck3_culture_history.csv"):
        own.setdefault(r["file"], []).append((day(r["date"]), r["era"], r["innovations"].split()))
    marks, texts, waiting = adoption(), {}, {}
    if len({r["culture"] for r in peoples}) != len(peoples) or {r["people"] for r in peoples} != marks.keys():
        raise ValueError("peoples.csv and adoption.csv must name the same peoples, and each culture once")
    for r in peoples:
        entries, waiting[r["people"]] = industrial(marks[r["people"]])
        base = own.get(r["culture"], own.get(r["heritage"], []))
        old = medieval(r["culture"], base, tracks[r["medieval"]], rules, locks, min(entries).year)
        texts[r["culture"]] = render(r["culture"], r["people"], {**old, **entries})
    return texts, {k: v for k, v in waiting.items() if v}


def state(text, year):
    """Eras and innovations of a history file on 1 January, as CK3 adds them up."""
    eras, known = [MEDIEVAL[0]], []
    for when, body in blocks(text):
        if day(when) <= STARTS[year]:
            for verb, key in re.findall(r"(\w+)\s*=\s*(\w+)", body):
                (eras if verb == "join_era" else known).append(key)
    return eras, known


def score(text, year):
    """(last era joined, early innovations, late innovations)"""
    eras, known = state(text, year)
    return eras[-1], sum(PREFIX + k in known for k in EARLY), sum(PREFIX + k in known for k in LATE)


def sheet(rows):
    import io
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


SHORT = {LATE_ERA: "Late Industrial", EARLY_ERA: "Early Industrial"}


def counts(texts):
    """The two tables for human/: every culture, and every county, at both starts."""
    counties, places = county_cultures(), {r["county"]: r for r in table("counties.csv", MAP)}
    land = {c: list(counties.values()).count(c) for c in texts}
    marks, by_culture = {}, []
    floors = {(r["people"], day(r["since"]).year <= 1900) for r in table("adoption.csv") if r["basis"] == "floor"}
    for r in sorted(table("peoples.csv"), key=lambda r: (r["people"], -land[r["culture"]], r["culture"])):
        marks[r["culture"]] = {}
        for y in STARTS:
            era, early, late = score(texts[r["culture"]], y)
            marks[r["culture"]].update({f"era_{y}": SHORT[era], f"early_{y}": early, f"late_{y}": late})
        lifted = (r["people"], True) in floors or (r["people"], False) in floors
        by_culture.append({"culture": r["culture"], "people": r["people"], "counties": land[r["culture"]], **marks[r["culture"]],
                           "lifted_to_the_floor": "yes" if lifted else ""})
    peoples = {r["culture"]: r["people"] for r in table("peoples.csv")}
    by_county = [{"county": c, "name_1901": places[c]["name_1901"], "owner_1901": places[c]["owner_1901"],
                  "name_1929": places[c]["name_1929"], "owner_1929": places[c]["owner_1929"], "culture": counties[c],
                  "people": peoples[counties[c]], **marks[counties[c]]} for c in sorted(counties)]
    return {CULTURES_TABLE: sheet(by_culture), COUNTIES_TABLE: sheet(by_county)}


def outputs():
    texts, _ = histories()
    return {**{HISTORY / f"{c}.txt": t for c, t in texts.items()}, **counts(texts)}


def scan(game):
    """Copy what the files above need from an installed game."""
    if not (game / "history/cultures").is_dir():
        raise ValueError("--scan needs the CK3 game folder")
    rows = []
    for path in sorted((game / "history/cultures").glob("*.txt")):
        for when, body in blocks(read(path)):
            entries = re.findall(r"(\w+)\s*=\s*(\w+)", body)
            if {verb for verb, _ in entries} - {"join_era", "discover_innovation"}:
                raise ValueError(f"{path.name} {when}: new kind of entry")
            rows.append({"file": path.stem, "date": when, "era": " ".join(k for v, k in entries if v == "join_era"),
                         "innovations": " ".join(k for v, k in entries if v != "join_era")})
    regions = {}
    for path in sorted((game / "map_data/geographical_regions").glob("*.txt")):
        regions.update(blocks(read(path)))
    chains = {r["county"]: set(r["chain"].split()) for r in table("ck3_counties.csv", MAP)}
    home, land, barony = {r["barony"]: r["county"] for r in table("ck3_baronies.csv", MAP)}, {}, None
    for path in sorted((game / "common/landed_titles").glob("*.txt")):
        for line in read(path).splitlines():
            code = line.partition("#")[0]
            named, number = re.search(r"\b(b_[\w\-'.]+)\s*=\s*\{", code), re.search(r"\bprovince\s*=\s*(\d+)", code)
            barony = named[1] if named else barony
            if number and barony in home:
                land[number[1]] = home[barony]

    def inside(name):
        found = set()
        for kind, body in blocks(regions[name]):
            items = set(body.split())
            if kind == "regions":
                found.update(*(inside(i) for i in items))
            elif kind == "counties":
                found |= items
            elif kind in ("duchies", "kingdoms", "empires"):
                found |= {c for c, chain in chains.items() if items & chain}
            elif kind == "provinces":
                found |= {land[i] for i in items if i in land}
        return found

    locked = [{"innovation": r["innovation"], "counties": " ".join(sorted(inside(r["lock"].split()[1])))}
              for r in table("medieval_innovations.csv") if r["rule"] != "never" and r["lock"].startswith("region ")]
    for name, found in (("ck3_culture_history.csv", rows), ("ck3_innovation_regions.csv", locked)):
        (DATA / name).write_text(sheet(found), encoding="utf-8", newline="\n")
        print(f"{name}: {len(found)} rows")


def report(texts, waiting):
    counties = list(county_cultures().values())
    for y in STARTS:
        scores = {c: score(t, y) for c, t in texts.items()}
        late = [c for c, s in scores.items() if s[0] == LATE_ERA]
        print(f"{y}: {len(late)} of {len(texts)} cultures and {sum(counties.count(c) for c in late)} of {len(counties)} counties "
              f"are in the Late Industrial era; median county {sorted(scores[c][1] for c in counties)[len(counties) // 2]} early innovations")
    for people, keys in waiting.items():
        print(f"{people}: fewer than {GATE} early innovations, so these wait: {', '.join(keys)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--scan", type=Path, metavar="GAME")
    args = parser.parse_args()
    if args.scan:
        scan(args.scan)
    texts, waiting = histories()
    if args.write:
        HISTORY.mkdir(parents=True, exist_ok=True)
        for path, text in outputs().items():
            path.write_text(text, encoding="utf-8-sig" if path.suffix == ".txt" else "utf-8", newline="\n")
    report(texts, waiting)


if __name__ == "__main__":
    main()

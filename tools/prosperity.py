"""How rich every county is on 1 January 1901 and 1929.

    python -m tools.prosperity            show averages, the richest counties and steep borders
    python -m tools.prosperity --write    work the county table and its guide out again

data/industry/prosperity.csv holds the value of every county. Packaging copies these numbers
into the title history, so the big history file stays as it is. Three tables lead to them:
prosperity_incomes.csv (income per head and industry of each country), prosperity_regions.csv
(which land belongs to which region, and its income against its country) and
prosperity_places.csv (cities, coalfields, ports, battlefields). To set a county by hand,
change its numbers in prosperity.csv and write "yes" under fixed. The tool then leaves it alone.
"""
import argparse
from collections import defaultdict
import csv
from math import log, sqrt
import re

from .validate import HUMAN, ROOT

FOLDER = ROOT / "data/industry"
MAP = ROOT / "data/map"
YEARS = (1901, 1929)
FIELDS = ("county", "name", "prosperity_1901", "prosperity_1929", "owner_1901", "owner_1929", "region", "fixed", "reason")
# A county of an average region: 5 + 76 x (half income, half industry). Income runs from 800 to
# 12,000 dollars of 2011 on a logarithmic scale. Industry is Bairoch's index, Britain in 1900 = 100.
FLOOR, SPAN = 5, 76
POOR, RICH, FULL_INDUSTRY = 800, 12000, 150
# Industry crowds together more than income: a region at twice the income has 2.8 times the industry.
CROWDING = 1.5
# Next to a much richer county of the same state, a quarter of what the gap exceeds 25 is added.
SLOPE, REACH = 25, .25
GUIDE = HUMAN / "Prosperity.txt"


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# The define TAX_AT_MAX_COUNTY_PROSPERITY. Its one home is the table of the economy.
TAX_AT_BEST = next(float(r["value"]) for r in table(FOLDER / "economy_defines.csv") if r["key"] == "TAX_AT_MAX_COUNTY_PROSPERITY")


def level(income, industry, relative=1.0):
    """The base value of a region, from the figures of its country and its own share of them."""
    money = log(max(income * relative, POOR) / POOR) / log(RICH / POOR)
    work = sqrt(industry * relative ** CROWDING / FULL_INDUSTRY)
    return FLOOR + SPAN * (min(money, 1.15) + work) / 2


def regions(counties):
    """county -> region. A county named by itself wins over the province it lies in."""
    provinces = defaultdict(list)
    for r in counties:
        provinces[f"{r['owner_1901']}:{r['unit_1901']}"].append(r["county"])
    single, whole = {}, {}
    for r in table(FOLDER / "prosperity_regions.csv"):
        for land in r["land"].split(" | "):
            target, keys = (whole, provinces[land]) if land in provinces else (single, ["c_" + land])
            for c in keys:
                if c in target:
                    raise ValueError(f"{land} stands in two regions, {target[c]['region']} and {r['region']}")
                target[c] = r
    unknown = set(single) - {r["county"] for r in counties}
    if unknown:
        raise ValueError(f"Unknown land {min(unknown)}")
    return {**whole, **single}


def draft():
    """Work every county out from the three tables. Rows marked as fixed keep their numbers."""
    counties = sorted(table(MAP / "counties.csv"), key=lambda r: r["county"])
    near = {r["county"]: r["neighbours"].split() for r in table(MAP / "ck3_counties.csv")}
    incomes = {r["key"]: r for r in table(FOLDER / "prosperity_incomes.csv")}
    places = {r["county"]: r for r in table(FOLDER / "prosperity_places.csv")}
    path = FOLDER / "prosperity.csv"
    old = {r["county"]: r for r in table(path)} if path.is_file() else {}
    region = regions(counties)
    if set(region) != {r["county"] for r in counties} or set(places) - set(region):
        raise ValueError(f"No region for {sorted({r['county'] for r in counties} - set(region))[:5]}, "
                         f"no county for {sorted(set(places) - set(region))[:5]}")
    base, value = {}, {}
    for y in YEARS:
        for c, r in region.items():
            i = incomes[r[f"income_{y}"]]
            base[c, y] = level(float(i[f"income_{y}"]), float(i[f"industry_{y}"]), float(r[f"relative_{y}"]))
            value[c, y] = base[c, y] + (int(places[c][f"points_{y}"]) if c in places else 0)
    owner = {(r["county"], y): r[f"owner_{y}"] for r in counties for y in YEARS}
    lift = {}
    for (c, y), v in value.items():
        best = max((n for n in near[c] if owner[n, y] == owner[c, y]), key=lambda n: (value[n, y], n), default=c)
        lift[c, y] = best, max(0, REACH * (value[best, y] - v - SLOPE))
    rows = []
    for r in counties:
        c = r["county"]
        names = r["name_1901"] if r["name_1901"] == r["name_1929"] else f"{r['name_1901']} / {r['name_1929']}"
        row = {"county": c, "name": names, "region": region[c]["region"], "fixed": "",
               **{f"owner_{y}": r[f"owner_{y}"] for y in YEARS}}
        kept = old.get(c, {})
        if kept.get("fixed"):
            row.update({k: kept[k] for k in ("prosperity_1901", "prosperity_1929", "fixed", "reason")})
        else:
            for y in YEARS:
                row[f"prosperity_{y}"] = str(max(1, min(100, round(value[c, y] + lift[c, y][1]))))
            reason = f"{region[c]['name']} {base[c, 1901]:.0f} and {base[c, 1929]:.0f}"
            if c in places:
                p = places[c]
                reason += f"; {p['kind']} {int(p['points_1901']):+d} and {int(p['points_1929']):+d}" + (f": {p['note']}" if p["note"] else "")
            shares = [f"{lift[c, y][1]:.0f} in {y}" for y in YEARS if round(lift[c, y][1])]
            if shares:
                reason += f"; richer neighbour +{' and '.join(shares)}"
            row["reason"] = reason
        rows.append({k: row[k] for k in FIELDS})
    return rows


def values():
    """year -> county -> prosperity, as packaged."""
    rows = table(FOLDER / "prosperity.csv")
    found = {y: {r["county"]: int(r[f"prosperity_{y}"]) for r in rows} for y in YEARS}
    if len(found[1901]) != len(rows):
        raise ValueError("A county stands twice in prosperity.csv")
    wrong = [c for y in YEARS for c, v in found[y].items() if not 0 <= v <= 100]
    if wrong:
        raise ValueError(f"{wrong[0]}: prosperity must lie between 0 and 100")
    return found


def render(history, found=None):
    """Give each county of the packaged title history two entries, one for each start.

    CK3's own files always give change_prosperity_level an entry of its own, often beside
    another one of the same date, so this does too. The effect sets the level: the entry of
    1929 replaces that of 1901. On a duchy or kingdom it would reach every county below and
    could overwrite theirs, so only counties get one."""
    found = found or values()
    left = set(found[1901])

    def fill(match):
        county = match[1]
        if county not in left:
            return match[0]
        left.discard(county)
        return match[0] + "".join(f"\t{y}.1.1 = {{ change_prosperity_level = {found[y][county]} }}\n" for y in YEARS)

    history = re.sub(r"(?m)^(c_\S+) = \{\n", fill, history)
    if left:
        raise ValueError(f"No title history for {min(left)}")
    return history


def factor(prosperity, best=TAX_AT_BEST):
    """How many times more tax a county pays than at prosperity 0.

    The bonus joins the sum with control, which takes 30 per cent off in the average county (measured)."""
    return 1 + best * prosperity / 100 / .7


def states():
    names = {r["id"]: r["name"].split(" (")[0].split(" / ")[0].split(" 1901")[0] for r in table(MAP / "registry.csv")}
    names.update(RUS="Russia / Soviet Union", DEU="Germany", CHN="China", NONE="No state", BGR="Bulgaria", EGY="Egypt",
                 BEL="Belgium", TIB="Tibet", SOK="Sokoto", BRN="Bornu", WAD="Wadai", DAR="Darfur", SAN="Sanusi lands",
                 SOM="Somali lands", SAA="Saar", DZG="Danzig", AUT="Austria", HUN="Hungary", ISL="Iceland", IRQ="Iraq",
                 YUG="Yugoslavia", CRT="Crete", SYR="Syria", LBN="Lebanon", PAL="Palestine", TRJ="Transjordan", YEM="Yemen",
                 KOR="Korea", MAR="Morocco", KHV="Khiva", BUK="Bukhara", ASR="Asir", MNG="Mongolia", TUV="Tannu Tuva",
                 HJN="Hejaz and Nejd", USA="Philippines (United States)")
    return names


HOME = {"GBR": ("GBR:England", "GBR:Scotland", "GBR:Wales", "GBR:Ireland", "GBR:Northern Ireland", "GBR:Isle of Man"),
        "FRA": "Department", "ITA": "Province of", "NLD": ("NLD:Gelderland", "NLD:Groningen", "NLD:North Holland", "NLD:Drenthe",
        "NLD:Friesland", "NLD:Limburg", "NLD:Utrecht", "NLD:Overijssel", "NLD:North Brabant", "NLD:Zeeland"),
        "JPN": ("Prefecture", "Hokkaido"), "DEU": None, "ESP": "Province", "PRT": "District"}


def at_home(unit, owner):
    """Is this the state itself, and not a colony? Decides only how the guide lists it."""
    marks = HOME.get(owner)
    if owner == "DEU":
        return "Africa" not in unit and "Togo" not in unit
    if marks is None:
        return True
    if "Algeria" in unit or "Protectorate of Morocco" in unit or owner == "FRA" and "French" in unit:
        return False
    return any(m.split(":")[-1] in unit for m in ([marks] if isinstance(marks, str) else marks))


def averages():
    """(state, year) -> values of its counties, with colonies on their own line."""
    found, names, groups = values(), states(), defaultdict(list)
    for r in table(MAP / "counties.csv"):
        for y in YEARS:
            o = r[f"owner_{y}"]
            name = names.get(o, o)
            if o in HOME and o != "DEU":
                name = {"GBR": "Britain", "FRA": "France", "ITA": "Italy", "NLD": "Netherlands", "JPN": "Japan", "ESP": "Spain",
                        "PRT": "Portugal"}[o] + ("" if at_home(r[f"unit_{y}"], o) else ", colonies")
            elif o == "DEU" and not at_home(r[f"unit_{y}"], o):
                name = "Germany, colonies"
            groups[name, y].append(found[y][r["county"]])
    return groups


def guide():
    """The page for the makers. It is written with the county table."""
    rows, found, groups = table(FOLDER / "prosperity.csv"), values(), averages()
    out = ["PROSPERITY OF THE COUNTIES", "1 January 1901 and 1 January 1929", "",
           "Every county starts with a prosperity between 0 and 100. It raises taxes,",
           "supply for armies and the speed of new innovations.", "",
           "How the numbers were made", "",
           "The base comes from the income per head of the country and from Bairoch's",
           "index of industry, both for each date. Each region then gets its own share,",
           "for example Lombardy 123 and Calabria 66 per cent of Italy in 1901. Cities,",
           "coalfields, ports, oil and plantations add points. Moors, mountains and",
           "battlefields lose some. The last column of data/industry/prosperity.csv",
           "says how each county came to its number. prosperity_incomes.csv and",
           "prosperity_regions.csv name the source of each figure, or say that it is",
           "an estimate.", "",
           "To change one county, edit its two numbers in prosperity.csv and write yes",
           "in the column fixed. To change a region, edit its table and run",
           "python -m tools.prosperity --write.", "",
           "Averages by state", "",
           "Tax is how many times more a county of average prosperity pays than one at",
           f"0, with TAX_AT_MAX_COUNTY_PROSPERITY at {TAX_AT_BEST:g}.", "",
           f"{'':26}{'1901':>22}{'1929':>22}", f"{'State':26}" + f"{'counties':>10}{'mean':>6}{'tax':>6}" * 2]
    for name in sorted({n for n, _ in groups}, key=lambda n: (-max(sum(groups[n, y]) / len(groups[n, y]) for y in YEARS if (n, y) in groups), n)):
        line = f"{name:26}"
        for y in YEARS:
            g = groups.get((name, y))
            line += f"{len(g):>10}{sum(g) / len(g):>6.0f}{factor(sum(g) / len(g)):>6.1f}" if g else f"{'-':>10}{'':>12}"
        out.append(line.rstrip())
    out.append(f"{'All':26}" + "".join(f"{len(rows):>10}{sum(found[y].values()) / len(rows):>6.0f}{factor(sum(found[y].values()) / len(rows)):>6.1f}" for y in YEARS))
    for y in YEARS:
        out += ["", f"The 40 richest counties in {y}", ""]
        best = sorted(rows, key=lambda r: (-int(r[f"prosperity_{y}"]), r["county"]))[:40]
        cells = [f"{int(r[f'prosperity_{y}']):>3}  {r['name'].split(' / ')[YEARS.index(y) if ' / ' in r['name'] else 0]}" for r in best]
        out += [f"{a:38}{b}".rstrip() for a, b in zip(cells[:20], cells[20:])]
    return "\n".join(out) + "\n"


def steep(gap=45):
    """Neighbours in one state that lie far apart."""
    found, rows = values(), {r["county"]: r for r in table(FOLDER / "prosperity.csv")}
    for r in table(MAP / "ck3_counties.csv"):
        for n in r["neighbours"].split():
            for y in YEARS:
                a, b = found[y][r["county"]], found[y][n]
                if a - b > gap and rows[r["county"]][f"owner_{y}"] == rows[n][f"owner_{y}"]:
                    yield y, r["county"], a, n, b


def write():
    rows = draft()
    with (FOLDER / "prosperity.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    GUIDE.write_bytes(("\ufeff" + guide()).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        write()
    print(guide())
    print("Neighbours of one state more than 45 apart")
    for y, a, i, b, j in sorted(steep()):
        print(f"  {y}  {a} {i}, {b} {j}")

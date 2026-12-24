"""Write human/MapReport.txt from the research tables, so the makers can overrule any border.

    python -m tools.map_report
"""
from collections import Counter, defaultdict

from .realms import DATA, HUMAN, LEFT_OUT, YEARS, build, table

HEAD = """MAP REPORT
The borders, names and disputes of 1 January 1901 and 1 January 1929

What this is

Every one of the 3,549 counties was checked for both dates: its name, who
governed it and the province it lay in. A second reader then checked each
region again. The full table is data/map/counties.csv, with a note for
every hard case. To overrule a border, change the owner there and tell us,
or mark this file with a line that begins with >>.

How disputes work in the game

De jure land now follows the real states. If a government truly claimed
land that it did not hold on the start date, that land is de jure its own,
so CK3 offers a de jure war. Nobody else gets one. A claim always covers a
whole county, so disputes over a village, an islet or a river bank are
listed below but left out of the game.

The pictures in human/maps show the result. Stripes mark claimed land, in
the colour of the claimant.

Counties cut by a real border go to the state that held most of the land,
or the capital. Danzig, Kuwait and Doha stand for their states although
their counties are larger than they were.
"""


def wrap(text, indent="  "):
    line, out = indent, []
    for word in text.split():
        if len(line) + len(word) > 76 and line.strip():
            out.append(line.rstrip())
            line = indent
        line += word + " "
    return "\n".join([*out, line.rstrip()])


def main():
    atlas, years = build()
    state = {r["id"]: r["name"].split(" (")[0].split(" / ")[0] for r in table("registry.csv")}
    state.update(GBR="Britain", FRA="France", DEU="Germany", CHN="China", AUH="Austria-Hungary",
                 NONE="local rulers", SOK="Sokoto", BRN="Bornu", SOM="Somali rulers", SAN="the Sanusi order",
                 TIB="Tibet", BGR="Bulgaria", EGY="Egypt", YUG="Yugoslavia", SAA="the Saar", BRN_="")
    rows = {}
    for path in sorted((DATA / "review").glob("*_dispute_review.csv")):
        for r in table(f"review/{path.name}"):
            rows[r["id"]] = r
    out = [HEAD]
    for year in YEARS:
        r = years[year]
        name = lambda c: atlas.counties[c][f"name_{year}"]
        who = lambda o: ("Soviet Union" if year == 1929 else "Russia") if o == "RUS" else state[o]
        groups = defaultdict(list)
        for c, claimant, holder, i in r.contested:
            groups[claimant, holder, i].append(c)
        out.append(f"\n{year}: DISPUTES IN THE GAME\n")
        for (claimant, holder, i), cs in sorted(groups.items(), key=lambda g: (who(g[0][0]), who(g[0][1]))):
            places = ", ".join(sorted(map(name, cs))[:14]) + (f" and {len(cs) - 14} more" if len(cs) > 14 else "")
            if holder == "TIB" and year == 1901:
                places += " (inside the Qing realm already)"
            out += [f"{who(claimant)} claims from {who(holder)}   [{i}]", wrap(places), wrap(rows[i]["reason"]), ""]
        out.append(f"\n{year}: CHECKED AND LEFT OUT\n")
        used = {i for *_, i in r.contested}
        for i, x in sorted(rows.items()):
            if x["year"] != str(year) or i in used or x["verdict"] == "dejure" and i not in LEFT_OUT:
                continue
            what = "second claimant" if x["verdict"] == "claim" else f"{x['coverage']}, {x['kind']}"
            out += [f"{who(x['claimant'])} and {who(x['holder'])}   [{i}, {what}]", wrap(x["reason"]), ""]
    changed = Counter()
    for r in atlas.counties.values():
        changed["owner"] += r["owner_1901"] != r["owner_1929"]
        changed["name"] += r["name_1901"] != r["name_1929"]
        changed["low"] += "low" in (r["conf_1901"], r["conf_1929"])
    out.append(f"\nIN NUMBERS\n\nCounties that changed state between the starts: {changed['owner']}\n"
               f"Counties that changed name: {changed['name']}\n"
               f"Counties where the evidence is thin on at least one date: {changed['low']}\n"
               f"Counties in dispute: {len(years[1901].contested)} in 1901, {len(years[1929].contested)} in 1929\n")
    (HUMAN / "MapReport.txt").write_bytes(("\ufeff" + "\n".join(out).rstrip() + "\n").encode())
    print(len(rows), "disputes reviewed,", sum(len({i for *_, i in y.contested}) for y in years.values()), "in the game")


if __name__ == "__main__":
    main()

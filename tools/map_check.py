"""Walk the written title history as CK3 does and compare it with the research tables."""
import csv

from .realms import DATA, STATELESS, TITLES, YEARS, table
from .script import blocks, read, scalar

NONE = {"holder": "0", "liege": "0", "de_jure_liege": "0"}


def history():
    """Each title's fields on both dates. An earlier entry lasts until it is replaced."""
    result = {}
    for key, body in blocks(read(TITLES)):
        now, dated = dict(NONE), {}
        # Other dates only say since when a ruler has been there.
        entries = {int(stamp[:4]): entry for stamp, entry in blocks(body) if stamp in ("1901.1.1", "1929.1.1")}
        for year in YEARS:
            if year in entries:
                now.update({f: scalar(entries[year], f) for f in NONE if scalar(entries[year], f)})
            dated[year] = dict(now)
        result[key] = dated
    return result


def check(titles, year):
    """Return counties outside their researched state, and lords who answer to two others."""
    states = {r["title"]: r["owner"] for r in table("states.csv") if r["year"] in ("both", str(year))}
    held = {}
    for t, dated in titles.items():
        if t[0] != "b" and dated[year]["holder"] != "0":
            held.setdefault(dated[year]["holder"], []).append(t)
    overlord, split = {}, []
    for person, owned in held.items():
        above = set()
        for t in owned:
            liege = titles[t][year]["liege"]
            above.add("0" if liege == "0" else titles[liege][year]["holder"])
        above -= {person}
        real = above - {"0"}
        if len(real) > 1 or (real and "0" in above and any(t[0] in "hek" for t in owned if titles[t][year]["liege"] == "0")):
            split.append((person, owned[:6], sorted(above)))
        overlord[person] = min(real) if real else "0"
    vacant = [(t, d[year]["liege"]) for t, d in titles.items()
              if d[year]["holder"] != "0" and d[year]["liege"] != "0" and titles[d[year]["liege"]][year]["holder"] == "0"]
    wrong = []
    for r in table("counties.csv"):
        person, found, seen = titles[r["county"]][year]["holder"], [], set()
        while person != "0" and person not in seen:
            seen.add(person)
            found += [states[t] for t in held.get(person, ()) if t in states]
            person = overlord.get(person, "0")
        owner = r[f"owner_{year}"]
        if (found if owner in STATELESS else owner not in found):
            wrong.append((r["county"], owner, found))
    return wrong, split, vacant


def realm(titles, year):
    """Map each landholder to the person at the top of their realm."""
    above = {}
    for t, dated in titles.items():
        e = dated[year]
        if t[0] != "b" and e["holder"] != "0" and e["liege"] != "0":
            lord = titles[e["liege"]][year]["holder"]
            if lord != e["holder"]:
                above[e["holder"]] = lord

    def top(person):
        seen = set()
        while person in above and person not in seen:
            seen.add(person)
            person = above[person]
        return person
    return top


def grounds(titles, year):
    """Every county that gives somebody outside its realm a de jure reason for war."""
    top, found = realm(titles, year), []
    for r in table("counties.csv"):
        c, seen = r["county"], set()
        ruler, title = top(titles[c][year]["holder"]), titles[c][year]["de_jure_liege"]
        while title != "0" and title not in seen:
            seen.add(title)
            holder = titles[title][year]["holder"]
            if holder != "0" and top(holder) != ruler:
                found.append((c, title, top(holder)))
                break
            title = titles[title][year]["de_jure_liege"]
    return found


def unwanted(titles, year, contested):
    """Reasons for war that no researched dispute explains."""
    states = {r["owner"]: r["title"] for r in table("states.csv") if r["year"] in ("both", str(year))}
    top = realm(titles, year)
    allowed = {(c, top(titles[states[o]][year]["holder"])) for c, o in contested}
    return [(c, t, person) for c, t, person in grounds(titles, year) if (c, person) not in allowed]


if __name__ == "__main__":
    data = history()
    from .realms import build
    _, years = build()
    for y in YEARS:
        wrong, split, vacant = check(data, y)
        print(y, "counties outside their state", len(wrong), wrong[:20])
        print("  lords with two overlords", len(split), split[:8])
        print("  lieges that nobody holds", len(vacant), vacant[:12])
        reasons = grounds(data, y)
        stray = unwanted(data, y, [(c, a) for c, a, _, _ in years[y].contested])
        print("  counties giving a neighbour a de jure war", len(reasons), "| not explained by a real dispute", len(stray), stray[:25])
        print("  disputes with no effect", len({c for c, *_ in years[y].contested} - {c for c, *_ in reasons}),
              sorted({(c, a) for c, a, *_ in years[y].contested if c not in {q for q, *_ in reasons}})[:20])

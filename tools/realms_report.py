"""Write human/Realms.txt: who rules what, who follows, who is bound to whom.

    python -m tools.realms_report --write
"""
import argparse
from collections import defaultdict
import csv

from .people import table as persons
from .people_report import wrap
from .realms import ROOT, YEARS, build, table as map_table
from .succession import PARKED, bench, rules, table

OUT = ROOT / "human/Realms.txt"
RULE = {"men": "Eldest son, then the nearest men of the house", "any": "Sons before daughters", "house": "The house chooses among its men",
        "eldest": "The oldest man of the house", "office": "Elected", "sent": "Appointed", "reborn": "Reincarnation"}


def phrase(r):
    name = ("the " if r["the"] else "") + r["name"]
    return f"{r['realm']} of {name}" if r["realm"] else r["name"]


def date(text):
    months = "January February March April May June July August September October November December".split()
    y, m, d = text.split(".")
    return f"{int(d)} {months[int(m) - 1]} {y}"


def render():
    atlas, years = build()
    who = {r["id"]: r["name"] for r in persons("people.csv") + persons("newcomers.csv")}
    found = rules(years)
    forms = {(r["title"], r["year"]): r for r in map_table("forms.csv")}
    place = {r["county"]: r for r in map_table("counties.csv")}
    with (ROOT / "data/realms/accessions.csv").open(encoding="utf-8", newline="") as f:
        since = {(r["place"], int(r["year"])): r["since"] for r in csv.DictReader(f)}
    people = bench()
    pacts = table("pacts.csv")
    ends = {(r["title"], int(r["year"])): date(r["term_end"]) for r in table("succession.csv") if r["term_years"] and r["term_end"]}
    kinds = lambda k: sum(r["kind"] == k for r in pacts)
    lords = {y: sum(n.row["holder"] != "" for n in r.plan.nodes) for y, r in years.items()}
    out = ["THE WARS OF THE 20TH CENTURY\nStates, provinces, succession and alliances on 1 January 1901 and 1929\n\n",
           wrap(f"Every state is divided into its real provinces. {lords[1901]} of them have their real governor or prince in "
                f"1901 and {lords[1929]} in 1929. Where history left no name we could trust, a nameless local lord stands in.", ""), "\n",
           wrap("Every ruler has held his title since his real accession, so Franz Joseph starts as an old hand and Alfonso "
                "XIII as a boy with fourteen years on the throne. The British Crown is the one exception, because "
                "everything that touches Parliament is on hold.", ""),
           "\nHOW POWER PASSES\n\n",
           wrap("A president is elected for his real term from the politicians of the day. His family has no claim. "
                "Crowns follow the rule of their own house. A governor who dies or retires is replaced by a new official. "
                "The British and Irish constitutions are as they were.", ""),
           "\nALLIANCES\n\n",
           wrap(f"{kinds('alliance')} alliances are in force at the start and outlive the men who signed them. They end when the "
                f"partners fight each other. In {sum(r['kind'] == 'guarantee' and r['defends'] == 'yes' for r in pacts)} cases a power "
                "comes to help when the state it protects is attacked, listed as Defence. The other pledges, friendships and quarrels change opinions only.", "")]
    for y, r in years.items():
        out.append(f"\n\n{y}\n{'=' * 4}\n")
        top = {t: o for o, t in r.top.items()}
        name = lambda t: forms[t, str(y)]["name"] if (t, str(y)) in forms else {"e_britannia": "British Empire", "k_ireland": "Irish Free State"}.get(t, t)
        out.append("\nPacts in force\n")
        for kind, label in (("alliance", "Alliance"), ("guarantee", "Protection"), ("entente", "Friendship"), ("rivalry", "Quarrel")):
            for p in pacts:
                if p["year"] == str(y) and p["kind"] == kind:
                    label = "Defence" if p["defends"] == "yes" else label
                    out.append(wrap(f"{label}: {name(p['title_a'])} and {name(p['title_b'])}. {p['name']}."))
        for t in sorted(top, key=name):
            owner, holder = top[t], r.holder[t]
            form = forms.get((t, str(y)))
            out.append(f"\n{phrase(form) if form else name(t)}\n")
            start = since.get((t, y))
            seat = r.seats.get(t)
            text = f"{form['ruler'] + ' ' if form else ''}{who.get(holder, 'nobody')}" + (f", since {date(start)}" if start else "")
            if seat:
                text += f". Capital: {place[seat][f'name_{y}']}" if f"name_{y}" in place[seat] else ""
            out.append(wrap(text + "."))
            if (t, y) in found and t not in PARKED:
                kind, term, heirs = found[t, y]
                line = RULE[kind] + (f" every {term} years" if term and term != "1" else " every year" if term else "") + "."
                if term and (t, y) in ends:
                    line += f" This term ended on {ends[t, y]}."
                names = [who[h] for h in heirs if h in who]
                if kind == "office":
                    # First those who really held it later, in order, then the other serious contenders.
                    rows = sorted(people.get((t, y), ()), key=lambda p: (p[3][-1] if p[3] else (9999,), p[1]))
                    later = [f"{who[p[0]]} ({', '.join(f'{a}-{b}' if a != b else str(a) for a, b in p[3])})" for p in rows if p[3] and p[0] != holder]
                    names = later + [who[p[0]] for p in rows if not p[3] and p[4] > 1 and p[0] != holder]
                if names:
                    line += (" Who can win, with the years they really held it: " if kind == "office" else " Next: ") + ", ".join(names) + "."
                out.append(wrap(line))
            nodes = [n for n in r.plan.nodes if n.owner == owner and n.ruler and n.ruler != holder]
            below = defaultdict(list)
            for n in nodes:
                below[id(n.parent) if n.parent in nodes else 0].append(n)

            def show(key, depth):
                for n in sorted(below[key], key=lambda n: n.row["name"]):
                    out.append(wrap(f"{phrase(n.row)}: {n.row['ruler']} {who.get(n.ruler, '?')}", "    " + "  " * depth))
                    show(id(n), depth + 1)
            show(0, 0)
    return "".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    text = render()
    if parser.parse_args().write:
        OUT.write_bytes(("\ufeff" + text).encode())
    print(len(text.splitlines()), "lines")

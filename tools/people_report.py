"""Write human/Rulers.txt from the tables in data/people and data/map.

    python -m tools.people_report --write
"""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import textwrap

from .people import ROOT, YEARS, table

OUT = ROOT / "human/Rulers.txt"
LEGACY = {"blood": "Blood", "warfare": "Warfare", "law": "Law", "guile": "Guile",
          "erudition": "Erudition", "glory": "Glory", "kin": "Kin"}


def states(name):
    with (ROOT / "data/map" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def legacies(text):
    """glory_legacy_1 glory_legacy_2 kin_legacy_1 becomes Glory 2, Kin 1."""
    best = {}
    for perk in text.split():
        track, _, step = perk.partition("_legacy_")
        best[track] = step
    return ", ".join(f"{LEGACY[t]} {n}" for t, n in best.items())


def wrap(text, indent="  "):
    return textwrap.fill(text, 78, initial_indent=indent, subsequent_indent=indent) + "\n"


def phrase(r):
    article = "the " if r["the"] else ""
    return f"{r['realm']} of {article}{r['name']}" if r["realm"] else f"The {r['name']}"


def render():
    people, fresh = table("people.csv"), table("newcomers.csv")
    houses = {r["house"]: r for r in table("houses.csv")}
    owner = {r["id"]: r["name"].split(" (")[0].split(" / ")[0] for r in states("registry.csv")}
    shared = {r["dynasty"] for r in table("ck3_dynasties.csv")}
    attached = [r for r in people + fresh if r["house"] and houses[r["house"]]["dynasty"] in shared]
    out = ["THE WARS OF THE 20TH CENTURY\nRulers, families and key figures of 1901 and 1929\n\n",
           wrap(f"This is the result of the sweep of the world's rulers. It covers the {len(people)} named people already "
                f"in the mod and {len(fresh)} new ones. Every person has a real family name, traits and skills from the "
                "historical record, and a source in data/people.", ""), "\n",
           wrap(f"{len(attached)} people belong to dynasties that CK3 already had. Alfonso XIII is House Bourbon of the "
                "Bourbon dynasty, and Wilhelm II is House Hohenzollern. The others head families of their own.", ""),
           "\nHOW THE RATINGS WORK\n\n",
           wrap("Splendor runs from 3 to 9 at the start. It stands for how far a family's name carries. Legacies are the "
                "family perks CK3 sells for renown, given here for what a family had already become known for. A family "
                "that lost its throne keeps its name but has a small reserve of renown. These are game judgements, and "
                "they are easy to change in data/people/standing.csv.", ""),
           "\nTHE GREAT FAMILIES\n"]
    for r in table("standing.csv"):
        line = "   ".join(f"{y}: {r[f'splendor_{y}']}" + (f" ({legacies(r[f'legacies_{y}'])})" if r[f"legacies_{y}"] else "")
                          for y in YEARS if r[f"splendor_{y}"])
        out.append(f"\n{r['label']}\n" + wrap(line) + wrap(r["reason"] + "."))
    for y in YEARS:
        out.append(f"\n\nNEW FIGURES IN {y}\n\n" + wrap("Each lives at the court of the ruler or governor named.", ""))
        courts = defaultdict(list)
        for r in fresh:
            if r[f"court_{y}"]:
                courts[owner[r[f"court_{y}"].split()[0]]].append(r["name"])
        for state in sorted(courts):
            out.append(f"\n{state}\n" + wrap(", ".join(sorted(courts[state]))))
    out.append("\n\nWHAT THE STATES ARE CALLED\n\n" + wrap("These are the English names of the time, with the ruler's style.", ""))
    for y in YEARS:
        out.append(f"\n{y}\n")
        for r in sorted((r for r in states("forms.csv") if r["year"] == str(y)), key=lambda r: r["name"]):
            out.append(f"  {phrase(r):<52}{r['ruler']}\n")
    return "".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    text = render()
    if parser.parse_args().write:
        OUT.write_bytes(("\ufeff" + text).encode())
    print(len(text.splitlines()), "lines")

"""Build the political map of 1901 and 1929 from the researched tables in data/map.

    python -m tools.realms            report what would change
    python -m tools.realms --write    rewrite the title history, place names and rulers

counties.csv says who governed each county. This module gives every state one
top title, regroups CK3's duchies and kingdoms inside the real borders, and
then lays the disputes that were open on each date over the de jure map.
It always starts from base_titles.csv, so running it twice changes nothing.
"""
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
from pathlib import Path
import re
import unicodedata

from . import forms, people as roster, provinces
from .script import blocks, read, scalar
from .validate import HUMAN, RANK, ROOT, SOURCE

DATA = ROOT / "data/map"
MOD = SOURCE / "mod"
TITLES = MOD / "history/titles/00_w20c_consolidated_title_history.txt"
RULERS = MOD / "history/characters/04_w20c_map_rulers.txt"
CUSTOM = MOD / "common/landed_titles/04_w20c_states.txt"
PROVINCES = MOD / "common/landed_titles/05_w20c_provinces.txt"
SEATS = HUMAN / "ProvinceSeats.csv"
PLACES = MOD / "localization/english/w20c_places_l_english.yml"
YEARS = (1901, 1929)
# Parliament reads the shape of these realms. Only Oriel moves, in 1929.
ISLES = {"e_britannia", "k_scotland", "k_ireland", "k_wales", "d_cornwall"}
NORTHERN = {"c_orkney", "c_shetland", "d_northern_isles"}      # CK3 files them under Norway
UNFROZEN = {(1929, "c_oriel")}
# Ladakh was the Maharaja of Kashmir's, and the Beja country part of the Sudan.
JOINED = {"k_maryul": "k_kashmir", "k_blemmyia": "k_nubia"}
# People without a state: each local group keeps its own chief.
STATELESS = {"NONE", "SOM"}
# Church offices whose medieval overlord has no modern successor.
OFFICES = {"k_papal_state": ("ITA", "ITA"), "e_west_slavia": ("DEU", "DEU"), "e_maghreb": ("EGY", "EGY"),
           "e_arabia": ("OTT", "EGY"), "k_badajoz": ("ESP", "ESP")}
# Real in some papers, too thin for a war. See human/MapReport.txt.
LEFT_OUT = {"R02-13", "R05-12", "R05-18a", "R05-18b", "R06-N14"}


def table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def seats():
    with (HUMAN / "RealmSeats.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def rank(title):
    return RANK.index(title[0])


@dataclass
class Atlas:
    """The inputs that both years share."""
    chain: dict = field(default_factory=dict)      # county -> CK3's own duchy, kingdom, empire
    near: dict = field(default_factory=dict)
    size: dict = field(default_factory=dict)
    place: dict = field(default_factory=dict)
    counties: dict = field(default_factory=dict)
    parent: dict = field(default_factory=dict)     # CK3's own nesting above the county
    people: dict = field(default_factory=dict)     # ruler name -> character id
    baronies: dict = field(default_factory=dict)
    capital: dict = field(default_factory=dict)
    base: dict = field(default_factory=dict)

    @classmethod
    def load(cls):
        a = cls()
        for r in table("ck3_counties.csv"):
            a.chain[r["county"]] = r["chain"].split()
            a.near[r["county"]] = r["neighbours"].split()
            a.size[r["county"]] = int(r["size"])
            a.place[r["county"]] = int(r["x"]), int(r["y"])
            for low, high in zip(a.chain[r["county"]], a.chain[r["county"]][1:]):
                if low not in JOINED:
                    a.parent[low] = JOINED.get(high, high)
        a.counties = {r["county"]: r for r in table("counties.csv")}
        a.people = {r["name"]: r["id"] for r in table("people.csv")}
        a.baronies = {r["barony"]: r["county"] for r in table("ck3_baronies.csv")}
        with (ROOT / "data/baronies.csv").open(encoding="utf-8", newline="") as f:
            a.capital = {r["managed_by"]: r["barony"] for r in csv.DictReader(f) if r["managed_by"].startswith("c_")}
        for r in table("base_titles.csv"):
            a.base[r["title"]] = {y: {k: r[f"{k}_{y}"] for k in ("holder", "liege", "dejure")} for y in YEARS}
        for key, _ in blocks(read(CUSTOM)):
            a.base[key] = {y: dict.fromkeys(("holder", "liege", "dejure"), "0") for y in YEARS}
        return a


def frozen_land(atlas, year):
    """The titles that Parliament reads."""
    frozen = {c for c, up in atlas.chain.items() if up and up[-1] in ISLES and (year, c) not in UNFROZEN}
    frozen |= {t for c in list(frozen) for t in atlas.chain[c]} | NORTHERN
    # Parliament's own duchies differ from CK3's. Keep whatever those counties use.
    for t in list(frozen):
        while t in atlas.base:
            frozen.add(t)
            t = next((up for up in (atlas.base[t][year]["dejure"], atlas.base[t][year]["liege"]) if up and up != "0"), None)
    return frozen - {t for t in frozen if t[0] == "c" and (year, t) in UNFROZEN}


def planned(atlas, year):
    """The real provinces of one date, with a title for each."""
    states = [r for r in table("states.csv") if r["year"] in ("both", str(year))]
    tops = {r["owner"]: r["title"] for r in states}
    worn = {r["title"] for r in table("forms.csv") if r["year"] == str(year)} - set(tops.values())
    crowns = {atlas.base[t][year]["holder"]: t for t in sorted(worn) if atlas.base[t][year]["holder"].startswith("13")}
    thrones = {r["title"]: r[f"county_{year}"] for r in seats()}
    return provinces.Plan(atlas, year, table("provinces.csv"), tops, crowns, thrones, frozen_land(atlas, year), STATELESS,
                          {t for t in atlas.base if t.startswith("d_w20c_")} | set(JOINED))


class Realms:
    """One start date."""

    def __init__(self, atlas, year, plan):
        self.a, self.year, self.plan = atlas, year, plan
        self.owner = {c: r[f"owner_{year}"] for c, r in atlas.counties.items()}
        self.group = {c: (o, atlas.counties[c][f"local_{year}"]) if o in STATELESS else (o, "")
                      for c, o in self.owner.items()}
        self.holder = {t: b[year]["holder"] or "0" for t, b in atlas.base.items()}
        self.states = {r["owner"]: r for r in table("states.csv") if r["year"] in ("both", str(year))}
        self.top = {o: s["title"] for o, s in self.states.items()}
        self.reserved = {t: o for o, t in self.top.items()}
        self.frozen = frozen_land(atlas, year)
        self.titled = {t for n in plan.nodes for t in (n.title, n.core) if t}
        self.group.update({c: (n.owner, n.slug) for c, n in plan.of.items()})
        # Religious offices, noble houses and other titles without land stay as they are.
        self.land = set(atlas.chain) | {t for up in atlas.chain.values() for t in up} | set(self.reserved)
        self.seats = {r["title"]: r[f"county_{year}"] for r in seats() if r[f"county_{year}"]}
        self.offices = {t for t in atlas.base if t[0] in "hekd" and t not in self.land and t not in self.seats
                        and not re.match(r"[kd]_w20c_", t)}
        self.fresh = []
        self.regroup()
        self.assign()
        self.lieges()
        self.disputes()

    # --- de jure as it really was -------------------------------------------------

    def leading(self, members, key):
        """The state holding most of a duchy or kingdom, by county and then by land."""
        votes = Counter()
        for c in members:
            votes[key(c)] += 1 + self.a.size[c] / 1e7
        return votes.most_common(1)[0][0] if votes else None

    def regroup(self):
        a, own = self.a, self.owner
        by_duchy = defaultdict(list)
        for c, up in a.chain.items():
            by_duchy[up[0] if up else None].append(c)
        self.parent = dict(a.parent)
        kings = {n.title for n in self.plan.nodes if n.rank == 2}
        self.lead = {d: self.leading(cs, own.get) for d, cs in by_duchy.items() if d}
        for t, o in self.reserved.items():
            if t[0] == "d":
                self.lead[t] = o
        self.duchy = {}
        for n in self.plan.nodes:
            d = n.title if n.rank == 3 else n.core
            if d:
                self.lead[d] = n.owner
                self.duchy.update(dict.fromkeys(sorted(n.land), d))
                up = Counter(a.chain[c][1] for c in sorted(n.land) if len(a.chain[c]) > 1).most_common(1)
                natural = JOINED.get(a.parent.get(d) or (up[0][0] if up else ""), a.parent.get(d) or (up[0][0] if up else ""))
                lord = n.title if n.rank == 2 else n.parent.title if n.parent and n.parent.rank == 2 else natural
                if lord in kings and (n.rank == 2 or n.parent and n.parent.title == lord) or lord and lord not in kings:
                    self.parent[d] = lord
                else:
                    self.parent.pop(d, None)
            if n.rank == 2 and n.title not in self.parent:
                up = Counter(a.chain[c][2] for c in sorted(n.whole()) if len(a.chain[c]) > 2).most_common(1)
                if up:
                    self.parent[n.title] = up[0][0]
        for d, cs in by_duchy.items():
            for c in cs:
                if d and own[c] == self.lead[d] and c not in self.plan.of and d not in self.titled:
                    self.duchy[c] = d
        # A county on the wrong side of a border joins a duchy of its own state.
        for _ in range(12):
            loose = [c for c in a.chain if c not in self.duchy]
            moves = {}
            for c in sorted(loose):
                options = Counter()
                for i, n in enumerate(a.near[c]):
                    if n in self.duchy and own[n] == own[c] and self.lead[self.duchy[n]] == own[c]:
                        same = len(a.chain[n]) > 1 and a.chain[c][1:2] == a.chain[n][1:2]
                        options[self.duchy[n]] += (12 - i) + 6 * same
                if options:
                    moves[c] = min(options, key=lambda d: (-options[d], d))
            if not moves:
                break
            self.duchy.update(moves)
        # Islands and exclaves go to the nearest one, or to an empty duchy close by.
        used = set(self.duchy.values())
        for c in sorted(a.chain):
            if c in self.duchy:
                continue
            o, top = own[c], self.top.get(own[c])
            if top and top[0] == "d":
                d = top
            else:
                choices = [d for d in used if self.lead.get(d) == o and d not in self.reserved]
                if o in STATELESS:
                    choices = [d for d in choices if self.distance(c, by_duchy[d]) < 400]
                if not choices:
                    continue        # a stateless area; the power that claimed it supplies one below
                d = min(choices, key=lambda d: (self.distance(c, by_duchy[d]), d))
                self.lead[d] = o
            self.duchy[c] = d
            used.add(d)
        members = defaultdict(list)
        for c, d in self.duchy.items():
            members[d].append(c)
        self.members = members
        # Kingdoms, then empires, by the same rule. A reserved title is the state itself.
        kingdoms = defaultdict(list)
        for d in members:
            k = self.parent.get(d)
            if k and k[0] == "k":
                kingdoms[k].append(d)
        self.kinglead = {k: self.reserved.get(k) or self.leading([c for d in ds for c in members[d]], own.get)
                         for k, ds in kingdoms.items()}
        self.kinglead.update({n.title: n.owner for n in self.plan.nodes if n.rank == 2 and n.title in kingdoms})
        # A crown with a real wearer belongs to the state around his seat.
        for k, c in self.seats.items():
            if k in self.kinglead and k not in self.reserved and k not in self.titled and self.holder.get(k, "0")[:2] == "13":
                self.kinglead[k] = own[c]
        self.kingland = {k: [c for d in ds if self.lead[d] == self.kinglead[k] for c in members[d]] for k, ds in kingdoms.items()}
        empires = defaultdict(list)
        for k, o in self.kinglead.items():
            e = self.parent.get(k)
            if e and e[0] == "e":
                empires[e].append(k)
        self.emplead = {e: self.reserved.get(e) or Counter(self.kinglead[k] for k in ks).most_common(1)[0][0]
                        for e, ks in empires.items()}
        self.empland = {e: [c for k in ks for c in self.kingland[k]] for e, ks in empires.items()}
        # CK3 rejects a de jure link that skips a rank. Every step goes up by one.
        self.dejure = dict(self.duchy)
        for d, cs in members.items():
            k = self.parent.get(d)
            o = self.lead[d]
            natural = k and k[0] == "k" and self.kinglead.get(k) == o and (k not in self.reserved or self.top[o] == k)
            top = self.top.get(o, "")
            self.dejure[d] = k if natural and top[:1] in ("e", "h") and k not in self.reserved else self.lift(d, o, cs)
        for k, cs in self.kingland.items():
            e = self.parent.get(k)
            o = self.kinglead[k]
            natural = self.top.get(o, "")[:1] == "h" and e and self.emplead.get(e) == o and e not in self.reserved
            self.dejure[k] = e if natural else self.lift(k, o, cs)
        for e, o in self.emplead.items():
            self.dejure[e] = self.top[o] if self.top.get(o, "")[:1] == "h" and e not in self.reserved else None
        for o, t in self.top.items():
            lord = self.states[o]["overlord"]
            self.dejure[t] = self.top[lord] if lord == "CHN" else None
        for t in self.frozen:
            self.dejure[t] = self.a.base[t][self.year]["dejure"].replace("0", "") or None if t in a.base else None
        self.real = dict(self.dejure)

    def distance(self, c, others):
        """How far a county lies from the nearest of some others, in map pixels."""
        x, y = self.a.place[c]
        return min((abs(x - self.a.place[n][0]) + abs(y - self.a.place[n][1]) for n in others), default=10**6)

    def lift(self, title, owner, lands):
        """The title one rank higher that belongs to a state and lies closest."""
        want = RANK[rank(title) - 1]
        top = self.top.get(owner)
        if not top or rank(top) >= rank(title):
            return None
        if top[0] == want:
            return top
        pool = {"d": self.members, "k": self.kingland, "e": self.empland}[want]
        lead = {"d": self.lead, "k": self.kinglead, "e": self.emplead}[want]
        choices = [t for t in pool if lead.get(t) == owner and t not in self.reserved and t not in self.frozen and pool[t]]
        # A governor's own title is no roof for his neighbour.
        if want == "k":
            choices = [t for t in choices if t not in self.titled]
        if not choices:
            return None
        inside = {c for c in lands}
        touching = Counter(t for t in choices for c in pool[t] if inside & set(self.a.near[c]))
        if touching:
            return min(touching, key=lambda t: (-touching[t], t))
        middle = sorted(lands, key=lambda c: self.a.place[c])[len(lands) // 2]
        return min(choices, key=lambda t: (self.distance(middle, pool[t]), t))

    def above(self, title):
        """Titles over this one inside its own state, nearest first."""
        seen = []
        while (title := self.real.get(title)) and title not in seen:
            seen.append(title)
        return seen

    # --- who holds what ------------------------------------------------------------

    def land_of(self, title):
        """The counties CK3 itself puts under a title."""
        if not hasattr(self, "_land"):
            self._land = defaultdict(list)
            for c, up in self.a.chain.items():
                for t in up:
                    self._land[t].append(c)
        return self._land.get(title, ())

    def person(self, name):
        return name if name.isdigit() else self.a.people[name]

    def assign(self):
        a, year, hold = self.a, self.year, self.holder
        stand_in = "11" if year == 1901 else "12"
        self.rulers = {}
        claimed = {}
        for o, s in self.states.items():
            t, r = s["title"], s["ruler"]
            if r.startswith("="):
                r = hold[r[1:]]
            elif r:
                r = self.person(r)
            else:
                r = hold[t]
            if r == "0" or not r:
                raise ValueError(f"{year} {o}: {t} has no ruler")
            self.rulers[o] = r
            for c in filter(None, s["seat"].split("|")):
                claimed[c] = r
            if t[0] != "c":
                # A person who led another title before keeps only the new one.
                for other in [x for x, h in hold.items() if h == r and s["ruler"] and not s["ruler"].startswith("=")]:
                    hold[other] = "0"
                hold[t] = r
        heads = set(self.rulers.values())
        plan = self.plan
        for r in table("local_rulers.csv"):
            if int(r["year"]) == year:
                for c in r["counties"].split():
                    if c not in plan.of:
                        claimed[c] = self.person(r["person"])
        claimed.update(plan.chiefs)
        governors = {n.ruler for n in plan.nodes if n.ruler} - heads | set(plan.chiefs.values())
        self.governors = governors
        for t, h in list(hold.items()):
            if h in governors and t not in self.titled:
                hold[t] = "0"
        homes = plan.seats(heads)
        for n in plan.nodes:
            if n.ruler:
                for t in filter(None, (n.title, n.core)):
                    hold[t] = n.ruler
                claimed.update(dict.fromkeys(homes.get(id(n), ()), n.ruler))
            else:
                for t in filter(None, (n.title, n.core)):
                    hold[t] = "0"
        # Medieval crowns under a state of the same rank, or across a border, fall vacant.
        for t, h in list(hold.items()):
            if t[0] not in "hekd" or t in self.offices or h == "0" or t in self.frozen or self.reserved.get(t) and hold[t] in heads:
                continue
            if t in self.titled or h in heads:
                continue
            under = [c for c in self.land_of(t) if c not in self.frozen]
            if under and all(c in plan.of for c in under):
                hold[t] = "0"          # a medieval title over provinces that now have governors
                continue
            o = self.kinglead.get(t) if t[0] == "k" else self.lead.get(t) if t[0] == "d" else None
            named = h.startswith("13")
            if t in JOINED:
                hold[t] = "0"
                continue
            if t[0] in "eh":
                if not named:
                    hold[t] = "0"
                continue
            top = self.top.get(o)
            if not named and (not top or rank(top) >= rank(t) or t in self.reserved):
                hold[t] = "0"
            elif t[0] == "d" and t not in self.members and not named:
                hold[t] = "0"
        landed = {hold[c] for c in a.chain}
        for t in self.offices:
            if t[0] in "ek" and hold[t][:2] in ("11", "12") and hold[t] in landed:
                hold[t] = "0"      # a medieval crown worn by a stand-in, not an office
        for c, h in claimed.items():
            hold[c] = h
        # A lord cannot sit on both sides of a border. Work out where each one belongs.
        lands = defaultdict(list)
        for c in a.chain:
            lands[hold[c]].append(c)
        home = {}
        for h, cs in lands.items():
            if h in heads:
                home[h] = next((o, "") for o, r in self.rulers.items() if r == h)
                continue
            votes = Counter()
            for c in cs:
                votes[self.group[c]] += 1
            for t, x in hold.items():
                if x == h and t[0] in "kd":
                    lead = self.kinglead.get(t) if t[0] == "k" else self.lead.get(t)
                    for g in votes:
                        if g[0] == lead:
                            votes[g] += 2 + 2 * (t[0] == "k")
            home[h] = min(votes, key=lambda g: (-votes[g], g))
        unions = defaultdict(set)      # one crowned head, several states
        for o, r in self.rulers.items():
            unions[r].add(o)
        def settled(c):
            h, g = hold[c], self.group[c]
            return h != "0" and (home[h] == g or g[0] in unions.get(h, ()))
        frozen_or_fixed = lambda c: c in self.frozen or c in claimed
        for c in sorted(a.chain):
            if frozen_or_fixed(c) or settled(c):
                continue
            g = self.group[c]
            options = []
            for t in self.above(c):
                h = hold.get(t, "0")
                if t[0] in "dk" and h != "0" and h not in heads and home.get(h) == g and not h.startswith("13"):
                    options.append(h)
            for n in a.near[c]:
                h = hold[n]
                if self.group[n] == g and h not in heads and h != "0" and home.get(h) == g and not h.startswith("13"):
                    options.append(h)
            # Spread the moved land instead of piling it on one lord.
            options = [h for h in options if len(lands[h]) < 5]
            if options:
                new = options[0]
            else:
                new = f"{stand_in}{9500 + len(self.fresh):08d}"
                self.fresh.append((new, c))
                home[new] = g
            if hold[c] in lands and c in lands[hold[c]]:
                lands[hold[c]].remove(c)
            hold[c] = new
            lands[new].append(c)
        # Duchies follow their own state. Vacant ones go to the lord with most land there.
        for d, cs in self.members.items():
            if d in self.frozen or d in self.reserved or d in self.titled or all(c in plan.of for c in cs):
                continue
            h, o = hold.get(d, "0"), self.lead[d]
            top = self.top.get(o)
            if h.startswith("13") and home.get(h, ("",))[0] == o:
                continue
            if h != "0" and home.get(h, ("",))[0] == o and h not in heads and top and rank(top) < rank("d_"):
                continue
            hold[d] = "0"
            if o in STATELESS or not top or rank(top) >= rank("d_"):
                continue
            votes = Counter(hold[c] for c in cs if hold[c] not in heads and not hold[c].startswith("13")
                            and home[hold[c]][0] == o)
            taken = {x for t, x in hold.items() if t[0] == "d"}
            votes = Counter({h: n for h, n in votes.items() if h not in taken}) or votes
            if votes:
                hold[d] = min(votes, key=lambda h: (-votes[h], h))
        for k, o in self.kinglead.items():
            h = hold.get(k, "0")
            if k in self.frozen or k in self.reserved or h == "0" or k in self.titled:
                continue
            if home.get(h, ("",))[0] != o and h not in heads:
                hold[k] = "0"
        # Large empires need governors between the capital and dozens of dukes.
        for o, top in self.top.items():
            if rank(top) > rank("e_") or sum(self.lead[d] == o and any(c not in plan.of for c in cs)
                                             for d, cs in self.members.items()) < 45:
                continue
            for k in sorted(k for k, x in self.kinglead.items() if x == o and hold.get(k, "0") == "0"
                            and k not in self.frozen and k not in self.reserved and k in a.base and k not in self.titled
                            and any(c not in plan.of for c in self.land_of(k))):
                dukes = {d: hold.get(d, "0") for d, up in self.real.items() if up == k and d[0] == "d"}
                votes = Counter(hold[c] for d in dukes for c in self.members[d])
                votes = {h: votes[h] for h in dukes.values() if h[:2] in ("11", "12") and h not in
                         {x for t, x in hold.items() if t[0] == "k"} and home.get(h, ("",))[0] == o}
                if len(dukes) >= 2 and votes:
                    hold[k] = min(votes, key=lambda h: (-votes[h], h))
        # A province without a known governor is led by the local lord with most land in it.
        busy = {h for t, h in hold.items() if t[0] in "hekd" and h != "0"}
        for n in sorted(plan.nodes, key=lambda n: (n.rank, n.owner, n.slug)):
            if n.ruler or n.rank == 4:
                continue
            votes = Counter(hold[c] for c in sorted(n.land or n.whole()) if hold[c] not in heads and hold[c][:2] in ("11", "12")
                            and hold[c] not in busy)
            if votes:
                h = min(votes, key=lambda x: (-votes[x], x))
                busy.add(h)
                for t in filter(None, (n.title, n.core)):
                    hold[t] = h
        # A stand-in king keeps his crown only with land beneath it.
        landed = {hold[c] for c in a.chain}
        for t, h in list(hold.items()):
            if t[0] in "kd" and h != "0" and h[:2] in ("11", "12") and h not in landed and t not in self.frozen | self.offices:
                hold[t] = "0"
        self.home, self.heads, self.unions = home, heads, unions
        # Every county's own seat is held by its count. Other holdings stay with
        # local barons. A lord who lost the county does not keep a castle in it.
        lords = {h for t, h in hold.items() if t[0] in "hekdc" and h != "0"}
        for b, c in a.baronies.items():
            if c not in a.chain or b not in hold or c in self.frozen:
                continue
            h = hold[b]
            if b == a.capital.get(c):
                hold[b] = hold[c]
            elif h != "0" and h != hold[c] and h in lords:
                hold[b] = hold[c]

    # --- who answers to whom ---------------------------------------------------------

    def lieges(self):
        hold, self.liege = self.holder, {}
        owned = defaultdict(list)
        for t, h in hold.items():
            if h != "0" and t[0] in "hekdc" and t not in self.frozen:
                owned[h].append(t)
        landed = {hold[c] for c in self.a.chain}
        for h, titles in owned.items():
            if all(t in self.offices for t in titles):
                titles.sort(key=lambda t: not t.startswith("d_cd_"))
                for t in titles:
                    lord = self.a.base[t][self.year]["liege"]
                    if t.startswith("d_cd_") and h not in landed:       # churches in Rome
                        lord = self.top["ITA"]
                    if lord in OFFICES and hold.get(lord, "0") == "0":
                        lord = self.top[OFFICES[lord][YEARS.index(self.year)]]
                    first = self.liege.get(titles[0])
                    self.liege[t] = first or (lord if hold.get(lord, "0") != "0" else None)
                continue
            titles.sort(key=lambda t: (rank(t), t))
            if h in self.heads:
                states = [o for o in self.unions[h]]
                tops = [self.top[o] for o in states]
                for t in titles:
                    if t in tops:
                        lord = self.states[self.reserved[t]]["overlord"]
                        self.liege[t] = self.top[lord] if lord else None
                    else:
                        # The state this land belongs to, for a crown that wears two.
                        o = self.owner.get(t) or (self.kinglead.get(t) if t[0] == "k" else self.lead.get(t))
                        top = self.top.get(o) if o in states else tops[0]
                        self.liege[t] = top if rank(top) < rank(t) else None
                continue
            first = next(t for t in titles if t not in self.offices)
            home = self.home.get(h, ("",))[0]
            chain = self.above(first) or []
            highest = min(map(rank, titles))
            lord = next((t for t in chain if rank(t) < highest and hold.get(t, "0") not in ("0", h)
                         and (hold[t] in self.heads or self.home.get(hold[t], ("",))[0] == home)), None)
            top = self.top.get(home)
            if not lord and top and rank(top) < highest:
                lord = top
            for t in titles:
                own = next((x for x in self.above(t) if hold.get(x) == h), None)
                self.liege[t] = own or (lord if lord and rank(lord) < rank(t) else None)
        # Provinces answer to the state or to their viceroy, and local lords to their province.
        seat_of = {n.ruler: n for n in reversed(self.plan.nodes) if n.ruler}
        for n in self.plan.nodes:
            above = n.parent.title if n.parent and n.parent.rank < 4 and hold[n.parent.title] != "0" else self.top[n.owner]
            head = self.rulers[n.owner]
            if n.rank < 4 and hold[n.title] != "0":
                self.liege[n.title] = above
                if n.core:
                    self.liege[n.core] = n.title
            for c in n.land:
                h = hold[c]
                own = seat_of.get(h)
                if h == head:
                    self.liege[c] = self.top[n.owner]
                elif n.rank < 4 and hold[n.title] not in ("0", head):
                    self.liege[c] = n.title if not own or own is n or own.rank >= n.rank else own.title
                elif own and own is not n and own.rank < 4:
                    self.liege[c] = own.title
                else:
                    self.liege[c] = above
        # Someone with two provinces answers to one lord, and so do his church and guild.
        first = {}
        for n in sorted(self.plan.nodes, key=lambda n: (n.rank, n.title, n.owner)):
            if not n.ruler or n.ruler == self.rulers[n.owner] or n.rank == 4:
                continue
            main = first.setdefault(n.ruler, n)
            if main is not n:
                self.liege[n.title] = main.title if main.rank < n.rank else self.liege[main.title]
        lords = {}
        for c in sorted(self.plan.of):
            h = hold[c]
            if h not in self.heads and h not in lords:
                lords[h] = self.liege[first[h].title] if h in first else self.liege.get(c)
        mine = defaultdict(list)
        for t, h in hold.items():
            if h in lords and t[0] in "hekdc":
                mine[h].append(t)
        for h, titles in mine.items():
            top = min(titles, key=lambda t: (t in self.offices, rank(t), t))
            for t in titles:
                if t in self.offices or t not in self.a.chain and t not in self.titled:
                    if lords[h] and rank(lords[h]) < rank(t):
                        self.liege[t] = lords[h]
                    else:
                        hold[t] = "0"
                        self.liege.pop(t, None)
                elif t in self.a.chain and h in first and hold.get(self.liege.get(t), "0") != h:
                    self.liege[t] = top
        for crown, seat in self.seats.items():
            if seat not in self.frozen and hold.get(crown) == hold[seat] and crown in self.liege:
                self.liege[seat] = crown

    # --- what was still in dispute ------------------------------------------------------

    def disputes(self):
        self.contested, claimed = [], {}
        rows = []
        for path in sorted((DATA / "review").glob("*_dispute_review.csv")):
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows += [r for r in csv.DictReader(f) if r["year"] == str(self.year) and r["verdict"] == "dejure"]
        rows.sort(key=lambda r: (-int(r["strength"]), r["kind"] != "title", r["id"]))
        for r in rows:
            if r["id"] in LEFT_OUT or r["claimant"] not in self.top:
                continue
            for c in r["counties"].split():
                if self.owner[c] != r["claimant"] and c not in claimed and c not in self.frozen:
                    claimed[c] = r["claimant"]
                    self.contested.append((c, r["claimant"], self.owner[c], r["id"]))
        self.claimed = claimed
        # A whole country in dispute keeps its own shape and moves in one piece.
        lands = defaultdict(list)
        for c, o in self.owner.items():
            lands[o].append(c)
        for o, top in self.top.items():
            wanted = {claimed.get(c) for c in lands[o]}
            if len(wanted) == 1 and None not in wanted:
                lord = self.lift(top, *wanted, lands[o])
                if lord:
                    self.dejure[top] = lord
                    for c in lands[o]:
                        claimed.pop(c)
        for d, cs in self.members.items():
            wanted = {claimed.get(c) for c in cs}
            if len(wanted) == 1 and None not in wanted and d not in self.reserved:
                lord = self.lift(d, *wanted, cs)
                if lord:
                    self.dejure[d] = lord
                    for c in cs:
                        claimed.pop(c)
        for c, o in claimed.items():
            lord = self.lift(c, o, [c])
            if not lord:
                raise ValueError(f"{self.year} {o} has no title that can claim {c}")
            self.dejure[c] = lord
        for c, up in self.a.chain.items():
            if not self.dejure.get(c) and c not in self.frozen:
                self.dejure[c] = up[0]
        for t, lord in self.dejure.items():
            if lord and t not in self.frozen and rank(lord) != rank(t) - 1:
                raise ValueError(f"{self.year} {t} -> {lord} skips a rank")


def record(old, fields):
    """Rewrite one dated entry. Keep anything this module does not manage."""
    extra = re.findall(r"(?<!\S)(?!(?:holder|liege|de_jure_liege|name)\b)(\w+)\s*=\s*([^\s{}]+)", old)
    if "{" in old:
        raise ValueError("nested title history")
    lines = [("holder", fields["holder"])]
    lines += [(k, fields[k]) for k in ("liege", "de_jure_liege", "name") if k in fields]
    return "".join(f"\t\t{k} = {v}\n" for k, v in lines + extra)


def build():
    atlas = Atlas.load()
    plans = {y: planned(atlas, y) for y in YEARS}
    for t in sorted(set().union(*(p.custom for p in plans.values()))):
        atlas.base.setdefault(t, {y: dict.fromkeys(("holder", "liege", "dejure"), "0") for y in YEARS})
    years = {y: Realms(atlas, y, plans[y]) for y in YEARS}
    return atlas, years


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")


def rulers(atlas, years):
    """The people who govern the new states, and nameless lords for land that changed hands."""
    people, used = [], {}
    character = {r["id"]: r for r in roster.table("people.csv")}
    for r in table("people.csv"):
        c = character[r["id"]]
        body = [f'name = "{c["name"]}"']
        body += [f'dynasty_house = {c["house"]}'] if c["house"] else []
        links = [link for link in r["links"].split(";") if link]
        body += [link for link in links if "{" not in link]
        body += [f'faith = {r["faith"]}'] + ([f'rite = {r["rite"]}'] if r["rite"] else [])
        body += [f'culture = "{r["culture"]}"', *roster.character(c), "disallow_random_traits = yes",
                 f'{r["birth"]} = {{ birth = yes }}', *roster.gained(c, r["birth"]),
                 *(link for link in links if "{" in link), f'{r["death"]} = {{ death = yes }}']
        people.append(f'{r["id"]} = {{\n' + "".join(f"\t{line}\n" for line in body) + "}\n")
    crowd = {}
    source = read(MOD / "history/characters/01_w20c_placeholders.txt")
    for key, body in blocks(source):
        crowd[key] = {f: scalar(body, f) for f in ("name", "culture", "faith", "rite")}
        crowd[key]["female"] = scalar(body, "female")
    by_culture = defaultdict(list)
    for key in sorted(crowd):
        if not crowd[key]["female"]:
            by_culture[key[:2], crowd[key]["culture"]].append(crowd[key]["name"])
    for y, r in years.items():
        for new, c in r.fresh:
            old = next((crowd[h] for h in (atlas.base[c][y]["holder"], *(atlas.base[n][y]["holder"] for n in atlas.near[c]))
                        if h in crowd))
            pool = by_culture[new[:2], old["culture"]]
            i = used[new[:2], old["culture"]] = used.get((new[:2], old["culture"]), -1) + 1
            body = [f'name = "{pool[(i * 7 + 3) % len(pool)]}"', f'culture = "{old["culture"]}"', f'faith = {old["faith"]}']
            body += [f'rite = {old["rite"]}'] if old["rite"] else []
            body += [f"{y - 30 - (i * 5) % 21}.{1 + i % 12}.{1 + (i * 3) % 27} = {{ birth = yes }}"]
            people.append(f"{new} = {{\n" + "".join(f"\t{line}\n" for line in body) + "}\n")
    return "\n".join(people)


def wording(years):
    """What every state and province is called, and what its ruler is called."""
    rows = table("forms.csv")
    fixed = {(r["title"], r["year"]) for r in rows}
    for y, r in years.items():
        homes = r.plan.seats(r.heads)
        for n in r.plan.nodes:
            title = n.title if n.rank < 4 else next(iter(sorted(homes.get(id(n), ()), key=lambda c: c != r.plan.seat(n))), None)
            if title and (title, str(y)) not in fixed and r.holder[title] != "0" and n.ruler not in r.heads:
                rows.append({"title": title, "year": str(y), "owner": n.owner, **{k: n.row[k] for k in ("name", "the", "realm", "ruler", "ruler_f")}})
    return rows


def province_seats(years):
    """The county each real governor sits in, for the validator."""
    rows = defaultdict(lambda: dict.fromkeys(YEARS, ""))
    known = {(r["title"], y) for r in seats() for y in YEARS if r[f"county_{y}"]}
    for y, r in years.items():
        homes = r.plan.seats(r.heads)
        first = set()
        for n in sorted(r.plan.nodes, key=lambda n: (n.rank, n.title, n.owner)):
            if n.rank < 4 and id(n) in homes and n.ruler not in first:
                first.add(n.ruler)
                if (n.title, y) in known:
                    continue
                rows[n.title][y] = min(homes[id(n)], key=lambda c: c != r.plan.seat(n))
    return "title,county_1901,county_1929\n" + "".join(f"{t},{v[1901]},{v[1929]}\n" for t, v in sorted(rows.items()))


def names(atlas, years):
    """One key per county and name. A name that never changed is set once."""
    text, use = {}, {y: {} for y in YEARS}
    for c, r in sorted(atlas.counties.items()):
        for y in YEARS:
            key = f"w20c_place_{slug(c[2:])}_{y}"
            if y == 1929 and r["name_1929"] == r["name_1901"]:
                key = use[1901][c]
            use[y][c] = key
            text[key] = r[f"name_{y}"]
    named = {(r["title"], r["year"]) for r in wording(years)}
    titles = {(r["title"], y): r for r in table("title_names.csv") for y in YEARS} if (DATA / "title_names.csv").is_file() else {}
    for y in YEARS:
        for o, s in years[y].states.items():
            if s["name"] and (s["title"], str(y)) not in named:
                key = f"w20c_state_{o.lower()}_{y}"
                use[y][s["title"]], text[key] = key, s["name"]
        for r in wording(years):
            if r["year"] == str(y) and r["title"][0] != "c":
                key = f"w20c_state_{slug(r['title'])}_{y}"
                # "The Soviet Union" stands alone. "Kingdom of the Netherlands" needs its article inside.
                use[y][r["title"]], text[key] = key, ("the " if r["the"] and r["realm"] else "") + r["name"]
                if r["the"] and not r["realm"]:
                    text[f"{key}_article"] = "the "
        for (t, year), r in titles.items():
            if year == y and t not in use[y] and r[f"name_{y}"]:
                key = f"w20c_region_{slug(t)}_{y}"
                use[y][t], text[key] = key, r[f"name_{y}"]
    return use, text


def accessions(years):
    """title -> {date: holder}. The day on which a ruler really came to his crown or office."""
    path, found = ROOT / "data/realms/accessions.csv", {}
    if not path.is_file():
        return found
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    day = lambda text: tuple(map(int, text.split(".")))
    for row in sorted(rows, key=lambda row: (row["year"], row["place"])):
        y, date = int(row["year"]), day(row["since"])
        r = years[y]
        places = {f"{n.owner}:{n.slug}": n.title for n in r.plan.nodes}
        title = places.get(row["place"], "") if ":" in row["place"] else row["place"]
        if not title or title in r.frozen or r.holder.get(title) != row["holder"] or date >= (y, 1, 1):
            continue
        if y == 1929 and date <= (1901, 1, 1):      # he was there in 1901 already
            continue
        found.setdefault(title, {})[".".join(map(str, date))] = row["holder"]
    return found


def render(atlas, years, text):
    use, words = names(atlas, years)
    since = accessions(years)
    day = lambda text: tuple(map(int, text.split(".")))
    out, last = [], 0
    pattern = re.compile(r"^([hekdcb]_\S+) = \{\n(.*?)^\}\n", re.M | re.S)
    for m in pattern.finditer(text):
        key = m[1]
        if key not in atlas.base:
            family = m[0]
            for y in YEARS:
                r = years[y]
                entry = re.search(rf"^\t{y}\.1\.1 = \{{\n(.*?)^\t\}}", family, re.M | re.S)
                held = entry and re.search(r"holder = (\d+)", entry[1])
                liege = entry and re.search(r"liege = (\S+)", entry[1])
                if held and held[1] in r.governors:       # he has a province now, not only a family
                    family = family.replace(entry[0], f"\t{y}.1.1 = {{\n\t\tholder = 0\n\t}}\n")
                    continue
                if held and held[1] != "0" and liege and liege[1] != "0" and r.holder.get(liege[1], "0") == "0":
                    # The lord lost this title to a province. The family stays with him.
                    before = atlas.base[liege[1]][y]["holder"]
                    states = r.unions.get(before) or {Counter(r.owner[c] for c in r.land_of(liege[1])).most_common(1)[0][0]}
                    top = min((r.top[o] for o in states), key=rank)
                    family = family.replace(entry[0], entry[0].replace(liege[0], f"liege = {top}"))
                    continue
                states = [r.top[o] for o in r.unions.get(held[1], ())] if held else []
                if liege and states and r.holder.get(liege[1]) != held[1]:
                    fixed = entry[0].replace(liege[0], f"liege = {min(states, key=rank)}")
                    family = family.replace(entry[0], fixed)
            if family != m[0]:
                out += [text[last:m.start()], family]
                last = m.end()
            continue
        body = []
        dated = dict(re.findall(r"^\t(\d+\.\d+\.\d+) = \{\n(.*?)^\t\}\n", m[2], re.M | re.S))
        if not {"1901.1.1", "1929.1.1"} <= set(dated):
            raise ValueError(f"{key}: unexpected dates")
        for y in YEARS:
            r, fields = years[y], {}
            fields["holder"] = r.holder[key]
            if key[0] != "b":
                if key in r.frozen:
                    base = atlas.base[key][y]
                    for a, b in (("liege", "liege"), ("de_jure_liege", "dejure")):
                        if base[b]:
                            fields[a] = base[b]
                else:
                    fields["liege"] = r.liege.get(key) or "0"
                    fields["de_jure_liege"] = r.dejure.get(key) or "0"
                if key in use[y]:
                    fields["name"] = use[y][key]
            for date, holder in sorted(since.get(key, {}).items(), key=lambda x: day(x[0])):
                if (day(date) < (1901, 1, 1)) == (y == 1901):
                    body.append(f"\t{date} = {{\n\t\tholder = {holder}\n\t}}\n")
            body.append(f"\t{y}.1.1 = {{\n{record(dated[f'{y}.1.1'], fields)}\t}}\n")
        out += [text[last:m.start()], f"{key} = {{\n{''.join(body)}}}\n"]
        last = m.end()
    return "".join(out) + text[last:], words


def add_titles(atlas):
    """Give every new province title an entry in the title history, and drop those no longer used."""
    text = read(TITLES)
    known = dict.fromkeys(re.findall(r"(?m)^([hekdcb]_\S+) = \{", text))
    own = {t for t in atlas.base if re.match(r"[kd]_w20c_", t)}
    for t in [t for t in known if re.match(r"[kd]_w20c_", t) and t not in own]:
        text = re.sub(rf"(?ms)^{re.escape(t)} = \{{\n.*?^\}}\n\n?", "", text)
    text = text.rstrip("\n") + "\n" + "".join(f"\n{t} = {{\n" + "".join(f"\t{y}.1.1 = {{\n\t\tholder = 0\n\t}}\n" for y in YEARS) + "}\n"
                                            for t in sorted(own) if t not in known)
    TITLES.write_bytes(("\ufeff" + text).encode())


def outputs(atlas, years):
    """Every generated file. A test compares these with what is on disk."""
    history, places = render(atlas, years, read(TITLES))
    yml = lambda words: "l_english:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in sorted(words.items()))
    styles = {MOD / path: text for path, text in forms.generate(wording(years), slug).items()}
    custom = {k: v for r in years.values() for k, v in r.plan.custom.items()}
    return {**styles, TITLES: history, PLACES: yml(places), RULERS: rulers(atlas, years),
            PROVINCES: provinces.definitions(custom), SEATS: province_seats(years)}


def barony_exceptions(years):
    """Keep the packager's list of skipped baronies in step with their new holders."""
    path = ROOT / "data/baronies.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for y in YEARS:
            r[f"holder_{y}"] = years[y].holder[r["barony"]]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(atlas, years):
    for y, r in years.items():
        print(f"\n{y}")
        tops = Counter()
        for c in atlas.chain:
            tops[r.owner[c]] += 1
        direct = Counter()
        for t, lord in r.liege.items():
            h = r.holder[t]
            if lord and r.holder[lord] != h and lord in r.reserved:
                direct[r.reserved[lord], h] = 1
        direct = Counter(o for o, _ in direct)
        print("  direct vassals", direct.most_common(14))
        print("  new local lords", len(r.fresh), "| contested counties", len(r.contested), Counter((a, b) for _, a, b, _ in r.contested).most_common(40))
        print("  held kingdoms", sorted((t, r.kinglead.get(t) or r.reserved.get(t)) for t, h in r.holder.items() if t[0] == "k" and h != "0"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    atlas, years = build()
    report(atlas, years)
    if options.write:
        add_titles(atlas)
        for path, text in outputs(atlas, years).items():
            path.write_bytes(("\ufeff" + text).encode())
        barony_exceptions(years)
        print("\nwritten")

"""The real provinces inside each state, and the title each one gets.

data/map/provinces.csv says for both dates who governed what below the head of
state. Every province becomes one vassal: a kingdom if it had provinces of its
own, a duchy otherwise, and a county where no higher rank fits below its lord.
CK3's own title is used when it covers much the same land. Otherwise the
province gets a new one.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib

RANKS = "hekdc"


@dataclass
class Node:
    slug: str
    row: dict
    land: set = field(default_factory=set)
    parent: "Node" = None
    kids: list = field(default_factory=list)
    title: str = ""
    core: str = ""          # the duchy a king holds around his own seat
    rank: int = 0

    @property
    def owner(self):
        return self.row["owner"]

    @property
    def ruler(self):
        return self.row["holder"]

    def whole(self):
        return self.land.union(*(k.whole() for k in self.kids)) if self.kids else self.land


class Plan:
    """One start date. Counties that Parliament reads, and peoples without a state, are left out."""

    def __init__(self, atlas, year, rows, tops, crowns, thrones, frozen, stateless, reserved):
        self.atlas, self.year = atlas, year
        self.nodes, self.of = [], {}        # county -> its province
        self.custom = {}                    # new title -> (name, seat)
        self.chiefs = {}                    # county -> chief of a people without a state
        units = defaultdict(set)
        for c, r in atlas.counties.items():
            units[r[f"owner_{year}"], r[f"unit_{year}"]].add(c)
        rows = [r for r in rows if r["year"] == str(year)]
        single = {(r["owner"], u.strip()) for r in rows for u in r["units"].split("|") if u.strip().startswith("c_")}
        nodes = {}
        for r in rows:
            land = set()
            for u in filter(None, map(str.strip, r["units"].split("|"))):
                land |= {u} if u.startswith("c_") else {c for c in units[r["owner"], u] if (r["owner"], c) not in single}
            land = {c for c in land if c in atlas.chain and c not in frozen}
            if r["owner"] in stateless:
                if r["holder"]:
                    self.chiefs.update(dict.fromkeys(sorted(land), r["holder"]))
                continue
            nodes[r["owner"], r["province"]] = Node(r["province"], r, land)
        for (owner, _), n in nodes.items():
            above = nodes.get((owner, n.row["parent"]))
            if above and above is not n:
                n.parent = above
                above.kids.append(n)
        for n in list(nodes.values()):
            if not n.whole():
                nodes.pop((n.owner, n.slug))
                if n.parent:
                    n.parent.kids.remove(n)
        self.stateless, self.thrones = stateless, thrones
        self.crowns = crowns                # person -> crown he wears below the state
        self.place(nodes, tops)
        self.name(nodes, tops, frozen, reserved)
        self.nodes = list(nodes.values())
        for n in self.nodes:
            for c in n.land:
                self.of[c] = n

    def place(self, nodes, tops):
        """Give every province a rank below its lord's. Lift those that would fall off the scale."""
        def hoist(n):
            n.parent.kids.remove(n)
            n.parent = n.parent.parent
            if n.parent:
                n.parent.kids.append(n)

        def settle(n, above):
            pinned = self.crowns.get(n.ruler)
            if pinned:
                n.rank = RANKS.index(pinned[0])
                while n.parent and n.parent.rank >= n.rank:
                    hoist(n)
            else:
                n.rank = max(above + 1, 2 if n.kids and above < 2 else 3)
            if n.rank >= 4:
                n.rank = 4
                for k in list(n.kids):
                    hoist(k)
                    settle(k, RANKS.index(tops[k.owner][0]) if not k.parent else k.parent.rank)
            for k in list(n.kids):
                settle(k, n.rank)
        for n in [n for n in nodes.values() if not n.parent]:
            settle(n, RANKS.index(tops[n.owner][0]))

    def name(self, nodes, tops, frozen, reserved):
        """CK3's title when it covers much the same land, else one of our own."""
        a, used = self.atlas, set(reserved) | set(tops.values()) | set(self.crowns.values()) | frozen
        # A title that reaches into land without a state would hand its governor a claim there.
        used |= {t for c, up in a.chain.items() if a.counties[c][f"owner_{self.year}"] in self.stateless for t in up[:1]}
        size = Counter(t for up in a.chain.values() for t in up)
        offers = []
        for n in nodes.values():
            if n.rank < 4 and n.ruler in self.crowns:
                n.title = self.crowns[n.ruler]
            wants = [("title", n.rank, n.whole())] if n.rank < 4 and not n.title else []
            if n.rank == 2 and n.land:
                wants.append(("core", 3, n.land))
            for slot, rank, land in wants:
                overlap = Counter(t for c in sorted(land) for t in a.chain[c] if t[0] == RANKS[rank] and t not in used)
                for t, k in overlap.items():
                    share = k / len(land) + k / size[t]
                    if k / len(land) >= .34 or k / size[t] >= .6:
                        offers.append((-share, n.owner, n.slug, slot, t, n))
        for _, _, _, slot, t, n in sorted(offers, key=lambda o: o[:5]):
            if not getattr(n, slot) and t not in used:
                setattr(n, slot, t)
                used.add(t)
        for n in nodes.values():
            for slot, rank, wanted in (("title", n.rank, n.rank < 4), ("core", 3, n.rank == 2 and n.land)):
                if wanted and not getattr(n, slot):
                    t = f"{RANKS[rank]}_w20c_{n.slug}" + ("_home" if slot == "core" else "")
                    if t in self.custom:
                        t += f"_{n.owner.lower()}"
                    setattr(n, slot, t)
                    self.custom[t] = n.row["name"], self.seat(n)

    def seat(self, n):
        """The province's capital, or its largest county when the capital lies elsewhere."""
        c = self.thrones.get(n.title) or n.row["capital"]
        land = n.land or n.whole()
        return c if c in land else max(sorted(land), key=lambda x: self.atlas.size[x])

    def seats(self, skip):
        """One county for every governor. A viceroy and the governor of his own city cannot share one."""
        taken, home = set(), {}
        for n in sorted(self.nodes, key=lambda n: (len(n.land or n.whole()), n.rank, n.owner, n.slug)):
            if not n.ruler or n.ruler in skip:
                continue
            free = [c for c in sorted(n.land or n.whole()) if c not in taken]
            if not free:
                raise ValueError(f"{self.year} {n.owner} {n.slug}: no county left for its governor")
            wish = self.seat(n)
            best = wish if wish in free else max(free, key=lambda x: self.atlas.size[x])
            home[id(n)] = {best} | ({c for c in free} if n.rank == 4 and len(n.land) <= 4 else set())
            taken |= home[id(n)]
        return home


def colour(key):
    """A steady colour for a new title."""
    h = hashlib.sha256(key.encode()).digest()
    return " ".join(str(60 + b % 150) for b in h[:3])


def definitions(custom):
    return ("# Provinces that CK3 has no title for. Their counties join them in title history.\n"
            + "".join(f"{t} = {{\n\tcolor = {{ {colour(t)} }}\n\tcapital = {seat}\n\tdefinite_form = no\n}}\n\n"
                      for t, (_, seat) in sorted(custom.items())))

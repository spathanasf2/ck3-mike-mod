"""What the industrial age does to money: income by rank and by great power, and the price of a war.

    python -m tools.industry_model                    today, 1901 and 1929 under the chosen values
    python -m tools.industry_model --counties c_kent  show single counties
    python -m tools.industry_model --pace             how fast cultures find innovations
    python -m tools.industry_model --fit              which values would give exactly 5 and 10 times
    python -m tools.industry_model --yields --game G  read the taxes of CK3's buildings again

It rebuilds the tax chain from the mod's own files: the buildings of every holding, who owns it, and
who pays whom. The prices come from data/industry. The running game remains the judge: the constants
below were fitted to a test save of 0.1.38 (1 January 1902) and are explained in human/Economy.txt.
"""
import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from pathlib import Path
import random
import re
from statistics import median

from .map_check import history
from .script import blocks, read, scalar
from .validate import RANK, ROOT, SOURCE

MOD = SOURCE / "mod"
YEARS = (1901, 1929)
YIELDS, PROVINCES = "data/industry/building_yields.csv", "data/industry/barony_provinces.csv"
EARLY, LATE = "culture_era_w20c_early_industrial", "culture_era_w20c_late_industrial"
SIZE = (0, 0, .1, .2, .3, .4, .5, .6, .7, .8, 1.0)      # flat tax of a settlement's size, 00_basic_modifiers.txt
SEAT = 1.0          # flat tax of the ruler's own capital, 00_province_modifiers.txt
LOCAL = .15         # measured: what buildings, opinion, skill and terrain add on average
CONTROL = -.30      # measured on 1 January 1929: the average loss from low county control
FEUDAL, CLAN, CITY, LEASE = .10, .30, .22, .25          # shares of income that reach the lord
LEVY_SHARE, LEVY_CLAN, LEVY_TOWN, LEVY_LEASE, LEVY_LOCAL = .25, .50, .10, .50, .70
LEVY_COST = .003    # gold a month for one raised man, 00_defines.txt
CLANS = {"e_anatolia", "e_persia", "k_anatolia", "e_afghanistan", "k_maghreb"}
REST, RAISED = .25, 2.5     # share of income that regiments cost at rest, and how much more in the field
COURT = .10         # wages, amenities and other standing costs, as a share of income
PURSE = 12          # months of income in the treasury when the war begins
FOOT = .006         # upkeep of one armoured foot soldier at rest, before any percentage
MEDIEVAL = .30, .45 # what the medieval eras add to upkeep: most cultures until now, and all of them from now on
WISH = .40, .40     # share of income the computer spends on regiments today: below a king, and from king upwards
POWERS = [("Britain", "e_britannia"), ("France", "e_france"), ("Germany", "e_germany"), ("Russia", "e_russia"),
          ("Austria-Hungary", "e_carpathia"), ("Italy", "e_italy"), ("Ottomans/Turkey", "e_anatolia"), ("Ottomans/Turkey", "k_anatolia"),
          ("Japan", "e_japan"), ("China", "h_china"), ("Spain", "e_spain"), ("Poland", "k_poland"), ("Persia", "e_persia")]


@lru_cache(None)
def table(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- CK3's buildings

def numbers(text, known):
    """Read the plain numbers and the @[sums] of a script file."""
    local = {}

    def value(term):
        if not re.search(r"[A-Za-z_@]", term):
            return float(term)
        term = term[2:-1] if term.startswith("@[") else term.lstrip("@")
        term = re.sub(r"[A-Za-z_]\w*", lambda m: repr(local.get(m[0], known.get(m[0]))), term)
        if not re.fullmatch(r"[\d.eE+\-*/() ]+", term):
            raise ValueError(term)
        return float(eval(term, {"__builtins__": {}}))
    for m in re.finditer(r"(?m)^(@?)(\w+)\s*=\s*(@\[[^\]\n]*\]|@?[\w.\-]+)[ \t]*(?:#.*)?$", text):
        try:
            (local if m[1] else known)[m[2]] = value(m[3])
        except (ValueError, SyntaxError):
            pass
    return value


def surface(body):
    """Only the fields that stand directly in a block."""
    while True:
        plain = re.sub(r"\{[^{}]*\}", "", body)
        if plain == body:
            return body
        body = plain


def yields(game):
    """Flat taxes and levies of every building that the mod's history uses."""
    known, found, rows = {}, {}, []
    for path in sorted((game / "common/script_values").glob("*.txt")):
        numbers(read(path), known)
    for path in sorted((game / "common/buildings").rglob("*.txt")):
        text = read(path)
        value = numbers(text, dict(known))
        for key, body in blocks(text):
            taxes = Counter()
            for kind, fields in blocks(body):
                if kind == "province_modifier" or kind == "province_government_modifier" and \
                        re.fullmatch(r"\s*not_parameter = government_is_tribal\b[^{}]*", fields):
                    for m in re.finditer(r"(?<!\S)monthly_(\w+)_tax\s*=\s*(@\[[^\]\n]*\]|\S+)", surface(fields)):
                        taxes[m[1]] += value(m[2])
            plain = surface(body)
            levy = re.search(r"(?<!\S)levy\s*=\s*(@\[[^\]\n]*\]|\S+)", plain)
            found[key] = taxes, value(levy[1]) if levy else 0, scalar(plain, "next_building")
    first = {k: scalar(b, "primary_building") for p in sorted((game / "common/districts").glob("*.txt")) for k, b in blocks(read(p))}
    homes = {k: scalar(b, "primary_district") for p in sorted((game / "common/holdings").glob("*.txt")) for k, b in blocks(read(p))}
    used = {b for (_, year), p in places().items() for b in p["buildings"]}
    kinds = {d for p in places().values() for d in p["districts"]} | set(homes.values())
    for kind in sorted(kinds):
        chain, building = [], first.get(kind)
        while building and building in found and building not in chain:
            chain.append(building)
            building = found[building][2]
        used.update(chain)
        rows.append({"kind": "district", "key": kind, "chain": " ".join(chain)})
    rows += [{"kind": "holding", "key": k, "chain": v} for k, v in sorted(homes.items())]
    for key in sorted(used & found.keys()):
        taxes, levy, _ = found[key]
        if taxes or levy:
            rows.insert(0, {"kind": "building", "key": key, "levies": f"{levy:g}",
                            "taxes": " ".join(f"{k}:{v:g}" for k, v in sorted(taxes.items())), "chain": ""})
    return rows


def numbered(game):
    """CK3's province number of every barony."""
    text = "".join(read(p) for p in sorted((game / "common/landed_titles").glob("*.txt")))
    return [{"province": m[2], "barony": m[1]} for m in re.finditer(r"(?m)^\s*(b_[^\s=]+)\s*=\s*\{[^{}]*?\bprovince\s*=\s*(\d+)", re.sub(r"#.*", "", text))]


# ---------------------------------------------------------------- the mod's own files

@lru_cache(None)
def places():
    """(province, year) -> holding, size, districts and extra buildings at the start."""
    found, seen = {}, defaultdict(list)
    day = lambda stamp: tuple(map(int, stamp.split(".")))
    for key, body in blocks(read(MOD / "history/provinces/00_w20c_consolidated_province_history.txt")):
        seen[key].append(body)
    for key, bodies in seen.items():
        now = {"holding": "", "size": 1, "culture": "", "districts": {}, "buildings": []}
        entries = []
        for body in bodies:
            dated = [(s, e) for s, e in blocks(body) if re.fullmatch(r"\d+\.\d+\.\d+", s)]
            for _, entry in dated:
                body = body.replace(entry, "", 1)
            entries += [("0.0.0", body), *dated]
        entries.sort(key=lambda e: day(e[0]))
        for year in YEARS:
            while entries and day(entries[0][0]) <= (year, 1, 1):
                entry = entries.pop(0)[1]
                now = dict(now, holding=scalar(entry, "holding", now["holding"]), culture=scalar(entry, "culture", now["culture"]),
                           size=int(float(scalar(entry, "province_size", str(now["size"])))))
                for kind, inner in blocks(entry):
                    if kind == "districts":
                        parts = [d for _, d in blocks(inner)]
                        now["districts"] = {scalar(d, "type"): int(scalar(d, "level", "1")) for d in parts}
                        now["buildings"] = [b for d in parts for k, x in blocks(d) if k == "buildings" for b in x.split()]
            if now["holding"] not in ("", "none"):
                found[key, year] = now
    return found


@lru_cache(None)
def titles():
    return history()


@lru_cache(None)
def peoples():
    """ruler -> his own culture. A governor from London pays London's prices in Kano too."""
    found = {}
    for path in sorted((MOD / "history/characters").glob("*_w20c_*.txt")):
        if "consolidated" not in path.name:         # that file holds CK3's own people, and none of them rules
            for person, body in blocks(read(path)):
                culture = re.search(r'(?m)^\s*culture\s*=\s*"?(\w+)', body)
                if culture:
                    found[person] = culture[1]
    return found


@lru_cache(None)
def baronies():
    """province number -> barony and county."""
    county = {r["barony"]: r["county"] for r in table("data/map/ck3_baronies.csv")}
    return {r["province"]: (r["barony"], county[r["barony"]]) for r in table(PROVINCES) if r["barony"] in county}


@lru_cache(None)
def ladders():
    """Taxes and levies of the buildings, the ladder of each district, the main district of each holding."""
    taxes, levies, chain, home = {}, {}, {}, {}
    for r in table(YIELDS):
        if r["kind"] == "building":
            taxes[r["key"]] = {k: float(v) for k, v in (x.split(":") for x in r["taxes"].split())}
            levies[r["key"]] = float(r["levies"])
        elif r["kind"] == "district":
            chain[r["key"]] = r["chain"].split()
        else:
            home[r["key"]] = r["chain"]
    return taxes, levies, chain, home


def holding(place):
    """Flat taxes by kind, and levies, before any percentage."""
    taxes, levies, chain, home = ladders()
    use = {k: v for k, v in place["districts"].items() if k == home.get(place["holding"]) or k not in home.values()}
    use.setdefault(home.get(place["holding"], ""), 1)
    built = [chain[k][min(level, len(chain[k])) - 1] for k, level in use.items() if chain.get(k)] + place["buildings"]
    flat = Counter({"urban": SIZE[min(place["size"], 10)]})
    for b in built:
        flat.update(taxes.get(b, {}))
    return flat, sum(levies.get(b, 0) for b in built)


@lru_cache(None)
def prosperity(year):
    """county -> prosperity at the start."""
    return {r["county"]: float(r[f"prosperity_{year}"] or 0) for r in table("data/industry/prosperity.csv")}


@lru_cache(None)
def innovations():
    """innovation -> its era, flat gold per holding, percentages on county taxes, and what it does for rulers."""
    found = {}
    for path in sorted((MOD / "common/culture/innovations").glob("w20c*.txt")):
        for key, body in blocks(read(path)):
            flat, percent, ruler = Counter(), Counter(), {}
            for kind, fields in blocks(body):
                if kind == "character_modifier":
                    ruler = {k: float(v) for k, v in re.findall(r"(?<!\S)(\w+)\s*=\s*([-\d.]+)", fields)}
                if kind in ("county_modifier", "province_modifier"):
                    for name, value in re.findall(r"(?<!\S)monthly_(\w+)_tax\s*=\s*([-\d.]+)", fields):
                        flat[name] += float(value)
                    for name, value in re.findall(r"(?<!\S)(\w+)_tax_mult\s*=\s*([-\d.]+)", fields):
                        percent[name] += float(value)
            found[key] = scalar(surface(body), "culture_era"), flat, percent, ruler
    return found


@lru_cache(None)
def knowledge(year):
    """culture -> its innovations and eras of the industrial age at the start."""
    found = {}
    day = lambda stamp: tuple(map(int, stamp.split(".")))
    for path in sorted((MOD / "history/cultures").glob("*.txt")):
        known = set()
        for stamp, entry in blocks(read(path)):
            if re.fullmatch(r"\d+\.\d+\.\d+", stamp) and day(stamp) <= (year, 1, 1):
                known.update(re.findall(r"(?:discover_innovation|join_era)\s*=\s*(\w+)", entry))
        found[path.stem] = {k for k in known if "_w20c_" in k}
    return found


# ---------------------------------------------------------------- prices

@lru_cache(None)
def prices():
    """modifier -> its total in the Early and in the Late Industrial era."""
    return {r["modifier"]: (float(r["early_total"]), float(r["late_total"])) for r in table("data/industry/era_prices.csv")}


@lru_cache(None)
def define(name):
    return next(float(r["value"]) for r in table("data/industry/economy_defines.csv") if r["key"] == name)


@lru_cache(None)
def wishes():
    """The share of income the computer now wants to spend on regiments, by rank."""
    row = next(r for r in table("data/industry/price_steps.csv") if r["value"] == "ai_men_at_arms_expense_gold_ideal")
    return float(row["early"]), float(row["late"])


def price(modifier, eras, arms=()):
    """The factor on a price: 1 plus what the era of the ruler's culture and its innovations add."""
    early, late = prices()[modifier]
    total = late if LATE in eras else early if eras else 0
    return 1 + total + sum(innovations()[key][3].get(modifier, 0) for key in arms if key in innovations())


# ---------------------------------------------------------------- the pace of discovery

def fascination(skill):
    """Monthly chance that the chosen innovation advances through the culture head, 00_defines.txt 1260-1264."""
    return min(45, 10 + sum(min(10, max(0, skill - 10 * i)) * part for i, part in enumerate((1, .9, .8, .7, .6))))


def pace(level, skill, early, late, joined, neighbours, months=336, seeds=40):
    """Innovations found, and the year in which the Late era opens. An average of many dice."""
    base, per = define("INNOVATION_PROGRESS_GAIN_BASE"), define("INNOVATION_PROGRESS_GAIN_PER_AVERAGE_PROSPERITY_LEVEL")
    era = define("ERA_PROGRESS_GAIN_BASE_MONTHLY") + define("ERA_PROGRESS_GAIN_MONTHLY_PER_AVERAGE_PROSPERITY_LEVEL") * level
    found, opened = [], []
    for seed in range(seeds):
        dice, bar, inside, done, when = random.Random(seed), 0.0, joined, 0, None
        old, new, rest = [0.0] * (15 - early), [0.0] * (15 - late), [0.0] * 2     # two medieval ones are still open
        for month in range(months):
            lists = [(old, .2 if inside else 0)] + [(new, 0)] * inside + [(rest, .4)]
            choice = sorted(((x[i], n, i) for n, (x, _) in enumerate(lists[:-1]) for i in range(len(x))), reverse=True)
            chosen = choice[0][1:] if choice else None
            learnt = choice[1][1:] if len(choice) > 1 and dice.random() < neighbours else None
            for n, (x, extra) in enumerate(lists):
                for i in range(len(x)):
                    chance = 5 + fascination(skill) * ((n, i) == chosen) + 40 * ((n, i) == learnt)
                    if dice.random() * 100 < chance:
                        x[i] += base + per * level + extra
                done += sum(v >= 100 for v in x) if x is not rest else 0
                x[:] = [v for v in x if v < 100]
            if not inside and len(old) <= 5:
                bar += era
                if bar >= 100:
                    inside, when = True, 1901 + month / 12
        found.append(done)
        opened += [when] if when else []
    return sum(found) / seeds, round(sum(opened) / len(opened)) if len(opened) > seeds / 2 else None


def discoveries():
    print("Innovations found between 1901 and 1929 by a culture's own work and by spread")
    for name, *case in (("A leading culture (prosperity 65, 12 + 4 known)", 65, 15, 12, 4, True, .6),
                        ("A middling one (prosperity 40, 12 + 3 known)", 40, 13, 12, 3, True, .9),
                        ("One at the gate (prosperity 25, 9 known)", 25, 12, 9, 0, False, 1),
                        ("A poor one (prosperity 12, 5 known)", 12, 10, 5, 0, False, 1),
                        ("The poorest (prosperity 5, 4 known)", 5, 8, 4, 0, False, 1)):
        count, year = pace(*case)
        print(f"  {name:50}{count:5.1f}" + (f"   enters Late Industrial about {year}" if year else ""))
    print("\nThe same with the mod's own start, beside what the record gives them in 1929")
    seats = defaultdict(set)
    for (province, year), place in places().items():
        if year == 1901 and province in baronies():
            seats[place["culture"]].add(baronies()[province][1])
    for culture in ("english", "french", "saxon", "czech", "swedish", "castilian", "russian", "japanese", "han", "persian", "bengali", "yoruba"):
        level = sum(prosperity(1901)[c] for c in seats[culture]) / len(seats[culture])
        known = [[sum(k in knowledge(y)[culture] for k in names) for names in known_by_era()] for y in YEARS]
        (early, late), then = known
        count, _ = pace(level, 13, early, late, LATE in knowledge(1901)[culture], .6 if early + late > 18 else 1)
        print(f"  {culture:12} prosperity {level:3.0f}, knows {early:2} + {late}: finds {count:4.1f}, in the record {sum(then) - early - late}")


@lru_cache(None)
def known_by_era():
    return [[k for k, v in innovations().items() if v[0] == era] for era in (EARLY, LATE)]


# ---------------------------------------------------------------- the world

class World:
    """One start. With industry off it is the mod as it was in 0.1.38."""

    def __init__(self, year, industry=True, best=None, flat=1):
        self.year, self.industry, self.flat = year, industry, flat
        self.level = prosperity(year) if industry else Counter()
        self.best = (define("TAX_AT_MAX_COUNTY_PROSPERITY") if best is None else best) if industry else .25
        self.top, self.lord, self.held = self.realm()
        self.home = {}
        self.county = defaultdict(lambda: [0.0, 0.0, 0])       # tax, levies, holdings
        # History names the people once for each county. An innovation pays in all its holdings (measured).
        self.people = {baronies()[p][1]: place["culture"] for (p, y), place in places().items()
                       if y == year and p in baronies() and place["culture"]}
        self.kind = {}
        self.dues = Counter()
        self.men = Counter()
        self.collect()
        self.income, self.army = {}, {}
        for person in list(self.dues):
            self.total(person)

    def holder(self, title):
        return titles().get(title, {}).get(self.year, {}).get("holder", "0")

    def realm(self):
        top, held, lord = {}, defaultdict(list), {}
        for title, dated in titles().items():
            person = dated[self.year]["holder"]
            if person != "0":
                held[person].append(title)
                if not re.match("[cd]_nf_", title) and (person not in top or RANK.index(title[0]) < RANK.index(top[person][0])):
                    top[person] = title
        for person, own in held.items():
            for title in sorted(own, key=lambda t: RANK.index(t[0])):
                above = titles()[title][self.year]["liege"]
                if title[0] == "b" or above != "0" and self.holder(above) in ("0", person):
                    continue
                if above != "0":
                    lord[person] = self.holder(above)
                if above != "0" or not re.match("[cd]_nf_", title):
                    break
        return top, lord, held

    def known(self, culture):
        """Taxes, eras and arms that a county's or a ruler's culture brings."""
        if not self.industry:
            return Counter(), Counter(), set(), set()
        have, flat, percent = knowledge(self.year).get(culture, set()), Counter(), Counter()
        for key in have:
            if key in innovations():
                flat.update(innovations()[key][1])
                percent.update(innovations()[key][2])
        return flat, percent, {k for k in have if k.startswith("culture_era_")}, {k for k in have if k.startswith("innovation_")}

    def collect(self):
        for (province, year), place in places().items():
            if year != self.year or province not in baronies():
                continue
            barony, county = baronies()[province]
            chief = self.holder(county)
            person = self.holder(barony)
            person = chief if person == "0" else person
            if person == "0":
                continue
            flat, levies = holding(place)
            level = self.level.get(county, 0)
            more, percent, *_ = self.known(self.people.get(county) or place["culture"])
            seat = person not in self.home and self.top.get(person, "b")[0] != "b" and county in self.held[person]
            if seat:
                self.home[person] = county, *self.known(peoples().get(person, place["culture"]))[2:]
                flat["civic"] += SEAT
            flat.update({k: v * self.flat for k, v in more.items()})
            # Prosperity joins the sum with control and local bonuses. Measured in 0.2.0 on 25 December 2026:
            # a county with 3.5 gold at full control pays 1.8 at control 20, and 18.2 with prosperity 100 on top.
            base = 1 + LOCAL + CONTROL + self.best * level / 100
            tax = sum(v * (base + percent[k] + percent["all"]) for k, v in flat.items())
            men = levies * LEVY_LOCAL
            self.county[county][0] += tax
            self.county[county][1] += men
            self.county[county][2] += 1
            if place["holding"] == "church_holding" and person == chief:
                tax, men = tax * LEASE, men * LEVY_LEASE
            elif person != chief and self.top.get(person, "b")[0] == "b":
                self.kind[person], self.lord[person] = place["holding"], chief
            self.dues[person] += tax
            self.men[person] += men
        self.below = defaultdict(list)
        for person, above in self.lord.items():
            self.below[above].append(person)

    def total(self, person, seen=()):
        if person in self.income:
            return self.income[person]
        if person in seen:
            return 0
        money, men = self.dues[person], self.men[person]
        clan = self.top.get(person) in CLANS
        for vassal in self.below[person]:
            paid = self.total(vassal, (*seen, person))
            town = self.kind.get(vassal, "")
            money += paid * (CITY if town == "city_holding" else CLAN if clan else FEUDAL)
            men += self.army.get(vassal, 0) * (LEVY_TOWN if town in ("city_holding", "church_holding") else
                                                     LEVY_CLAN if clan else LEVY_SHARE)
        self.income[person], self.army[person] = money, men
        return money

    def rank(self, letter):
        return [self.income[p] for p, t in self.top.items() if t[0] == letter and self.income.get(p)]

    def regiments(self):
        """Men that all lords from count to duke, and all from king upwards, would keep at rest."""
        wish = wishes() if self.industry else WISH
        men = [0.0, 0.0]
        for person, title in self.top.items():
            if title[0] != "b" and self.income.get(person, 0) > 0:
                high = title[0] in "keh"
                _, eras, arms = self.home.get(person, ("", set(), set()))
                upkeep = FOOT * (price("men_at_arms_maintenance", eras, arms) + MEDIEVAL[self.industry])
                men[high] += wish[high] * self.income[person] / upkeep
        return men

    def war(self, title):
        """Monthly cost of a full war as shares of income, and how long the treasury lasts."""
        person = self.holder(title)
        _, eras, arms = self.home.get(person, ("", set(), set()))
        income = self.income[person]
        # Central Banking takes a tenth off all armies. Regiments are a fixed share of income here, so only levies gain.
        bank = 1 + sum(innovations()[k][3].get("army_maintenance_mult", 0) for k in arms if k in innovations())
        levies = self.army[person] * LEVY_COST * price("levy_maintenance", eras, arms) * bank / income
        regiments = REST * RAISED
        short = levies + regiments + COURT - 1
        return income, self.army[person], levies, levies + regiments, PURSE / short if short > 0 else float("inf")


def growth(before, after):
    """How many times more a county pays than today."""
    return {c: after.county[c][0] / before.county[c][0] for c in after.county if before.county[c][0]}


def heartland(year, size=100):
    """The most prosperous counties of a start: what the plan calls industrial counties."""
    level = prosperity(year)
    return sorted(level, key=lambda c: -level[c])[:size]


def fit(goals=((1901, 5), (1929, 10))):
    """Which values would bring the heartland to five and ten times today. Both answers lie on a straight line."""
    best = define("TAX_AT_MAX_COUNTY_PROSPERITY")
    for year, goal in goals:
        old = World(year, industry=False)
        lands = [c for c in heartland(year) if old.county[c][0]]

        def rise(**chosen):
            found = growth(old, World(year, **chosen))
            return median(found[c] for c in lands)
        now, none, bare = rise(), rise(best=0), rise(flat=0)
        level = median(prosperity(year)[c] for c in lands)
        print(f"{year}: the {len(lands)} most prosperous counties (prosperity {level:.0f}) pay {now:.1f} times today's tax. For {goal} times:\n"
              f"      TAX_AT_MAX_COUNTY_PROSPERITY {best * (goal - none) / (now - none):.1f} instead of {best:g},\n"
              f"      or the flat taxes of the innovations {(goal - bare) / (now - bare):.1f} times as high,\n"
              f"      or prosperity {level + (goal - now) / (now - none) * level:.0f} instead of {level:.0f}")


def share(values, part):
    values = sorted(values)
    return values[min(len(values) - 1, int(part * len(values)))]


def report():
    now = {y: World(y, industry=False) for y in YEARS}
    then = {y: World(y) for y in YEARS}
    print("County tax against today, and typical income a month")
    print(f"{'':22}{'1901 today':>12}{'1901':>9}{'':>8}{'1929 today':>12}{'1929':>9}")
    for name, letter in (("Counts", "c"), ("Dukes", "d"), ("Kings", "k"), ("Emperors", "e")):
        line = f"{name:22}"
        for y in YEARS:
            a, b = median(now[y].rank(letter)), median(then[y].rank(letter))
            line += f"{a:12.1f}{b:9.1f}  x{b / a:4.1f} "
        print(line)
    for y in YEARS:
        rise = growth(now[y], then[y])
        total = sum(c[0] for c in then[y].county.values()) / sum(c[0] for c in now[y].county.values())
        rich = [rise[c] for c in heartland(y) if c in rise]
        poor = [v for c, v in rise.items() if then[y].level.get(c, 0) < 20]
        print(f"{y}: whole world x{total:.1f}; {len(rich)} industrial counties x{median(rich):.1f}, best tenth x{share(rich, .9):.1f}; "
              f"{len(poor)} poor counties x{median(poor):.1f}")
    for y in YEARS:
        print(f"\nGreat powers, {y}   (today -> then)")
        print(f"{'':17}{'income a month':>20}{'levies':>9}{'levies alone':>18}{'a full war':>18}{'purse lasts':>21}   (shares of income)")
        for name, title in POWERS:
            if titles()[title][y]["holder"] == "0":
                continue
            a, b = now[y].war(title), then[y].war(title)
            months = lambda x: "for ever" if x == float("inf") else f"{x:.0f}"
            print(f"{name:17}{a[0]:8.1f} -> {b[0]:6.1f}  {b[1]:9,.0f}{a[2]:10.0%} -> {b[2]:4.0%}{a[3]:10.0%} -> {b[3]:4.0%}"
                  f"{months(a[4]):>11} -> {months(b[4])} months")
        men = now[y].regiments(), then[y].regiments()
        print(f"Private regiments the computer wants: counts and dukes {men[0][0]:,.0f} -> {men[1][0]:,.0f} men, "
              f"kings and emperors {men[0][1]:,.0f} -> {men[1][1]:,.0f} men")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--counties", nargs="*", default=[])
    parser.add_argument("--pace", action="store_true")
    parser.add_argument("--fit", action="store_true")
    parser.add_argument("--yields", action="store_true")
    parser.add_argument("--game", type=Path)
    options = parser.parse_args()
    if options.yields:
        for path, rows in ((YIELDS, yields(options.game)), (PROVINCES, numbered(options.game))):
            with (ROOT / path).open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n", restval="")
                writer.writeheader()
                writer.writerows(rows)
            print(f"{len(rows)} rows written to {path}")
    elif options.pace:
        discoveries()
    elif options.fit:
        fit()
    elif options.counties:
        for y in YEARS:
            before, after = World(y, industry=False), World(y)
            for c in options.counties:
                print(f"{y} {c}: prosperity {after.level.get(c, 0):.0f}, {before.county[c][0]:.2f} -> {after.county[c][0]:.2f} gold a month")
    else:
        report()

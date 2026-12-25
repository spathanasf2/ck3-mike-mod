"""Validate the development sources before packaging either CK3 start."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re

from . import bookmarks, families
from .script import blocks, read, scalar

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
HUMAN = ROOT / "human"
YEARS = (1901, 1929)
RANK = "hekdcb"
EXPECTED = dict(bookmarks=33, cards_1901=56, cards_1929=87, leaders=141,
                backgrounds=33,  legacy=68158, base_titles=19698,
                province_blocks=12125)


def definitions(folder: Path):
    for path in sorted(folder.glob("*.txt")):
        try:
            yield from blocks(read(path))
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc


def indexed(folder: Path, errors: list[str]) -> dict[str, str]:
    result = {}
    for key, body in definitions(folder):
        if key in result:
            errors.append(f"{folder.name}: duplicate ID {key}")
        result[key] = body
    return result


def version(mod: Path) -> str:
    descriptor = read(mod / "descriptor.mod")
    release = scalar(descriptor, "version")
    if not re.fullmatch(r"\d+\.\d+\.\d+", release) or not scalar(descriptor, "name").endswith(" " + release):
        raise ValueError("Invalid descriptor name or version")
    paths = re.findall(r'(?m)^replace_path\s*=\s*"([^"]+)"', descriptor)
    required = {"history/characters", "history/characters/han", "history/cultures", "history/provinces",
                "history/titles", "history/titles/ce3"}
    if set(paths) != required or len(paths) != len(required) or scalar(descriptor, "path"):
        raise ValueError("Invalid replacement paths or launcher path in inner descriptor")
    return release


def dated_titles(records, errors):
    result = {y: {} for y in YEARS}
    reigns = []
    for key, body in records.items():
        if not re.match(r"^[hekdcb]_", key):
            errors.append(f"Unrecognized title key {key}")
            continue
        for stamp, entry in blocks(body):
            if stamp not in ("1901.1.1", "1929.1.1"):
                # An earlier date only says since when the ruler of the start has been there.
                if not re.fullmatch(r"\s*holder\s*=\s*1300\d{6}\s*", entry) or tuple(map(int, stamp.split("."))) > (1929, 1, 1):
                    errors.append(f"{key}: unexpected history date {stamp}")
                else:
                    reigns.append((key, stamp, scalar(entry, "holder")))
                continue
            year = int(stamp[:4])
            if key in result[year]:
                errors.append(f"{key}: duplicate entry {stamp}")
            fields = {}
            for field, value in re.findall(r'(?<!\S)(\w+)\s*=\s*"?([^\s"{}]+)', entry):
                if field in fields:
                    errors.append(f"{key} {year}: duplicate {field}")
                fields[field] = value
            if "type" in fields or "holder" not in fields:
                errors.append(f"{key} {year}: invalid type or missing holder")
            for field in ("liege", "de_jure_liege"):
                parent = fields.get(field, "0")
                if key.startswith("b_") and field in fields:
                    errors.append(f"{key} {year}: baronies cannot script {field}")
                if parent == "0":
                    continue
                if parent not in records or parent[0] not in RANK:
                    errors.append(f"{key} {year}: unknown {field} {parent}")
                elif RANK.index(parent[0]) >= RANK.index(key[0]):
                    errors.append(f"{key} {year}: {field} {parent} must rank higher")
            result[year][key] = fields
        if not key.startswith("c_nf_w20c_") and any(key not in result[y] for y in YEARS):
            errors.append(f"{key} needs both starts")
    for key, stamp, holder in reigns:
        start = 1901 if tuple(map(int, stamp.split("."))) < (1901, 1, 1) else 1929
        if result[start].get(key, {}).get("holder") != holder:
            errors.append(f"{key}: {holder} reigns since {stamp} but does not hold it in {start}")
    return result


def check_holders(titles, characters, errors):
    life = {}
    for key, body in characters.items():
        if key[:2] not in ("11", "12", "13") or len(key) != 10:
            continue
        if not all(scalar(body.split("{", 1)[0], prop) for prop in ("name", "culture", "faith")):
            errors.append(f"{key}: missing name, culture or faith at character scope")
        dates = {}
        for stamp, event in re.findall(r"(\d+\.\d+\.\d+)\s*=\s*\{\s*(birth|death)\s*=\s*yes", body):
            dates[event] = date(*map(int, stamp.split(".")))
        if "birth" not in dates:
            errors.append(f"{key}: missing birth event")
        life[key] = dates
    for year, entries in titles.items():
        day = date(year, 1, 1)
        # Title history persists into the second start until explicitly superseded.
        active = {**titles[1901], **entries} if year == 1929 else entries
        for title, fields in active.items():
            holder = fields.get("holder", "0")
            if holder == "0":
                continue
            if holder not in life:
                errors.append(f"{title} {year}: unknown modern holder {holder}")
                continue
            dates = life[holder]
            if not dates.get("birth", date.max) <= day < dates.get("death", date.max):
                errors.append(f"{title} {year}: {holder} outside lifespan")
            if holder.startswith("11" if year == 1929 else "12"):
                errors.append(f"{title} {year}: wrong placeholder generation {holder}")
        monarch = {1901: "1300000190", 1929: "1300000259"}[year]
        for title in ("e_britannia", "c_middlesex", "b_london"):
            if entries.get(title, {}).get("holder") != monarch:
                errors.append(f"{title} {year}: expected monarch {monarch}")
        if active.get("c_nf_w20c_1901_054", {}).get("holder") != "0":
            errors.append(f"{year}: Albert Edward's administrative title must stay vacant")


def check_seats(titles, errors):
    """A crown or administrative family title alone does not make a player landed."""
    with (HUMAN / "RealmSeats.csv").open(encoding="utf-8-sig", newline="") as f:
        seats = list(csv.DictReader(f))
    with (HUMAN / "ProvinceSeats.csv").open(encoding="utf-8-sig", newline="") as f:
        seats += list(csv.DictReader(f))
    with (ROOT / "data/baronies.csv").open(encoding="utf-8-sig", newline="") as f:
        capitals = {r["managed_by"]: r["barony"] for r in csv.DictReader(f)
                    if r["managed_by"].startswith("c_")}
    for year, records in titles.items():
        # Personal unions and China's secondary empires each need just one seat.
        expected = {v["holder"] for k, v in records.items()
                    if k.startswith(("h_", "e_", "k_", "d_")) and v.get("holder", "").startswith("13")}
        assigned = set()
        for row in seats:
            crown, county = row["title"], row[f"county_{year}"]
            if not county:
                continue
            holder = records.get(crown, {}).get("holder", "")
            if holder not in expected or holder in assigned:
                errors.append(f"{year} {crown}: missing or duplicate seat assignment for {holder}")
            assigned.add(holder)
            entry = records.get(county, {})
            barony = capitals.get(county, "")
            if entry.get("holder") != holder or entry.get("liege") != crown:
                errors.append(f"{year} {crown}: {county} must be in the ruler's personal domain")
            if not barony or records.get(barony, {}).get("holder") != holder:
                errors.append(f"{year} {county}: check county capital {barony}")
        for holder in sorted(expected - assigned):
            errors.append(f"{year} {holder}: missing territorial seat")


def rows(name):
    with (ROOT / "data/people" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def borrowed():
    """CK3's own dynasties that houses of this mod belong to."""
    return {r["dynasty"] for r in rows("ck3_dynasties.csv")}


def installed_checks(game, base, custom, dynasties, errors):
    """Check data keys against a local game installation without bundling game files."""
    def database(folder, pattern):
        return {key for p in (game / "common" / folder).rglob("*.txt")
                for key in re.findall(pattern, read(p), re.M)}

    installed = database("landed_titles", r'^\s*([bcdkeh]_[^\s=#]+)\s*=\s*\{')
    if not installed:
        raise ValueError("--game must point to the CK3 game directory")
    # Our copy of CK3's primogeniture list must differ only by the British line.
    rule = "historical_succession_access_single_heir_succession_law_trigger"
    ours, native = [dict(blocks(read(path / "common/scripted_triggers" / name))).get(rule, "").split()
                    for path, name in ((SOURCE / "mod", "zz_w20c_succession.txt"),
                                       (game, "00_succession_triggers.txt"))]
    britain = ["has_title", "=", "title:e_britannia"]
    if not any(native == ours[:i] + ours[i+3:] for i in range(len(ours)) if ours[i:i+3] == britain):
        errors.append(f"CK3 changed {rule}; update zz_w20c_succession.txt")
    for key in sorted(base - installed):
        errors.append(f"Unknown installed title {key}")
    for key in sorted(borrowed() - database("dynasties", r"^([\w.-]+)\s*=\s*\{")):
        errors.append(f"Unknown installed dynasty {key}")
    text = "\n".join([*custom.values(), *dynasties.values()])
    for field, folder in [("culture", "culture/cultures"), ("faith", "religion/faith_types"),
                          ("rite", "religion/rite_types"), ("trait", "traits")]:
        known = database(folder, r"^([\w.-]+)\s*=\s*\{")
        used = set(re.findall(r'(?m)^\s*' + field + r'\s*=\s*"?([\w.-]+)', text))
        for key in sorted(used - known):
            errors.append(f"Unknown installed {field} {key}")


def validate(mod: Path, game: Path | None = None):
    errors = []
    release = version(mod)
    people, modern, seen = {}, {}, set()
    for key, body in definitions(mod / "history/characters"):
        if key in seen:
            errors.append(f"duplicate character ID {key}")
        seen.add(key)
        if not re.search(r"\bbirth\s*=", body):
            errors.append(f"{key}: no birth entry")
        if re.fullmatch(r"1[123]\d{8}", key):
            modern[key] = body
            if key.startswith("13"):
                people[key] = body
    errors.extend(families.validate(people))
    dynasties = indexed(mod / "common/dynasties", errors)
    houses = indexed(mod / "common/dynasty_houses", errors)
    family = indexed(mod / "common/landed_titles", errors)
    shared = borrowed()
    for key, body in houses.items():
        if scalar(body, "dynasty") not in dynasties.keys() | shared:
            errors.append(f"{key}: missing dynasty")
    friends = set()
    for key, body in people.items():
        for house in re.findall(r'\bdynasty_house\s*=\s*"?([\w.-]+)', body):
            if house not in houses:
                errors.append(f"{key}: unknown house {house}")
        for friend in re.findall(r'\bset_relation_friend\s*=\s*\{([^{}]*)\}', body):
            target = scalar(friend, "target").removeprefix("character:")
            pair = tuple(sorted((key, target)))
            if target == key or target not in people:
                errors.append(f"{key}: invalid friend {target}")
            if pair in friends:
                errors.append(f"{key}: repeated friendship with {target}")
            friends.add(pair)
    records = indexed(mod / "history/titles", errors)
    custom = {t for t in records if t.startswith(("c_nf_w20c_", "d_w20c_", "k_w20c_"))}
    for key in sorted(custom ^ family.keys()):
        errors.append(f"{key}: family definition and history must match")
    for key, body in family.items():
        if scalar(body, "capital") not in records:
            errors.append(f"{key}: unknown family capital")
    titles = dated_titles(records, errors)
    check_holders(titles, modern, errors)
    check_seats(titles, errors)
    errors.extend(bookmarks.validate(mod, people, titles))
    counts = bookmarks.stats(mod)
    counts.update(named=len(people), placeholders=len(modern)-len(people),
                  legacy=len(seen)-len(modern), dynasties=len(dynasties), houses=len(houses),
                  family_titles=len(family), base_titles=len(records)-len(custom),
                  province_blocks=sum(1 for _ in definitions(mod / "history/provinces")))
    planned = dict(named=len(rows("people.csv")) + len(rows("newcomers.csv")), houses=len(rows("houses.csv")),
                   dynasties=sum(not r["key"] for r in rows("dynasties.csv")),
                   placeholders=9440 + sum(1 for _ in re.finditer(r"(?m)^1[12]\d{8} = \{", read(mod / "history/characters/04_w20c_map_rulers.txt"))))
    for key, expected in {**EXPECTED, **planned}.items():
        if counts[key] != expected:
            errors.append(f"{key}: expected {expected}, found {counts[key]}")
    if game:
        installed_checks(game, records.keys() - custom, modern, dynasties, errors)
    return {"version": release, "installed_game_checked": game is not None,
            "counts": counts, "errors": errors}


def check(game=None):
    report = validate(SOURCE / "mod", game)
    print(json.dumps(report, indent=2))
    if report["errors"]:
        raise SystemExit(1)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path)
    check(parser.parse_args().game)

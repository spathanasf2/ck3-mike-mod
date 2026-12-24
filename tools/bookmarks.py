"""Cross-check the CK3 selector against exact-date history and packaged assets."""

import re
from datetime import date
from pathlib import Path

from .script import blocks, read, scalar


def _entries(mod: Path, folder: str):
    for path in sorted((mod / "common/bookmarks" / folder).glob("*.txt")):
        yield from blocks(read(path))


def _cards(body: str):
    return [card for key, card in blocks(body) if key == "character"]


def _date(value: str) -> date | None:
    try:
        year, month, day = map(int, value.split("."))
        return date(year, month, day)
    except (ValueError, OverflowError):
        return None


# The shipped regional backgrounds share identical bytes. Reuse the same
# selector art under CK3's required filename until this page has its own.
WESTMINSTER = "bm_w20c_1929_westminster"


def _background(mod: Path, key: str) -> Path:
    return mod / "gfx/interface/bookmarks" / f"{key}.dds"


def background_source(mod: Path, key: str) -> Path:
    path = _background(mod, key)
    if key == WESTMINSTER and not path.exists():
        return _background(mod, "bm_w20c_1929_europe_09")
    return path


def shared_backgrounds(mod: Path):
    """Publish a second filename only when dedicated art is absent."""
    dest = _background(mod, WESTMINSTER)
    src = background_source(mod, WESTMINSTER)
    if src != dest:
        yield dest.relative_to(mod).as_posix(), src.read_bytes()


def stats(mod: Path) -> dict[str, int]:
    """Count cards per start, counting a returning leader only once overall."""
    totals = dict(bookmarks=0, cards_1901=0, cards_1929=0, backgrounds=0)
    leaders = set()
    for key, body in _entries(mod, "bookmarks"):
        totals["bookmarks"] += 1
        totals["backgrounds"] += background_source(mod, key).is_file()
        start = _date(scalar(body, "start_date"))
        cards = _cards(body)
        if start and start.year in (1901, 1929):
            totals[f"cards_{start.year}"] += len(cards)
        leaders.update(scalar(card, "history_id") for card in cards)
    totals["leaders"] = len(leaders - {""})
    return totals


def _labels(mod: Path, errors: list[str]) -> set[str]:
    labels = set()
    for path in sorted((mod / "localization/english").rglob("*.yml")):
        text = read(path)
        for key, value in re.findall(r'^[ \t]*((?:bm|bookmark)_\w+):\d*[ \t]+"(.*)"', text, re.M):
            if not key.startswith(("bookmark_w20c_", "bm_w20c_", "bm_group_w20c_")):
                errors.append(f"{path.name}: unrelated bookmark override {key}")
            if key in labels:
                errors.append(f"{path.name}: duplicate localization {key}")
            if value.strip():
                labels.add(key)
    return labels


def _check_person(person: str, card: str, start: date, label: str, errors: list[str]):
    # Dated changes can appear out of order, e.g. the 1917 Windsor house change.
    house = scalar(person, "dynasty_house")
    culture = scalar(person, "culture")
    born = died = None
    events = [(day, body) for stamp, body in blocks(person) if (day := _date(stamp))]
    for day, body in sorted(events, key=lambda item: item[0]):
        if scalar(body, "birth") == "yes":
            born = day
        if scalar(body, "death") == "yes":
            died = day
        if day <= start:
            house = scalar(body, "dynasty_house", house)
            culture = scalar(body, "culture", culture)

    for field, expected in [
        ("dynasty_house", house),
        ("culture", culture),
        ("type", "female" if scalar(person, "female") == "yes" else "male"),
    ]:
        actual = scalar(card, field)
        if not expected or actual != expected:
            errors.append(f"{label}: {field} {actual!r}, history has {expected!r}")

    display = scalar(card, "birth")
    if not born or born != _date(display):
        errors.append(f"{label}: birth {display!r}, history has {born}")
    if (born and born > start) or (died and died <= start):
        errors.append(f"{label}: character is not alive on {start}")


def validate(
    mod: Path, people: dict[str, str], titles: dict[int, dict[str, dict[str, str]]]
) -> list[str]:
    """Compare each card with its own start. Unscripted governments have no fixed value."""
    errors = []
    labels = _labels(mod, errors)
    houses = {
        key
        for path in (mod / "common/dynasty_houses").glob("*.txt")
        for key, _ in blocks(read(path))
    }
    groups = {}
    for key, body in _entries(mod, "groups"):
        if key in groups:
            errors.append(f"duplicate bookmark group {key}")
        groups[key] = _date(scalar(body, "default_start_date"))
        if key not in labels:
            errors.append(f"missing English localization {key}")

    bookmarks = set()
    names = set()
    selected = set()
    for key, body in _entries(mod, "bookmarks"):
        if key in bookmarks:
            errors.append(f"duplicate bookmark {key}")
        bookmarks.add(key)
        for field in (key, key + "_desc"):
            if field not in labels:
                errors.append(f"missing English localization {field}")
        art = background_source(mod, key)
        if not art.is_file():
            errors.append(f"missing bookmark background {art.name}")
        else:
            with art.open("rb") as stream:
                header = stream.read(129)
            if len(header) < 129 or not header.startswith(b"DDS |\x00\x00\x00"):
                errors.append(f"invalid bookmark background {art.name}")

        start = _date(scalar(body, "start_date"))
        if not start or start.year not in (1901, 1929) or (start.month, start.day) != (1, 1):
            errors.append(f"{key}: invalid start_date {scalar(body, 'start_date')!r}")
            continue
        group = scalar(body, "group")
        if group != f"bm_group_w20c_{start.year}" or groups.get(group) != start:
            errors.append(f"{key}: missing or mismatched group {group!r} for {start}")
        if not key.startswith(f"bm_w20c_{start.year}_") or scalar(body, "is_playable") != "yes":
            errors.append(f"{key}: expected a playable bookmark for {start}")

        cards = _cards(body)
        if not cards:
            errors.append(f"{key}: no character cards")
        for card in cards:
            name = scalar(card, "name")
            person_id = scalar(card, "history_id")
            label = f"{key} {name} ({person_id})"
            if name not in labels or not name.startswith(f"bookmark_w20c_{start.year}_"):
                errors.append(f"{label}: missing or mismatched English localization")
            if name in names or (start, person_id) in selected:
                errors.append(f"{label}: duplicate selector card")
            names.add(name)
            selected.add((start, person_id))
            house = scalar(card, "dynasty_house")
            if house and house not in houses:
                errors.append(f"{label}: unknown dynasty_house {house!r}")
            if house and not re.fullmatch(r"[1-9]\d*", scalar(card, "dynasty_splendor_level")):
                errors.append(f"{label}: dynasty_splendor_level must be positive")
            if person_id not in people:
                errors.append(f"{label}: missing character history")
            else:
                _check_person(people[person_id], card, start, label, errors)

            title = scalar(card, "title")
            record = titles.get(start.year, {}).get(title)
            if not record:
                errors.append(f"{label}: missing title {title!r} on {start}")
                continue
            if record.get("holder") != person_id:
                errors.append(f"{label}: {title} holder is {record.get('holder')} on {start}")
            government = scalar(card, "government")
            scripted = record.get("government")
            if not government or (scripted and scripted != government):
                errors.append(f"{label}: government {government!r}, {title} has {scripted!r}")
    return errors

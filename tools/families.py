"""Static checks for the named 20th Century Wars character histories."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from graphlib import CycleError, TopologicalSorter
import re


@dataclass
class _Person:
    name: str = ""
    female: bool = False
    parents: dict[str, str] = field(default_factory=dict)
    dates: dict[str, date] = field(default_factory=dict)
    marriages: list[tuple[date, str, str]] = field(default_factory=list)


# Match complete assignments, including quoted names, and track dated scopes.
# A name/house/faith change can share a date block with a marriage.
_TOKEN = re.compile(r'([\w.]+)\s*=\s*("(?:[^"\\]|\\.)*"|[^\s{}=]+|\{)|\}')


def _read(key: str, body: str, errors: list[str]) -> _Person:
    person = _Person()
    scopes = []
    for match in _TOKEN.finditer(body):
        field_name, value = match.groups()
        if field_name is None:
            if scopes:
                scopes.pop()
            continue
        if value == "{":
            scopes.append(field_name)
            continue
        value = value.strip('"')
        if field_name == "name" and not scopes:
            person.name = value
        elif field_name == "female":
            person.female = value == "yes"
        elif field_name in ("father", "mother"):
            if field_name in person.parents:
                errors.append(f"{key} has multiple {field_name} fields")
            person.parents[field_name] = value
        elif field_name in ("birth", "death", "add_spouse", "remove_spouse"):
            when = scopes[-1] if scopes else ""
            try:
                day = date(*map(int, when.split(".")))
            except (TypeError, ValueError, OverflowError):
                errors.append(f"{key} invalid {field_name} date {when!r}")
                continue
            if field_name in ("birth", "death"):
                if field_name in person.dates or value != "yes":
                    errors.append(f"{key} duplicate or invalid {field_name}")
                person.dates[field_name] = day
            else:
                person.marriages.append((day, field_name, value))
    if not person.name:
        errors.append(f"{key} missing name")
    if len(person.dates) != 2:
        errors.append(f"{key} expected one birth and one death")
    elif person.dates["death"] < person.dates["birth"]:
        errors.append(f"{key} death before birth")
    return person


def _age(birth: date, day: date) -> int:
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def validate(people: dict[str, str]) -> list[str]:
    """Check comment-free inner character blocks, excluding map placeholders.

    Age bounds are review thresholds for this historical roster. A death on
    the birth date is valid, as is a birth within 310 days of a father's death.
    """
    errors = []
    records = {k: _read(k, v, errors) for k, v in people.items()}
    identities = {}
    events = defaultdict(set)
    for key, person in records.items():
        birth = person.dates.get("birth")
        if person.name and len(person.dates) == 2:
            # A title appended after a comma must not hide a repeated person.
            name = " ".join(person.name.partition(",")[0].casefold().split())
            identity = (name, birth, person.dates["death"])
            other = identities.setdefault(identity, key)
            if other != key:
                errors.append(f"{key} and {other} duplicate identity {person.name}")

        if len(set(person.parents.values())) < len(person.parents):
            errors.append(f"{key} has the same father and mother")
        for role, target in person.parents.items():
            parent = records.get(target)
            if target == key or not parent:
                errors.append(f"{key} {role} is self or missing ({target})")
                continue
            if parent.female != (role == "mother"):
                errors.append(f"{key} {role} {target} has conflicting gender")
            if birth and "birth" in parent.dates:
                age = _age(parent.dates["birth"], birth)
                if age < 0:
                    errors.append(f"{key} {role} {target} born after child")
                elif not 12 <= age <= (60 if role == "mother" else 90):
                    errors.append(f"{key} {role} {target} implausible age {age} at birth")
            if birth and "death" in parent.dates:
                days = (birth - parent.dates["death"]).days
                if days > (0 if role == "mother" else 310):
                    unit = "day" if days == 1 else "days"
                    errors.append(f"{key} born {days} {unit} after {role} {target} died")

        if len(set(person.marriages)) != len(person.marriages):
            errors.append(f"{key} duplicate spouse event")
        for day, action, target in person.marriages:
            if target == key or target not in records:
                errors.append(f"{key} {action} is self or missing ({target})")
                continue
            pair = tuple(sorted((key, target)))
            events[pair].add((day, action))

    try:
        order = TopologicalSorter({k: p.parents.values() for k, p in records.items()})
        order.prepare()
    except CycleError as exc:
        errors.append("parent cycle " + " -> ".join(exc.args[1]))

    # Count a mirrored pair of commands as one event, regardless of file order.
    for (a, b), timeline in events.items():
        if a in records[b].parents.values() or b in records[a].parents.values():
            errors.append(f"{a} and {b} are both parent/child and spouses")
        married = False
        for day, action in sorted(timeline):
            for key in (a, b):
                dates = records[key].dates
                if len(dates) == 2 and (_age(dates["birth"], day) < 12 or day > dates["death"]):
                    errors.append(f"{a} and {b} invalid {action} date {day} for {key}")
            if married == (action == "add_spouse"):
                errors.append(f"{a} and {b} inconsistent {action} on {day}")
            married = action == "add_spouse"
    return errors

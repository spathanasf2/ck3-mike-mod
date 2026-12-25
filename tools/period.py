"""Keep the Middle Ages out of both starts.

CK3's own history gave this mod 68,158 old characters, moved 722 years forward. 11,862 of them never
die, so Genghis Khan, Saladin and Barbarossa would be alive in 1901 and 1929. In test saves they were
a fifth to a quarter of everybody in the world. None holds a title or is related to the mod's own
people. The packaged history lays them to rest on the last day of 1900. The source file stays as it is.

    python -m tools.period                print how many old characters are laid to rest
    python -m tools.period --game PATH    has CK3 changed a rule that this mod replaces?
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re

from .legacy import HISTORY
from .script import blocks, read
from .validate import SOURCE

START, LAST_DAY = (1901, 1, 1), "1900.12.31"
COUNT = 11862
KEEP = frozenset()      # old characters who shall live on, by history ID as bytes
_TOKEN = re.compile(rb'"[^"\n]*"|#[^\n]*|[{}]')
_KEY = re.compile(rb"([\w.-]+)\s*=?\s*$")      # CK3 forgot one equals sign
_COMMENT = re.compile(rb"#[^\n]*")


def people(history):
    """Yield (ID, dated entries, offset of the closing brace). An entry is (date, start, end)."""
    depth, person, entries, since = 0, None, [], 0
    for token in _TOKEN.finditer(history):
        if token[0] == b"{":
            if depth < 2:
                key = _KEY.search(history, since, token.start())
                if not key:
                    raise ValueError(f"missing key at offset {token.start()}")
                if depth == 0:
                    person, entries = key[1], []
                else:
                    opened = key
            depth += 1
            since = token.end()
        elif token[0] == b"}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"extra closing brace at offset {token.start()}")
            if depth == 1 and re.fullmatch(rb"-?\d+\.\d+\.\d+", opened[1]):
                entries.append((tuple(map(int, opened[1].split(b"."))), opened.start(), token.end()))
            elif depth == 0:
                yield person, entries, token.start()
            since = token.end()
    if depth:
        raise ValueError(f"unclosed character {person}")


def living(history):
    """The old characters CK3 would find alive at either start."""
    for person, entries, end in people(history):
        born = died = None
        for day, a, b in entries:
            text = _COMMENT.sub(b"", history[a:b])
            if re.search(rb"\bbirth\s*=", text):
                born = day
            if re.search(rb"\bdeath\s*=", text):
                died = day
        if born and born < START and not (died and died <= START) and person not in KEEP:
            yield person, entries, end


def rest(history):
    """Let them die before the first start. Entries after that day would address the dead, so they go.
    Every line keeps its number."""
    parts, last = [], 0
    for _, entries, end in living(history):
        for day, a, b in entries:
            if day >= START:
                parts += [history[last:a], b"\n" * history.count(b"\n", a, b)]
                last = b
        parts += [history[last:end], b"\t%s = { death = yes } " % LAST_DAY.encode()]
        last = end
    return b"".join(parts) + history[last:]


# What this mod replaces in CK3 1.21.2, and the fingerprint of the original.
OFFICE = ["government_has_flag", "=", "w20c_civil_office"]
REPLACED = {
    "scripted_triggers/00_great_holy_war_triggers.txt": {
        "valid_ghw_target_trigger": "b5e380989aac4fb0",
        "suitable_faith_for_directed_ghw_trigger": "446137fcd77bcb1d",
        "suitable_faith_for_any_ghw_trigger": "6333deec5f620a42",
    },
    "scripted_triggers/pam_heresy_triggers.txt": {
        "pam_heresy_c3_eligible_trigger": "20a2285647367ecd",
    },
    "scripted_triggers/10_ach_scripted_triggers.txt": {
        "coronation_trigger": "0cb412d5689dfe89",
    },
    "script_values/06_ce1_epidemics_values.txt": {
        "outbreak_chance_major_mult_value": "ad2d8323e97a92e9",
        "outbreak_chance_apocalyptic_mult_value": "9d9da98e84dfa599",
    },
}


def fingerprint(body):
    return sha256(" ".join(body.split()).encode()).hexdigest()[:16]


def changed(game):
    """The rules of CK3 that no longer read as they did when this mod replaced them."""
    result = []
    for path, rules in REPLACED.items():
        native = dict(blocks(read(Path(game) / "common" / path)))
        result += [key for key, mark in rules.items() if fingerprint(native.get(key, "")) != mark]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, help="Path to the installed CK3 game directory")
    game = parser.parse_args().game
    if game:
        found = changed(game)
        print("\n".join(f"CK3 changed {key}. Review our copy." for key in found) or "CK3's own rules are unchanged.")
    else:
        print(f"{sum(1 for _ in living((SOURCE / 'mod' / HISTORY).read_bytes())):,} old characters are laid to rest")

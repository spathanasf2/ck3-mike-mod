"""Repairs applied while packaging, so the editable history stays as written."""
from datetime import date
from hashlib import sha256
import re

from .script import blocks

PROVINCES = "history/provinces/00_w20c_consolidated_province_history.txt"
CHILDHOOD = ("rowdy", "charming", "curious", "pensive", "bossy")
TRADE_POSTS = 58
_POST = re.compile(r"\btrade_post\s*=\s*\{")
_PERSON = re.compile(r"(?m)^(13\d{8})\s*=\s*\{")
_BIRTH = re.compile(r"(\d+)\.(\d+)\.(\d+)\s*=\s*\{\s*birth\s*=\s*yes")
_DEATH = re.compile(r"(\d+)\.(\d+)\.(\d+)\s*=\s*\{\s*death\s*=")


def _end(text, start):
    """Offset after the brace that closes a block. Comments may hold braces."""
    depth = 1
    for token in re.compile(r'"[^"\n]*"|#[^\n]*|[{}]').finditer(text, start):
        depth += {"{": 1, "}": -1}.get(token[0], 0)
        if not depth:
            return token.end()
    raise ValueError(f"Unclosed block at {start}")


def trade_posts(text):
    """Blank trade posts owned by medieval merchants. Keep every line number."""
    parts, last, count = [], 0, 0
    for match in _POST.finditer(text):
        if match.start() < last or text.rfind("#", text.rfind("\n", 0, match.start()) + 1, match.start()) >= 0:
            continue
        end = _end(text, match.end())
        parts += [text[last:match.start()], "\n" * text.count("\n", match.start(), end)]
        last, count = end, count + 1
    if count != TRADE_POSTS:
        raise ValueError(f"Expected {TRADE_POSTS} medieval trade posts, found {count}")
    return "".join(parts) + text[last:]


def childhood(text):
    """Give each child alive at a start one childhood trait, and let it lapse at 16."""
    parts, last, found = [], 0, []
    for match in _PERSON.finditer(text):
        end = _end(text, match.end())
        body = text[match.end():end]
        birth = _BIRTH.search(body)
        if not birth:
            raise ValueError(f"{match[1]}: missing birth")
        born = tuple(map(int, birth.groups()))
        death = _DEATH.search(body)
        died = tuple(map(int, death.groups())) if death else (9999, 1, 1)
        for year in (1901, 1929):
            today = date(year, 1, 1)
            age = year - born[0] - (born[1:] > (1, 1))
            if not 3 <= age <= 15 or died <= (today.year, 1, 1):
                continue
            trait = CHILDHOOD[int(sha256(match[1].encode()).hexdigest(), 16) % len(CHILDHOOD)]
            if any(re.search(rf"\btrait\s*=\s*{t}\b", body) for t in CHILDHOOD):
                continue
            adult = (born[0] + 16, *born[1:])
            entry = f"\n\t{year}.1.1 = {{ trait = {trait} }}"
            if adult < died:
                entry += f"\n\t{adult[0]}.{adult[1]}.{adult[2]} = {{ remove_trait = {trait} }}"
            parts += [text[last:end - 1].rstrip("\n"), entry, "\n"]
            last = end - 1
            found.append((match[1], year))
    return "".join(parts) + text[last:], found

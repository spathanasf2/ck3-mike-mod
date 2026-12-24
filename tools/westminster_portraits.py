"""Check a CK3 dump_bookmark_portraits export for the six Westminster characters."""
import argparse
from pathlib import Path
import re

from . import bookmarks
from .script import blocks, read, scalar
from .validate import SOURCE


def collect(folder, mod=SOURCE / "mod"):
    """Read only the Westminster files. Leave other bookmark dates and portraits alone."""
    page = dict(bookmarks._entries(mod, "bookmarks"))[bookmarks.WESTMINSTER]
    records = {}
    for card in bookmarks._cards(page):
        key = scalar(card, "name")
        if not re.fullmatch(r"bookmark_w20c_1929_\w+", key) or key in records:
            raise ValueError(f"Unexpected bookmark key {key!r}")
        path = folder / (key + ".txt")
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing a local export for {key}")
        text = read(path)
        ids = re.findall(r"(?m)^#\s*History database id:\s*(\d+)\s*$", text)
        if ids != [scalar(card, "history_id")]:
            raise ValueError(f"{key}: history ID does not match the 1929 character")
        entries = list(blocks(text))
        if len(entries) != 1 or entries[0][0] != key:
            raise ValueError(f"{key}: expected one matching portrait")
        body = entries[0][1]
        if scalar(body, "type") != scalar(card, "type"):
            raise ValueError(f"{key}: portrait type does not match the card")
        if not dict(blocks(body)).get("genes", "").strip():
            raise ValueError(f"{key}: missing portrait genes")
        records[key] = text
    if len(records) != 6:
        raise ValueError("Expected exactly six Westminster cards")
    return records


def install(folder, mod=SOURCE / "mod"):
    records = collect(folder, mod)
    destination = mod / "common/bookmark_portraits"
    existing = {key for path in destination.rglob("*.txt") for key, _ in blocks(read(path))}
    if existing.intersection(records):
        raise ValueError("These portraits already exist. Review them before updating.")
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "w20c_westminster.txt"
    with path.open("xb") as output:
        output.write(("\n\n".join(text.strip() for text in records.values()) + "\n").encode("utf-8-sig"))
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory holding the game's per-character text files")
    parser.add_argument("--install", action="store_true", help="Add the verified records to the project without overwriting")
    args = parser.parse_args()
    try:
        if args.install:
            print(install(args.folder))
        else:
            for name in collect(args.folder):
                print("Verified", name)
    except (ValueError, OSError) as problem:
        parser.error(str(problem))

"""Validate and assemble a deterministic Windows-ready CK3 release archive."""
import argparse
import csv
from pathlib import Path
import re
import tempfile
import zipfile

from . import bookmarks, legacy, markers, names, period, prosperity, repairs, westminster
from .script import blocks, read, scalar
from .validate import HUMAN, ROOT, SOURCE, RANK, check

MOD = SOURCE / "mod"
TITLES = "history/titles/00_w20c_consolidated_title_history.txt"
PEOPLE = ["history/characters/00_w20c_people.txt", "history/characters/01_w20c_placeholders.txt",
          "history/characters/02_w20c_electors.txt", "history/characters/03_w20c_return.txt",
          "history/characters/04_w20c_map_rulers.txt", "history/characters/05_w20c_newcomers.txt"]


def exclusions():
    # CK3 skips county capitals. Other listed baronies lack a holding at both starts.
    with (ROOT / "data/baronies.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    by_key = {r["barony"]: (r["holder_1901"], r["holder_1929"]) for r in rows}
    if len(by_key) != len(rows) or len(rows) != 4780:
        raise ValueError("Recheck the 1.21.2 barony exceptions before packaging")
    return by_key


STARTS = ("1901.1.1", "1929.1.1")


def reigning(body: str) -> str:
    """CK3 counts a reign from the last entry that names a holder. The source names him again
    at each start, for the tools. Leave that out when he came to the title on an earlier day."""
    out, last, holder, since = [], 0, "", False
    for m in re.finditer(r"\n\t(\d+\.\d+\.\d+) = \{\n\t\tholder = (\d+)\n", body):
        if m[1] not in STARTS:
            holder, since = m[2], True
        elif since and m[2] == holder:
            out += [body[last:m.start()], f"\n\t{m[1]} = {{\n"]
            last = m.end()
        else:
            holder, since = m[2], False
    return "".join(out) + body[last:]


def render_titles(text: str, excluded: dict[str, tuple[str, str]]) -> str:
    """Resolve the higher titles first on each date, preserving order within each rank."""
    by_rank = {rank: [] for rank in RANK}
    pending = set(excluded)
    for key, body in blocks(text):
        if key.startswith("b_"):
            holders = {stamp: scalar(fields, "holder") for stamp, fields in blocks(body)}
            pair = holders.get("1901.1.1"), holders.get("1929.1.1")
            if key in pending or pair == ("0", "0"):
                if key in pending and pair != excluded[key]:
                    raise ValueError(f"{key}: barony holders changed, recheck the exception")
                if re.search(r"(?<!\S)(?!holder\b|\d+\.)\w+\s*=", body):
                    raise ValueError(f"{key}: cannot omit new barony history fields")
                pending.discard(key)
                continue
        by_rank[key[0]].append(f"{key} = {{{reigning(body)}}}\n")
    if pending:
        raise ValueError(f"Stale barony exceptions, including {min(pending)}")
    return "\n".join(record for group in by_rank.values() for record in group)


def content():
    """Produce runtime paths and bytes, excluding tests and local profile files."""
    delimiter = "\n# W20C_SOURCE_BOUNDARY\n"
    people, _ = repairs.childhood(delimiter.join(read(MOD / p) for p in PEOPLE))
    history, labels = names.render(people)
    generated = dict(zip(PEOPLE, history.split(delimiter), strict=True))
    generated[TITLES] = prosperity.render(render_titles(read(MOD / TITLES), exclusions()))
    generated[repairs.PROVINCES] = repairs.trade_posts(read(MOD / repairs.PROVINCES))
    for p in sorted(MOD.rglob("*")):
        if p.is_file() and p.suffix in {".txt", ".mod", ".dds", ".yml"}:
            key = p.relative_to(MOD).as_posix()
            data = generated[key].encode("utf-8-sig") if key in generated else p.read_bytes()
            yield key, period.rest(legacy.render(data)) if key == legacy.HISTORY else data
    yield "localization/english/w20c_names_l_english.yml", labels.encode("utf-8-sig")
    yield from bookmarks.shared_backgrounds(MOD)
    yield from markers.generate(MOD)
    yield from westminster.generate()


def documentation(folder=HUMAN):
    """Publish listed guides, leaving review lines and personal files in the workspace."""
    for name in (ROOT / "data/release_docs.txt").read_text(encoding="utf-8").splitlines():
        doc = folder / name
        data = doc.read_bytes()
        if doc.suffix == ".txt":
            bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
            data = bom + b"".join(line for line in data[len(bom):].splitlines(keepends=True)
                                   if not line.lstrip().startswith(b">>"))
        yield ("README.txt" if name == "PlayerGuide.txt" else f"Documentation/{name}"), data


def archive_entries(release):
    folder = f"mod/20th_Century_Wars_{release}"
    outer = read(MOD / "descriptor.mod").rstrip() + f'\npath="{folder}"\n'
    yield folder + ".mod", outer.encode("utf-8-sig")
    for path, data in content():
        yield f"{folder}/{path}", data
    yield from documentation()


def build(game=None):
    release = check(game)["version"]
    destination = ROOT / "releases" / f"20th_Century_Wars_v{release}.zip"
    destination.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        pending = Path(directory) / destination.name
        with zipfile.ZipFile(pending, "w") as archive:
            for name, data in archive_entries(release):
                if name in archive.NameToInfo:
                    raise ValueError(f"Duplicate path {name}")
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        with zipfile.ZipFile(pending) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f"ZIP verification failed on {bad}")
        pending.replace(destination)
    print(f"Built {destination} ({destination.stat().st_size:,} bytes)")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, help="Path to the installed CK3 game directory")
    build(parser.parse_args().game)

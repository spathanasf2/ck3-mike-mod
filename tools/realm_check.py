"""Generate a read-only on_game_start diagnostic for disposable CK3 profiles."""
import re
from pathlib import Path

from tools.script import blocks, read


def _counties(body: str):
    for name, child in blocks(body):
        if name.startswith("c_"):
            yield name
        elif name.startswith(("k_", "d_")):
            yield from _counties(child)


def _british_counties(game: Path) -> list[str]:
    titles = game / "common" / "landed_titles"
    counties = []
    for source in sorted(titles.glob("*.txt")):
        text = read(source)
        if "e_britannia" not in text:
            continue
        # Vanilla also uses color = hsv{ ... }, outside our simple block grammar.
        text = re.sub(r"=\s*(?:hsv|hsv360|rgb)\s*(?=\{)", "= ", text)
        for name, body in blocks(text):
            if name == "e_britannia":
                counties.extend(_counties(body))
    unique = set(counties)
    if len(counties) != 93 or len(unique) != 93:
        raise ValueError(f"Expected 93 distinct counties under e_britannia in {titles}, "
                         f"found {len(counties)} records and {len(unique)} unique IDs")
    # Vanilla places these in Norway. Both mod bookmarks place them in Scotland.
    islands = {"c_orkney", "c_shetland"}
    if unique & islands:
        raise ValueError("Northern Isles already in e_britannia, review the 95-county test")
    return sorted(unique | islands)


def generate(game: Path, year: int) -> str:
    """Append the returned text to the test copy of zz_w20c_probe.txt."""
    if year not in (1901, 1929):
        raise ValueError("Expected the 1901 or 1929 bookmark")
    output = [f"""
on_game_start = {{ on_actions = {{ w20c_counties }} }}
w20c_counties = {{
    trigger = {{ game_start_date = {year}.1.1 }}
    effect = {{
"""]
    for county in _british_counties(game):
        label = f"W20C_COUNTY {county}"
        output.append(f'''        if = {{
            limit = {{ exists = title:{county}.holder }}
            title:{county}.holder = {{
                if = {{ limit = {{ this = title:e_britannia.holder }} debug_log = "{label} domain" }}
                else_if = {{ limit = {{ is_independent_ruler = yes }} debug_log = "{label} independent" }}
                else_if = {{ limit = {{ liege = title:e_britannia.holder }} debug_log = "{label} direct" }}
                else_if = {{ limit = {{ top_liege = title:e_britannia.holder }} debug_log = "{label} indirect" }}
                else = {{ debug_log = "{label} other" }}
            }}
        }}
        else = {{ debug_log = "{label} vacant" }}
''')
    output.append("    }\n}\n")
    return "".join(output)

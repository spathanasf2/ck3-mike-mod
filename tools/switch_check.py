"""Read-only switch diagnostics for disposable CK3 test profiles."""
import re
from pathlib import Path

from .script import blocks, scalar
from .validate import RANK, YEARS, definitions


def targets(mod: Path, year: int) -> dict[str, str]:
    """Cover all empires, territorial cards and each named ruler's highest rank."""
    if year not in YEARS:
        raise ValueError("Expected the 1901 or 1929 bookmark")
    stamp = f"{year}.1.1"
    cards = {}
    for _, bookmark in definitions(mod / "common/bookmarks/bookmarks"):
        if scalar(bookmark, "start_date") == stamp:
            for key, card in blocks(bookmark):
                title = scalar(card, "title")
                if key == "character" and not title.startswith("c_nf_"):
                    cards[title] = scalar(card, "history_id")

    highest = {}
    selected = {}
    for title, body in definitions(mod / "history/titles"):
        if title.startswith(("b_", "c_nf_")):
            continue
        # The package names a ruler once, on the day of his accession.
        holder, start = "0", tuple(map(int, stamp.split(".")))
        for date, entry in blocks(body):
            if tuple(map(int, date.split("."))) <= start:
                holder = scalar(entry, "holder", holder)
        if holder == "0":
            continue
        if title.startswith(("e_", "h_")) or title in cards:
            selected[title] = holder
        if holder.startswith("13"):
            # Prefer the featured title in a personal union at the same rank.
            candidate = (RANK.index(title[0]), title not in cards, title)
            highest[holder] = min(candidate, highest.get(holder, candidate))
    selected.update({title: holder for holder, (_, _, title) in highest.items()})
    for title, holder in cards.items():
        if selected.get(title) != holder:
            raise ValueError(f"{year} bookmark holder for {title} disagrees with history")
    return dict(sorted(selected.items()))


# is_character_allowed_to_be_player in CK3's common/scripted_rules/00_rules.txt
# falls back to adventurer checks if is_playable_character fails. Record the
# engine predicate independently of the government/DLC gates and land checks.
_CHECKS = [
    ("is_alive = yes", "alive", "dead"),
    ("is_ruler = yes", "ruler", "nonruler"),
    ("is_playable_character = yes", "playable", "unplayable"),
    ("is_independent_ruler = yes", "independent", "vassal"),
    ("is_landed = yes", "landed", "landless"),
    ("any_held_county = { is_titular = no }", "county", "no_county"),
    ("exists = capital_province", "capital", "no_capital"),
    ("exists = capital_county.holder this = capital_county.holder "
     "exists = capital_province.barony.holder this = capital_province.barony.holder",
     "own_capital", "other_capital"),
    ("any_held_title = { is_noble_family_title = yes }", "family", "no_family"),
    ("has_domicile = yes", "domicile", "no_domicile"),
]

_GOVERNMENTS = ("feudal", "administrative", "clan", "tribal", "republic",
                "theocracy", "mercenary", "holy_order", "landless_adventurer", "merchant")


def generate(mod: Path, year: int, seats: dict[str, str] | None = None) -> str:
    """Append the returned text to the test copy of zz_w20c_probe.txt."""
    rulers = targets(mod, year)
    output = [f"""
on_game_start = {{ on_actions = {{ w20c_switch }} }}
w20c_switch = {{
    trigger = {{ game_start_date = {year}.1.1 }}
    effect = {{
"""]
    for title, holder in rulers.items():
        label = f"W20C_SWITCH {title}"
        output.append(f"""        if = {{
            limit = {{ exists = title:{title}.holder }}
            title:{title}.holder = {{
""")
        checks = [(f"this = character:{holder}", "matched", "mismatch"),
                  (f"primary_title = title:{title}", "primary", "secondary")]
        if seats and title in seats:
            checks.append((f"this = title:{seats[title]}.holder", "seat", "missing_seat"))
        for condition, yes, no in checks + _CHECKS:
            output.append(f'''                if = {{ limit = {{ {condition} }} debug_log = "{label} {yes}" }}
                else = {{ debug_log = "{label} {no}" }}
''')
        for index, name in enumerate(_GOVERNMENTS):
            branch = "if" if index == 0 else "else_if"
            output.append(f'''                {branch} = {{ limit = {{ government_has_flag = government_is_{name} }} debug_log = "{label} gov_{name}" }}
''')
        output.append(f'''                else = {{ debug_log = "{label} gov_other" }}
            }}
        }}
        else = {{ debug_log = "{label} vacant" }}
''')
    output.append("    }\n}\n")
    return "".join(output)


def parse(log_text: str) -> dict[str, set[str]]:
    """Group W20C_SWITCH observations from a single profile's debug.log."""
    results = {}
    for title, tag in re.findall(r"(?m)\bW20C_SWITCH ([\w-]+) (\w+)\r?$", log_text):
        results.setdefault(title, set()).add(tag)
    return results

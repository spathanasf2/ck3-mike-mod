"""Build the English character name table without changing editable history."""

from hashlib import sha256
import re


# Skip comments and quoted strings as units. A dated change may share a line
# with a house change, marriage or other command.
_TOKENS = re.compile(
    r'#[^\r\n]*|(?P<person>\b1[123]\d{8}\s*=\s*\{)|[{}]|'
    r'(?P<assignment>\bname\s*=\s*)?(?P<literal>"(?:[^"\\\r\n]|\\.)*")'
)


def render(source_text: str) -> tuple[str, str]:
    """Localize the 11/12 placeholder and 13 historical ranges into one table."""
    names = {}
    depth = 0
    custom = False

    def replace(match: re.Match) -> str:
        nonlocal depth, custom
        if match["person"] or match[0] == "{":
            if depth == 0:
                custom = bool(match["person"])
            depth += 1
        elif match[0] == "}":
            depth -= 1
        elif depth and custom and match["assignment"]:
            literal = match["literal"]
            # Stable across source reordering. Preserve the exact quoted text,
            # including diacritics, punctuation and escaped quotes, in English.
            key = "w20c_name_" + sha256(literal.encode("utf-8")).hexdigest()[:16]
            # CK3 1.21.2 reports these three generated labels as conflicting
            # with built-in English localization. Give them stable explicit IDs.
            if literal in {'"Kol"', '"Dobroslav"', '"Hussamaddin"'}:
                key = "w20c_name_" + literal[1:-1].lower()
            if names.setdefault(key, literal) != literal:
                raise ValueError(f"Character name key collision for {key}")
            return f'{match["assignment"]}"{key}"'
        return match[0]

    history = _TOKENS.sub(replace, source_text)
    english = "l_english:\n" + "".join(f" {key}:0 {value}\n" for key, value in sorted(names.items()))
    return history, english

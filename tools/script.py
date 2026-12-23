"""Small reader for the assignment blocks used by this project's history files."""
import re
from collections.abc import Iterator
from pathlib import Path


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


_SPECIAL = re.compile(r'"(?:[^"\\\n]|\\.)*"|#[^\n]*|[{}"]')
_KEY = re.compile(r'([^\s#{}="]+)\s*=\s*$')


def blocks(text: str) -> Iterator[tuple[str, str]]:
    """Yield direct child blocks in order, retaining repeats and ignoring quoted braces."""
    depth = start = previous = 0
    if "#" in text:
        text = _SPECIAL.sub(lambda m: "" if m[0].startswith("#") else m[0], text)
    for token in _SPECIAL.finditer(text):
        if token[0] == '"':
            raise ValueError(f"unterminated quote at offset {token.start()}")
        if token[0] == "{":
            if depth == 0:
                match = _KEY.search(text[previous:token.start()])
                if not match:
                    raise ValueError(f"missing block key at offset {token.start()}")
                key, start = match[1], token.end()
            depth += 1
        elif token[0] == "}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"extra closing brace at offset {token.start()}")
            if depth == 0:
                yield key, text[start:token.start()]
                previous = token.end()
    if depth:
        raise ValueError(f"unclosed block {key}")


def scalar(text: str, key: str, default: str = "") -> str:
    """Return the first literal value assigned to key in a comment-free body."""
    match = re.search(r'(?<!\S)' + re.escape(key) + r'\s*=\s*(?:"([^"]*)"|([^\s{}"#]+))', text)
    return (match[1] if match[1] is not None else match[2]) if match else default

"""Generate transparent CK3 bookmark location overlays at packaging time.

These rings use selector coordinates on the provisional background. They make
no claims about the location or extent of historical borders.
"""

from collections.abc import Iterator
from functools import lru_cache
from math import exp, hypot
from pathlib import Path
import re
from struct import pack

from .script import blocks, read, scalar


_WIDTH, _HEIGHT = 1920, 1080
_RADIUS = 92  # Patch includes the fading edge and is aligned to a 4x4 block.
_STRIDE = _WIDTH // 4 * 16
_SIZE = _STRIDE * (_HEIGHT // 4)
# Legacy DDS header, linear size, one BC3/DXT5 surface without mipmaps.
_HEADER = pack(
    "<4s7I44xII4s20xI16x",
    b"DDS ", 124, 0x81007, _HEIGHT, _WIDTH, _SIZE, 1, 1,
    32, 4, b"DXT5", 0x1000,
)


def _opacity(x: float, y: float) -> int:
    radius = hypot(x, y)
    edge = abs(radius - 60)
    # Fine inner line, much fainter outer line and four small lozenges.
    inner = 174 * min(1, max(0, 1.6 - edge))
    outer = 81 * max(0, 1 - abs(radius - 67))
    diamond = abs(max(abs(x), abs(y)) - 67) + 1.4 * min(abs(x), abs(y))
    tip = 180 * min(1, max(0, 5 - diamond))
    glow = 53 * exp(-((edge / 12) ** 2))
    return round(max(inner, outer, tip) + glow)


def _block(x: int, y: int) -> bytes:
    """Encode a 4x4 BC3 block. Pixel centers are half a pixel from each edge."""
    values = [_opacity(x + i % 4 + 0.5, y + i // 4 + 0.5) for i in range(16)]
    high, low = max(values), min(values)
    if high == 0:
        return bytes(16)
    # BC3 alpha indices 0 and 1 store the endpoints. Indices 2..7
    # interpolate from high toward low in seven equally spaced steps.
    span = high - low
    alpha = colors = 0
    for i, value in enumerate(values):
        step = ((high - value) * 7 + span // 2) // span if span else 0
        alpha |= (0, 2, 3, 4, 5, 6, 7, 1)[step] << (3 * i)
        # RGB565 endpoints are pale gold and bronze, with two interpolants.
        color = 0 if value >= 175 else 2 if value >= 80 else 3 if value >= 40 else 1
        colors |= color << (2 * i)
    return pack("<BB6sHHI", high, low, alpha.to_bytes(6, "little"), 0xFF52, 0xBBE5, colors)


@lru_cache(maxsize=16)
def _patch(dx: int, dy: int) -> tuple[bytes, ...]:
    """Cache only the small visible area for each sub-block alignment."""
    offsets = range(-_RADIUS, _RADIUS, 4)
    return tuple(b"".join(_block(x - dx, y - dy) for x in offsets) for y in offsets)


def _texture(x: int, y: int) -> bytes:
    # A zero-filled BC3 block decodes to transparent black. Copy only the
    # nonempty patch, clipping in block units at all four canvas edges.
    data = bytearray(len(_HEADER) + _SIZE)
    data[:len(_HEADER)] = _HEADER
    left = (x - _RADIUS) // 4 * 16
    top = (y - _RADIUS) // 4
    for row, strip in enumerate(_patch(x % 4, y % 4), top):
        if 0 <= row < _HEIGHT // 4:
            start, end = max(0, left), min(_STRIDE, left + len(strip))
            base = len(_HEADER) + row * _STRIDE
            data[base + start:base + end] = strip[start - left:end - left]
    return bytes(data)


def generate(mod: Path) -> Iterator[tuple[str, bytes]]:
    """Yield one archive-relative entry per visible card, never replacing existing art."""
    seen = set()
    for source in sorted((mod / "common/bookmarks/bookmarks").glob("*.txt")):
        for key, body in blocks(read(source)):
            for kind, card in blocks(body):
                if kind != "character" or scalar(card, "display") == "no":
                    continue
                name = scalar(card, "name")
                if not re.fullmatch(r"\w+", key) or not re.fullmatch(r"\w+", name):
                    raise ValueError(f"{source.name}: invalid marker key {key!r} or name {name!r}")
                path = f"gfx/interface/bookmarks/{key}_{name}.dds"
                if path in seen:
                    raise ValueError(f"duplicate bookmark marker {path}")
                seen.add(path)
                if (mod / path).is_file():
                    continue
                position = next((p for field, p in blocks(card) if field == "position"), "")
                try:
                    x, y = map(int, position.split())
                except ValueError as exc:
                    raise ValueError(f"{name}: invalid marker position {position!r}") from exc
                if not (0 <= x < _WIDTH and 0 <= y < _HEIGHT):
                    raise ValueError(f"{name}: marker position outside the bookmark ({x}, {y})")
                yield path, _texture(x, y)

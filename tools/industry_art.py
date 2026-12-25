"""Stand-in pictures for the industrial eras, made from CK3's own paintings.

    python -m tools.industry_art --game "C:/.../Crusader Kings III/game" --write

Crops and tones the game's paintings, paints simple dark shapes over some of them
and saves the DDS files the culture window asks for. Needs Pillow, which nothing
else in this project uses, so run it by hand after changing a picture. The files
it writes are kept in src/mod. They hold the place for real art.
"""
import argparse
from pathlib import Path
import random
from struct import pack

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "src/mod"
ICONS = "gfx/interface/icons/culture_innovations"
SCENES = "gfx/interface/window_culture/culture_era_illustrations"
FRAMES = "gfx/interface/icons/culture_era_frames"
ART = "gfx/interface/illustrations"
FINE = 4            # Shapes are painted four times as large and then reduced.
INK = (24, 20, 22)


# --- DDS -------------------------------------------------------------------

def _pack565(c):
    return (round(c[0] * 31 / 255) << 11) | (round(c[1] * 63 / 255) << 5) | round(c[2] * 31 / 255)


def _unpack565(v):
    return (v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31


def _colours(pixels):
    """One BC1 colour block: end points along the main axis, then the nearest of four shades."""
    mean = [sum(p[i] for p in pixels) / 16 for i in range(3)]
    spread = [[p[i] - mean[i] for i in range(3)] for p in pixels]
    matrix = [[sum(s[i] * s[j] for s in spread) for j in range(3)] for i in range(3)]
    axis = [1.0, 1.0, 1.0]
    for _ in range(6):
        axis = [sum(matrix[i][j] * axis[j] for j in range(3)) for i in range(3)]
        length = max(map(abs, axis)) or 1
        axis = [a / length for a in axis]
    order = sorted(range(16), key=lambda n: sum(spread[n][i] * axis[i] for i in range(3)))
    high, low = _pack565(pixels[order[-1]]), _pack565(pixels[order[0]])
    if high < low:
        high, low = low, high
    if high == low:
        return pack("<HHI", high, low, 0)
    a, b = _unpack565(high), _unpack565(low)
    shades = a, b, [(2 * x + y) // 3 for x, y in zip(a, b)], [(x + 2 * y) // 3 for x, y in zip(a, b)]
    bits = 0
    for n, p in enumerate(pixels):
        bits |= min(range(4), key=lambda k: sum((shades[k][i] - p[i]) ** 2 for i in range(3))) << (2 * n)
    return pack("<HHI", high, low, bits)


def _opacity(values):
    high, low = max(values), min(values)
    if high == low:
        return pack("<BB6x", high, low)
    bits = 0
    for n, v in enumerate(values):
        step = round((high - v) * 7 / (high - low))
        bits |= (0, 2, 3, 4, 5, 6, 7, 1)[step] << (3 * n)
    return pack("<BB6s", high, low, bits.to_bytes(6, "little"))


def _surface(im, alpha):
    w, h = im.size
    px, out = im.convert("RGBA").load(), bytearray()
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            block = [px[min(x + i, w - 1), min(y + j, h - 1)] for j in range(4) for i in range(4)]
            if alpha:
                out += _opacity([p[3] for p in block])
            out += _colours(block)
    return bytes(out)


def dds(im, alpha=False, mipmaps=False):
    """BC1, or BC3 with alpha, laid out like the game's own files of the same kind."""
    levels = [im]
    while mipmaps and max(levels[-1].size) > 1:
        levels.append(im.resize([max(1, n >> len(levels)) for n in im.size], Image.LANCZOS))
    data = [_surface(level, alpha) for level in levels]
    many = len(levels) > 1
    head = pack("<4s7I44xII4s20xI16x", b"DDS ", 124, 0xA1007 if many else 0x81007, im.height, im.width, len(data[0]), 0,
                len(levels) if many else 0, 32, 4, b"DXT5" if alpha else b"DXT1", 0x401008 if many else 0x1000)
    return head + b"".join(data)


# --- paint -----------------------------------------------------------------

def crop(im, box, size):
    """box in parts of the picture: left, top, right. The height follows from the size,
    and a box that would hang over the lower edge moves up."""
    left, right = box[0] * im.width, box[2] * im.width
    height = (right - left) * size[1] / size[0]
    if height > im.height:
        raise ValueError(f"crop {box} is taller than the picture")
    top = min(box[1] * im.height, im.height - height)
    return im.convert("RGB").resize([n * FINE for n in size], Image.LANCZOS, (left, top, right, top + height))


def tone(im, dark, light, strength=0.5, bright=1.0, contrast=1.0):
    grey = ImageOps.colorize(ImageOps.autocontrast(im.convert("L"), 1), dark, light)
    im = Image.blend(im, grey, strength)
    return ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(bright)).enhance(contrast)


def shape(im, draw, colour=INK, soft=1.2, opacity=0.94):
    """Lay the shapes that draw() paints on a mask over the picture, in one colour."""
    mask = Image.new("L", im.size)
    draw(ImageDraw.Draw(mask))
    mask = mask.filter(ImageFilter.GaussianBlur(soft)).point(lambda v: round(v * opacity))
    im.paste(Image.new("RGB", im.size, colour), (0, 0), mask)


def smoke(im, x, y, drift=60, rise=90, size=10, colour=(58, 52, 54), seed=1, strength=0.75):
    dice, mask = random.Random(seed), Image.new("L", im.size)
    draw = ImageDraw.Draw(mask)
    for n in range(26):
        t = n / 25
        r = size * (0.5 + 2.6 * t) * dice.uniform(0.8, 1.2)
        cx, cy = x + drift * t ** 1.3 + dice.uniform(-r, r) * 0.4, y - rise * t ** 0.8 + dice.uniform(-r, r) * 0.3
        draw.ellipse((cx - r, cy - r * 0.8, cx + r, cy + r * 0.8), fill=round(235 * (1 - t) ** 0.8 + 14))
    mask = mask.filter(ImageFilter.GaussianBlur(size * 0.55)).point(lambda v: round(v * strength))
    im.paste(Image.new("RGB", im.size, colour), (0, 0), mask)


def finish(im, size, edge=0.35):
    """Reduce, roughen a little like a painting and darken the corners as on the game's cards."""
    im = im.resize(size, Image.LANCZOS)
    dice = random.Random(7)
    grain = Image.new("L", size)
    grain.putdata([dice.randrange(114, 143) for _ in range(size[0] * size[1])])
    im = ImageChops.overlay(im, Image.merge("RGB", [grain.filter(ImageFilter.GaussianBlur(0.6))] * 3))
    shade = Image.new("L", size, 0)
    ImageDraw.Draw(shade).ellipse((-size[0] * 0.18, -size[1] * 0.22, size[0] * 1.18, size[1] * 1.22), fill=255)
    shade = shade.filter(ImageFilter.GaussianBlur(size[1] * 0.18)).point(lambda v: round(255 - (255 - v) * edge))
    return ImageChops.multiply(im, Image.merge("RGB", [shade] * 3))


def wheel(d, x, y, r, spokes=10, rim=5):
    from math import cos, pi, sin
    d.ellipse((x - r, y - r, x + r, y + r), outline=255, width=rim)
    for n in range(spokes):
        a = 2 * pi * n / spokes
        d.line((x, y, x + r * cos(a), y + r * sin(a)), fill=255, width=2)
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=255)


def car(d, x, y, s=1.0, people=True):
    """An open touring car of about 1905, seen from the side. x, y is the ground below its middle."""
    p = lambda *v: [(x + a * s, y + b * s) for a, b in zip(v[::2], v[1::2])]
    d.polygon(p(-170, -52, -172, -92, -150, -128, -92, -132, -84, -92, -40, -90, -34, -132, 22, -132, 30, -88, 66, -88, 72, -112,
                148, -106, 156, -60, 150, -46, -160, -44), fill=255)
    d.line(p(34, -88, 60, -146), fill=255, width=round(6 * s))
    d.line(p(18, -120, 46, -112), fill=255, width=round(5 * s))
    for a in (-116, -8) if people else ():
        d.ellipse(p(a - 14, -186, a + 14, -156), fill=255)
        d.polygon(p(a - 26, -120, a - 20, -154, a + 18, -154, a + 26, -120), fill=255)
    d.arc(p(-168, -104, -64, 0), 190, 350, fill=255, width=round(8 * s))
    d.arc(p(58, -104, 162, 0), 190, 350, fill=255, width=round(8 * s))
    for a in (-116, 110):
        wheel(d, x + a * s, y - 44 * s, 44 * s, 12, round(8 * s))


def chimney(d, x, base, top, w=9):
    d.polygon([(x - w, base), (x - w * 0.6, top), (x + w * 0.6, top), (x + w, base)], fill=255)
    d.rectangle((x - w * 0.85, top - 4, x + w * 0.85, top + 4), fill=255)


# --- the pictures ----------------------------------------------------------

def scenes(load):
    """name -> finished picture. load() opens one of the game's files."""
    icon, wide = (180, 120), (248, 128)
    farm, bridge, field = (load(f"{ART}/event_scenes/{n}.dds") for n in ("ep2_travel_farm", "ep2_travel_bridge", "battlefield"))
    gun = load(f"{ART}/men_at_arms_big/handgonne.dds")
    fire = load(f"{ART}/decisions/fp3/fp3_decision_strength.dds")
    out = {}

    im = tone(crop(gun, (0.14, 0.0, 0.86), icon), (22, 24, 38), (232, 214, 190), 0.35, 1.05)
    out["rifled_arms"] = finish(im, icon)

    im = tone(crop(gun, (0.50, 0.10, 0.98), icon), (30, 26, 24), (236, 200, 150), 0.45, 1.05, 1.1)
    out["magazine_rifles"] = finish(im, icon)

    im = tone(crop(load(f"{ART}/men_at_arms_big/bombard.dds"), (0.30, 0.10, 1.0), icon), (20, 24, 34), (220, 200, 178), 0.45, 1.1)
    out["quick_firing_artillery"] = finish(im, icon)

    im = tone(crop(load(f"{ART}/decisions/decision_physician.dds"), (0.20, 0.0, 0.80), icon), (26, 16, 20), (236, 214, 200), 0.3, 1.25)
    out["field_hospitals"] = finish(im, icon)

    # A turret ship under steam, on the calm water of the burning city.
    im = tone(crop(field, (0.05, 0.02, 0.70), icon), (52, 62, 78), (206, 200, 186), 0.75, 1.0)
    sea = tone(crop(fire, (0.42, 0.84, 0.64), (180, 40)), (24, 34, 48), (150, 160, 166), 0.85)
    im.paste(sea, (0, im.height - sea.height))
    smoke(im, 330, 150, -230, 86, 17, (44, 40, 44), 3)
    smoke(im, 412, 150, -250, 100, 17, (40, 37, 41), 4)

    def ship(d):
        d.polygon([(96, 344), (76, 300), (120, 296), (128, 272), (604, 272), (640, 262), (622, 300), (648, 344)], fill=255)
        d.rectangle((214, 236, 520, 274), fill=255)
        d.rectangle((300, 206, 470, 240), fill=255)
        for x in (330, 412):
            d.polygon([(x - 19, 208), (x - 17, 146), (x + 17, 146), (x + 19, 208)], fill=255)
        d.rounded_rectangle((150, 246, 212, 276), 10, fill=255)
        d.rounded_rectangle((530, 246, 588, 276), 10, fill=255)
        d.line((92, 254, 156, 258), fill=255, width=8)
        d.line((582, 258, 648, 254), fill=255, width=8)
        for x in (252, 492):
            d.line((x, 240, x, 76), fill=255, width=6)
            d.line((x - 34, 116, x + 34, 116), fill=255, width=4)
            d.line((x, 80, x - 90, 240), fill=255, width=2)
            d.line((x, 80, x + 90, 240), fill=255, width=2)
    shape(im, ship, (26, 27, 33))
    shape(im, lambda d: d.polygon([(76, 344), (648, 344), (600, 372), (130, 372)], fill=255), (20, 24, 32), 8, 0.55)
    out["ironclad_steamers"] = finish(im, icon)

    # A pumping engine: the beam leans out of the house over the shaft.
    im = tone(crop(farm, (0.30, 0.05, 0.95), icon), (30, 24, 34), (232, 176, 122), 0.7, 0.95)
    smoke(im, 566, 92, -300, 60, 22, (48, 40, 44), 5, 0.95)

    def engine(d):
        d.polygon([(300, 420), (306, 150), (380, 96), (470, 150), (478, 420)], fill=255)
        chimney(d, 566, 424, 92, 24)
        d.polygon([(90, 168), (100, 146), (384, 190), (384, 214)], fill=255)
        d.line((104, 160, 104, 420), fill=255, width=7)
        d.line((56, 424, 104, 300), fill=255, width=7)
        d.line((152, 424, 104, 300), fill=255, width=7)
        d.polygon([(0, 480), (0, 424), (220, 408), (460, 414), (720, 402), (720, 480)], fill=255)
    shape(im, engine, (28, 23, 27))
    for box in ((352, 236, 384, 296), (412, 236, 444, 296), (352, 336, 384, 392)):
        shape(im, lambda d: (d.rectangle((box[0], box[1] + 16, box[2], box[3]), fill=255), d.pieslice((box[0], box[1], box[2], box[1] + 32), 180, 360, fill=255)),
              (240, 172, 84), 3, 0.9)
    out["steam_engine"] = finish(im, icon)

    # A train on a stone viaduct below the snow.
    im = tone(crop(bridge, (0.0, 0.0, 0.72), icon), (34, 40, 58), (226, 222, 214), 0.45, 1.0)
    smoke(im, 520, 142, -330, 74, 17, (232, 228, 222), 6, 0.8)

    def viaduct(d):
        d.rectangle((0, 244, 720, 272), fill=255)
        for n in range(-1, 6):
            x = 20 + n * 130
            d.polygon([(x, 268), (x + 30, 268), (x + 34, 480), (x - 4, 480)], fill=255)
            d.pieslice((x + 14, 262, x + 146, 394), 180, 360, fill=255)
        for n in range(-1, 6):
            x = 20 + n * 130
            d.pieslice((x + 30, 284, x + 130, 384), 180, 360, fill=0)
            d.rectangle((x + 31, 333, x + 128, 480), fill=0)

    def train(d):
        d.rounded_rectangle((420, 184, 556, 226), 12, fill=255)
        d.rectangle((404, 166, 446, 230), fill=255)
        d.rectangle((396, 160, 452, 170), fill=255)
        d.polygon([(508, 186), (512, 146), (532, 146), (536, 186)], fill=255)
        d.ellipse((468, 170, 492, 194), fill=255)
        d.polygon([(556, 226), (584, 244), (540, 244)], fill=255)
        for x in (424, 466, 508, 544):
            d.ellipse((x - 17, 212, x + 17, 246), fill=255)
        d.rectangle((336, 190, 394, 232), fill=255)
        for x in (24, 180):
            d.rounded_rectangle((x, 178, x + 146, 232), 5, fill=255)
            for w in (x + 28, x + 118):
                d.ellipse((w - 13, 220, w + 13, 246), fill=255)
        d.line((20, 234, 400, 234), fill=255, width=6)
    shape(im, viaduct, (62, 60, 66), 1.4, 0.96)
    shape(im, train, (24, 22, 26))
    for x in range(38, 320, 24):
        if not 160 < x < 186:
            shape(im, lambda d: d.rectangle((x, 188, x + 13, 206), fill=255), (232, 190, 118), 1.5, 0.75)
    out["railways"] = finish(im, icon)

    # Poles and wires running to the horizon.
    im = tone(crop(farm, (0.22, 0.02, 0.98), icon), (30, 34, 48), (222, 204, 170), 0.5, 0.95)

    def poles(d):
        ends = []
        for n in range(6):
            t = 0.62 ** n
            x, y, h, w = 612 - 520 * (1 - t), 262 + 190 * t, 400 * t, max(2, round(13 * t))
            d.line((x, y, x, y - h), fill=255, width=w)
            tips = []
            for level in (0.04, 0.14):
                half = 62 * t
                d.line((x - half, y - h * (1 - level), x + half, y - h * (1 - level)), fill=255, width=max(2, round(9 * t)))
                for side in (-1, 1):
                    tip = (x + side * half * 0.86, y - h * (1 - level) - 10 * t)
                    d.line((tip[0], tip[1] + 12 * t, *tip), fill=255, width=max(2, round(7 * t)))
                    tips.append(tip)
            ends.append(tips)
        for a, b in zip([[(p[0] + 330, p[1] - 70) for p in ends[0]], *ends], ends):
            for p, q in zip(a, b):
                sag = [(p[0] + (q[0] - p[0]) * k / 10, p[1] + (q[1] - p[1]) * k / 10 + abs(p[0] - q[0]) * 0.3 * k / 10 * (1 - k / 10)) for k in range(11)]
                d.line(sag, fill=255, width=2)
    shape(im, poles, (26, 24, 28), 0.9)
    out["electric_telegraph"] = finish(im, icon)

    # Posts and wire on dead ground.
    im = tone(crop(field, (0.12, 0.20, 0.90), icon), (30, 25, 24), (196, 176, 150), 0.7, 1.0, 1.1)

    def wire(d):
        dice = random.Random(4)
        posts = [(40, 400, 150), (190, 372, 118), (330, 392, 140), (478, 366, 116), (640, 398, 156)]
        for x, y, h in posts:
            lean = dice.uniform(-16, 16)
            d.line((x, y, x + lean, y - h), fill=255, width=11)
            d.line((x - 34, y, x + lean, y - h * 0.86), fill=255, width=6)
        for level in (0.25, 0.55, 0.9):
            line = [(x, y - h * level) for x, y, h in [(-60, 380, 140), *posts, (780, 380, 140)]]
            for p, q in zip(line, line[1:]):
                turns = [(p[0] + (q[0] - p[0]) * k / 24, p[1] + (q[1] - p[1]) * k / 24 + 26 * (k / 24) * (1 - k / 24) * 4 * 0.5 + (4 if k % 2 else -4)) for k in range(25)]
                d.line(turns, fill=255, width=3)
                for a in turns[2::4]:
                    d.line((a[0] - 7, a[1] - 9, a[0] + 7, a[1] + 9), fill=255, width=3)
                    d.line((a[0] + 7, a[1] - 9, a[0] - 7, a[1] + 9), fill=255, width=3)
        d.polygon([(0, 480), (0, 404), (150, 388), (330, 404), (520, 384), (720, 408), (720, 480)], fill=255)
    shape(im, wire, (24, 21, 21), 1.0)
    out["trench_warfare"] = finish(im, icon)

    # Biplanes above the clouds.
    im = tone(crop(bridge, (0.06, 0.0, 0.60), icon), (54, 66, 92), (236, 226, 208), 0.6, 1.0)
    im = im.crop((im.width // 2, 0, im.width, im.height // 2)).resize(im.size, Image.LANCZOS)

    def plane(d, x, y, s):
        p = lambda *v: [(x + a * s, y + b * s) for a, b in zip(v[::2], v[1::2])]
        d.polygon(p(-190, -8, -176, -20, 110, -30, 132, -16, 132, 12, 104, 26, -120, 10), fill=255)
        d.polygon(p(-196, -10, -206, -64, -172, -66, -146, -14), fill=255)
        d.polygon(p(-222, -6, -140, -14, -138, -4, -222, 4), fill=255)
        d.polygon(p(-36, -96, 98, -106, 104, -94, -34, -84), fill=255)
        d.polygon(p(-54, 26, 82, 16, 86, 30, -52, 40), fill=255)
        for a, b in ((-20, -34), (76, 62)):
            d.line(p(a, -90, b, 28), fill=255, width=max(2, round(6 * s)))
        d.line(p(-20, -90, 62, 24), fill=255, width=max(1, round(2 * s)))
        d.ellipse(p(-38, -58, -14, -32), fill=255)
        d.line(p(134, -74, 138, 70), fill=255, width=max(2, round(6 * s)))
        d.line(p(40, 26, 26, 70), fill=255, width=max(2, round(5 * s)))
        d.line(p(66, 24, 34, 70), fill=255, width=max(2, round(5 * s)))
        d.ellipse(p(12, 58, 50, 96), fill=255)
    shape(im, lambda d: plane(d, 330, 250, 1.35), (30, 28, 34))
    shape(im, lambda d: (plane(d, 600, 92, 0.42), plane(d, 118, 110, 0.34)), (66, 66, 80), 1.0, 0.9)
    out["aeroplanes"] = finish(im, icon)

    # A tank of 1916 climbing out of a trench at dusk.
    im = tone(crop(field, (0.10, 0.10, 0.80), icon), (40, 28, 26), (232, 168, 110), 0.8, 1.0)
    smoke(im, 150, 330, 60, 240, 34, (62, 50, 48), 9, 0.7)

    def tank(d):
        turn = lambda x, y: (360 + (x * 0.985 + y * 0.17), 300 + (-x * 0.17 + y * 0.985))
        p = lambda *v: [turn(a, b) for a, b in zip(v[::2], v[1::2])]
        d.polygon(p(-270, 60, -276, 26, -190, -34, -60, -78, 120, -122, 214, -120, 262, -70, 250, -20, 130, 70, 60, 92, -230, 92), fill=255)
        d.polygon(p(40, -112, 46, -150, 132, -160, 138, -124), fill=255)
        d.polygon(p(-30, -34, 70, -44, 110, -20, 104, 22, -24, 26), fill=255)
        d.polygon(p(100, -18, 226, -10, 226, 6, 102, 8), fill=255)
    shape(im, tank, (27, 22, 22))

    def plates(d):
        turn = lambda x, y: (360 + (x * 0.985 + y * 0.17), 300 + (-x * 0.17 + y * 0.985))
        d.line([turn(*q) for q in ((-240, 44), (-180, -14), (-60, -56), (116, -98), (206, -98), (238, -62), (226, -24), (120, 52), (56, 74), (-222, 74), (-240, 44))], fill=255, width=4)
        d.line([turn(*q) for q in ((-30, -34), (70, -44), (110, -20), (104, 22), (-24, 26), (-30, -34))], fill=255, width=4)
    shape(im, plates, (120, 92, 72), 1.4, 0.8)
    shape(im, lambda d: d.polygon([(0, 480), (0, 392), (140, 404), (300, 392), (470, 374), (560, 340), (640, 350), (720, 330), (720, 480)], fill=255), (24, 19, 19), 3)
    out["tanks"] = finish(im, icon)

    # Lightning held in a hand.
    im = crop(load("gfx/interface/icons/court_position_task_types/court_astrologer_handling_weather.dds"), (0.17, 0.17, 0.86), icon)
    out["electric_power"] = finish(tone(im, (12, 14, 30), (206, 220, 255), 0.35, 1.15, 1.1), icon, 0.6)

    im = tone(crop(farm, (0.24, 0.20, 0.92), icon), (36, 32, 34), (236, 212, 164), 0.55, 1.0)
    shape(im, lambda d: d.polygon([(0, 480), (0, 404), (720, 388), (720, 480)], fill=255), (74, 62, 52), 5, 0.9)
    smoke(im, 150, 398, -130, 40, 18, (190, 172, 146), 8, 0.6)
    shape(im, lambda d: car(d, 370, 422, 1.5), (28, 23, 26))
    out["motor_car"] = finish(im, icon)

    # The same car three times over, on a belt in a workshop.
    im = tone(crop(load(f"{ART}/event_scenes/gdp_smithy_workshop.dds"), (0.10, 0.0, 0.88), icon), (22, 20, 28), (240, 188, 128), 0.45, 0.8)
    shape(im, lambda d: [d.polygon([(x, 0), (x + 16, 0), (x + 16, 480), (x, 480)], fill=255) for x in (88, 330, 572)], (34, 28, 30), 3, 0.75)
    shape(im, lambda d: [car(d, x, 398, 0.78, False) for x in (92, 372, 652)], (22, 19, 22))
    shape(im, lambda d: d.rectangle((0, 400, 720, 424), fill=255), (92, 74, 58), 1.2)
    shape(im, lambda d: [d.ellipse((x - 14, 424, x + 14, 452), fill=255) for x in range(20, 720, 52)], (40, 34, 34), 1.2)
    out["mass_production"] = finish(im, icon)

    # Three flasks of dye.
    im = tone(crop(field, (0.10, 0.0, 0.70), icon), (26, 22, 36), (112, 100, 124), 0.95, 0.75)
    shape(im, lambda d: d.rectangle((0, 380, 720, 480), fill=255), (46, 34, 32), 6)
    flask = load("gfx/interface/icons/inspirations/alchemy_inspiration.dds").convert("RGBA")
    for x, y, size, colour in ((70, 96, 330, (226, 92, 80)), (400, 110, 316, (96, 168, 104)), (214, 60, 390, (120, 130, 226))):
        glass = flask.resize((size, size), Image.LANCZOS)
        tint = ImageOps.colorize(ImageOps.autocontrast(glass.convert("L")), (16, 13, 20), (252, 244, 236), colour)
        im.paste(tint, (x, y), glass.getchannel("A"))
    out["chemical_industry"] = finish(im, icon)

    icons = {f"{ICONS}/w20c_{k}.dds": dds(v, mipmaps=True) for k, v in out.items()}
    pictures = dict(out)

    # Early Industrial: a mill town in a grey valley. The subject stands in the middle third.
    im = tone(crop(farm, (0.18, 0.06, 1.0), wide), (34, 36, 44), (206, 196, 178), 0.45, 0.92)
    for n, (x, top) in enumerate(((392, 126), (470, 96), (604, 118), (676, 150))):
        smoke(im, x, top, -170 - 12 * n, 54, 17, (66, 60, 66), 20 + n, 0.95)

    def town(d):
        d.rectangle((420, 206, 580, 330), fill=255)
        d.polygon([(412, 208), (500, 184), (588, 208)], fill=255)
        d.rectangle((596, 236, 716, 330), fill=255)
        for x in range(596, 716, 30):
            d.polygon([(x, 238), (x, 216), (x + 30, 238)], fill=255)
        for x, top in ((392, 126), (470, 96), (604, 118), (676, 150)):
            chimney(d, x, 332, top, 9)
        for n, x in enumerate(range(250, 760, 34)):
            y = 318 + (n * 7) % 13
            d.polygon([(x, 356), (x, y), (x + 17, y - 15), (x + 34, y), (x + 34, 356)], fill=255)
        d.polygon([(236, 358), (300, 340), (720, 336), (790, 352), (640, 366), (400, 368)], fill=255)
    shape(im, lambda d: d.ellipse((190, 318, 830, 408), fill=255), (44, 46, 42), 22, 0.7)
    shape(im, town, (66, 46, 42), 1.5, 0.96)
    shape(im, lambda d: [d.rectangle((x, y, x + 9, y + 14), fill=255) for y in (222, 250, 278, 306) for x in range(434, 574, 20)], (238, 186, 104), 1.6, 0.85)
    shape(im, lambda d: [d.rectangle((x, y, x + 8, y + 12), fill=255) for y in (258, 290) for x in range(608, 710, 20)], (232, 176, 98), 1.6, 0.75)
    pictures["early"] = early = finish(im, wide, 0.25)

    # Late Industrial: the burning city becomes a works by the river.
    im = tone(crop(fire, (0.50, 0.12, 0.98), wide), (26, 20, 28), (242, 160, 92), 0.45, 1.0)
    stacks = ((214, 120), (300, 84), (418, 112), (506, 62), (596, 104), (700, 88), (806, 124))
    for n, (x, top) in enumerate(stacks):
        smoke(im, x, top + 4, -190, 70, 19, (46, 38, 44), 40 + n, 0.85)

    def works(d):
        for x, top in stacks:
            chimney(d, x, 440, top, 11)
        d.rectangle((240, 300, 470, 440), fill=255)
        for x in range(240, 470, 46):
            d.polygon([(x, 302), (x, 268), (x + 46, 302)], fill=255)
        d.rectangle((530, 272, 690, 440), fill=255)
        d.pieslice((530, 232, 690, 316), 180, 360, fill=255)
        d.rectangle((720, 322, 1000, 440), fill=255)
        d.rectangle((0, 336, 214, 440), fill=255)
        d.rectangle((0, 420, 1000, 452), fill=255)
        for x in (70, 130, 868, 930):
            d.line((x, 340, x, 226), fill=255, width=5)
            d.line((x - 40, 244, x + 40, 226), fill=255, width=4)
    shape(im, works, (34, 26, 31), 1.6, 0.97)
    shape(im, lambda d: [d.rectangle((x, y, x + 12, y + 16), fill=255) for y in (324, 356, 388) for x in range(256, 460, 26)], (255, 204, 118), 1.8, 0.9)
    shape(im, lambda d: [d.rectangle((x, y, x + 14, y + 22), fill=255) for y in (310, 356) for x in range(550, 680, 28)], (255, 190, 96), 1.8, 0.9)
    shape(im, lambda d: d.ellipse((466, 384, 538, 440), fill=255), (255, 150, 60), 16, 0.85)
    pictures["late"] = late = finish(im, wide, 0.25)

    eras = {f"{SCENES}/culture_era_w20c_early_industrial.dds": dds(early), f"{SCENES}/culture_era_w20c_late_industrial.dds": dds(late)}
    gold = load(f"{FRAMES}/culture_era_late_medieval.dds").convert("RGBA")
    for name, dark, light in (("early", (14, 16, 18), (170, 178, 186)), ("late", (22, 10, 6), (232, 142, 92))):
        frame = ImageOps.colorize(gold.convert("L"), dark, light).convert("RGBA")
        frame.putalpha(gold.getchannel("A"))
        pictures[name + "_frame"] = frame
        eras[f"{FRAMES}/culture_era_w20c_{name}_industrial.dds"] = dds(frame, alpha=True)
    return icons | eras, pictures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--sheet", type=Path, help="Save all pictures on one page for a look")
    options = parser.parse_args()
    files, pictures = scenes(lambda name: Image.open(options.game / name))
    changed = 0
    for name, data in files.items():
        path = MOD / name
        if not path.is_file() or path.read_bytes() != data:
            changed += 1
            if options.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    print(f"{changed} of {len(files)} pictures {'written' if options.write else 'differ'}")
    if options.sheet:
        page = Image.new("RGB", (5 * 260, 5 * 150), (70, 70, 74))
        for n, (name, im) in enumerate(pictures.items()):
            x, y = n % 5 * 260 + 6, n // 5 * 150 + 4
            page.paste(im, (x, y), im if im.mode == "RGBA" else None)
            ImageDraw.Draw(page).text((x, y + 129), name, fill="white")
        page.save(options.sheet)

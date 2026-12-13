"""Pack the native menu, illustrated title, opening and memorial for the cartridge."""

from pathlib import Path

from PIL import ImageChops

from forest_hills_art import carray
from build_opening import build_opening
from build_art import FONT, GLYPHS
from title_hardware import (
    BANK_SIZE, DARK, GOLD, RED, WINE, build_illustrations, digit_tiles,
    hardware_color, illustration, write_map,
)

SRC = Path(__file__).resolve().parents[1] / "src"
QUIET, PAPER = (144, 168, 176), (224, 224, 208)
BAR = (32, 24, 48)
PALETTES = (
    (DARK, RED, WINE, GOLD),
    (DARK, QUIET, RED, GOLD),
    (DARK, PAPER, QUIET, GOLD),
    (BAR, GOLD, WINE, QUIET),
    (DARK, DARK, DARK, QUIET), (DARK,)*4, (DARK,)*4,
    # The live score always uses ink three in the eighth palette.
    (DARK, (48, 32, 48), (232, 168, 96), GOLD),
)


def guide():
    image = illustration("Guide")
    up = image.crop((31, 54, 38, 61))
    for x, y, angle in ((31, 81, 180), (13, 27, 90), (31, 27, 270)):
        if ImageChops.difference(up.rotate(angle), image.crop((x, y, x+7, y+7))).getbbox():
            raise ValueError("Guide arrows must share the same pivot")
    return image


# These two captions reuse the resident road font. Bank zero still only
# needs the original 124 patterns, and the pause master stays editable as is.
PAUSE_HINTS = ((4, "@@@ IN A LINE  +1X", 0), (13, "MAX X5  STUMBLE X1", 4))


def pause_cells():
    cells = {}
    for row, phrase, slot in PAUSE_HINTS:
        assert len(phrase) <= 20 and len(phrase) % 2 == 0
        for col, ch in enumerate(phrase, (20-len(phrase))//2):
            cells[col*8, row*8] = (ch, slot)
    return cells


def pause_frame():
    image = illustration("Pause")
    for (x,y), (ch,slot) in pause_cells().items():
        for dy, row in enumerate(FONT[ch].split(), 1):
            for dx, bit in enumerate(row, int(ch != "@")):
                if bit == "1":
                    image.putpixel((x+dx,y+dy), PALETTES[slot][3])
    return image


def write_panel(out, name, master):
    tiles = digit_tiles(PALETTES[7]) if name == "pause" else {bytes(16): 0}
    resident = {}
    if name == "pause":
        for pos, (ch,slot) in pause_cells().items():
            resident[pos] = (f"FONT_FIRST+{GLYPHS.index(ch)}", 8 | slot)
    write_map(out, name, master, (PALETTES, (), ()), tiles, BANK_SIZE, resident=resident)
    if len(tiles) > (128 if name == "pause" else 320):
        raise ValueError(f"{name} tile budget exceeded ({len(tiles)})")
    carray(out, "uint8_t", name + "_tiles", b"".join(tiles))
    carray(out, "uint16_t", name + "_colors", [hardware_color(c) for row in PALETTES for c in row])
    out.write(f'const struct Panel {name}_panel = {{{len(tiles)}, {name}_tiles, {name}_map, {name}_attrs, {name}_colors}};\n')


def build():
    build_illustrations(SRC)
    build_opening(SRC)
    with (SRC / "menu_panel_data.h").open("w") as out:
        out.write("/* Generated from art/storm by tools/build_panels.py. */\n")
        write_panel(out, "guide", guide())
        write_panel(out, "pause", illustration("Pause"))


if __name__ == "__main__":
    build()

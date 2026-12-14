"""Pack the native menu, illustrated title, opening and memorial for the cartridge."""

from pathlib import Path

from PIL import ImageChops

from forest_hills_art import carray
from build_opening import build_opening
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

# The pause cassette uses two of the spare palettes. Keep the shared
# title digit pens in slot seven and the guide export unchanged.
PAUSE_PALETTES = (
    *PALETTES[:4],
    (DARK, (56, 48, 72), (96, 88, 120), QUIET),
    (DARK, (232, 168, 96), RED, GOLD),
    *PALETTES[6:],
)


def guide():
    image = illustration("Guide")
    up = image.crop((31, 54, 38, 61))
    for x, y, angle in ((31, 81, 180), (13, 27, 90), (31, 27, 270)):
        if ImageChops.difference(up.rotate(angle), image.crop((x, y, x+7, y+7))).getbbox():
            raise ValueError("Guide arrows must share the same pivot")
    return image


def write_panel(out, name, master):
    palettes = PAUSE_PALETTES if name == "pause" else PALETTES
    if name == "pause":
        for x, right in ((8, 72), (120, 128)):
            if master.crop((x, 104, right, 112)).getcolors() != [(8 * (right - x), DARK)]:
                raise ValueError("Keep the live score and multiplier digits clear")
    tiles = digit_tiles(palettes[7]) if name == "pause" else {bytes(16): 0}
    write_map(out, name, master, (palettes, (), ()), tiles, 128 if name == "pause" else BANK_SIZE)
    if (name == "pause" and not 128 < len(tiles) <= 192) or len(tiles) > 320:
        raise ValueError(f"{name} tile budget exceeded ({len(tiles)})")
    carray(out, "uint8_t", name + "_tiles", b"".join(tiles))
    carray(out, "uint16_t", name + "_colors", [hardware_color(c) for row in palettes for c in row])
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

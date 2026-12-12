"""Pack the illustrated title and menu panels for the cartridge."""

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from forest_hills_art import carray, pack
from build_opening import build_opening
from title_hardware import DARK, GOLD, RED, WINE, build_illustrations

# Match the cabinet lettering and borders to the two illustrations while
# retaining the lighter blue-gray for the guide's smallest instructions.
MENU_INKS = {
    (8,16,24): DARK, (240,216,168): GOLD, (248,40,64): RED,
    (112,48,72): WINE, (32,32,56): (32,24,48),
}

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art" / "rooftop"
SRC = ROOT / "src"



def sheet(name):
    return Image.open(ART / (name + ".png"))


def glyphs():
    image = sheet("type")
    return [
        image.crop((x, y, x + 8, y + 8))
        for y in range(0, image.height, 8)
        for x in range(0, image.width, 8)
    ]


def ink_mask(image):
    return Image.frombytes("L", image.size, image.tobytes()).point(lambda n: 255 if n else 0)


def harmonize(image):
    panel = Image.new("RGB", image.size)
    pixels = image.load()
    panel.putdata([MENU_INKS.get(pixels[x, y], pixels[x, y])
                   for y in range(image.height) for x in range(image.width)])
    return panel


def guide():
    from build_art import FONT

    image = sheet("guide").convert("RGB")
    # Reuse the title, control wells, lettering and bottom button bar.
    # Two short rules fit below the hands without covering an arrow.
    original = image.copy()
    image.paste((8, 16, 24), (0, 0, 160, 120))
    image.paste(original.crop((0, 6, 160, 20)), (0, 2))
    gold = (240, 216, 168)
    paper = (224, 224, 208)
    quiet = (144, 168, 176)

    letters = {**FONT, "=": "00000 00000 11111 00000 11111 00000 00000"}

    def text(x, y, line, ink):
        for j, letter in enumerate(line):
            for dy, bits in enumerate(letters[letter].split()):
                for dx, bit in enumerate(bits):
                    if bit == "1":
                        image.putpixel((x+j*6+dx, y+dy), ink)

    rows = (("MOVE. TAP TO TURN", "DODGE LONG RIFTS"),
            ("JUMP LOW VINES", "AND SHORT RIFTS"),
            ("DUCK UNDER BATS", "AND HIGH VINES"))
    for i, (action, detail) in enumerate(rows):
        image.paste(original.crop((0, 27, 48, 51)), (0, 19+i*27))
        text(53, (22, 48, 76)[i], action, gold)
        text(53, (33, 59, 88)[i], detail, paper)
    text(11, 101, "ALL 3 TAPES +1X  MAX X5", gold)
    image.paste(original.crop((0, 113, 55, 120)), (0, 112))
    text(83, 112, "STUMBLE = X1", quiet)
    controls = sheet("guide-controls")
    masks = [ink_mask(controls.crop((x, 0, x + 8, 8))) for x in range(0, controls.width, 8)]
    arrow = masks[0].crop((0, 0, 7, 7))
    for i, angle in enumerate((0, 180, 90, 270)):
        if ImageChops.difference(arrow.rotate(angle), masks[i].crop((0, 0, 7, 7))).getbbox():
            raise ValueError("Guide arrows must share the same pivot")
    layouts = (
        ((2, 13), (3, 31)),
        ((4, 12), (6, 22), (0, 31)),
        ((5, 12), (6, 22), (1, 31)),
    )
    for row, layout in enumerate(layouts):
        for glyph, x in layout:
            key = ImageOps.colorize(masks[glyph], "#081018", "#e0e0d0")
            image.paste(key, (x, 27 + row * 27))
    return harmonize(image)


def write_panel(out, name, choices, font):
    palettes = [[tuple(bytes.fromhex(color)) for color in row] for row in choices[name]]
    palettes = [[MENU_INKS.get(c, c) for c in row] for row in palettes]
    tiles = {bytes(pack(glyph)): i for i, glyph in enumerate(font[:11])}
    if len(tiles) != 11:
        raise ValueError("Live digits must occupy the first eleven tiles")

    def write_map(label, image):
        ids, attrs = [], []
        for y in range(0, image.height, 8):
            for x in range(0, image.width, 8):
                patch = image.crop((x, y, x + 8, y + 8))
                pixels = [patch.getpixel((col, row)) for row in range(8) for col in range(8)]
                colors = set(pixels)
                slot = next((i for i, row in enumerate(palettes) if colors.issubset(row)), None)
                if slot is None:
                    raise ValueError(f"Unrepresentable {label} tile at ({x}, {y})")
                local = Image.new("P", (8, 8))
                local.putdata([palettes[slot].index(color) for color in pixels])
                key = bytes(pack(local))
                number = tiles.setdefault(key, len(tiles))
                ids.append(number % 160)
                attrs.append(slot | (8 if number >= 160 else 0))
        carray(out, "uint8_t", label + "_map", ids)
        carray(out, "uint8_t", label + "_attrs", attrs)

    master = guide() if name == "guide" else harmonize(sheet(name).convert("RGB"))
    write_map(name, master)
    if len(tiles) > (128 if name == "pause" else 320):
        raise ValueError(f"{name} tile budget exceeded ({len(tiles)})")
    carray(out, "uint8_t", name + "_tiles", b"".join(tiles))
    words = [(r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) for row in palettes for r, g, b in row]
    carray(out, "uint16_t", name + "_colors", words)
    out.write(f'const struct Panel {name}_panel = {{{len(tiles)}, {name}_tiles, {name}_map, {name}_attrs, {name}_colors}};\n')


def build():
    choices = json.loads((ART / "panel-palettes.json").read_text())
    font = glyphs()
    build_illustrations(SRC)
    build_opening(SRC)
    with (SRC / "menu_panel_data.h").open("w") as out:
        out.write("/* Generated from art/rooftop by tools/build_panels.py. */\n")
        for name in ("guide", "pause"):
            write_panel(out, name, choices, font)


if __name__ == "__main__":
    build()

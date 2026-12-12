"""Pack the illustrated title and menu panels for the cartridge."""

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from forest_hills_art import carray, pack
from title_hardware import build_title

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art" / "rooftop"
SRC = ROOT / "src"
GLYPHS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-./!><'"
REASONS = ("CAUGHT BY BATS!", "MISSED THE TURN!", "FELL IN THE RIFT!", "RUN ENDED!")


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
    return image


def reason_strip(master, glyph_images, phrase):
    text = Image.new("L", (len(phrase) * 8, 8))
    for i, char in enumerate(phrase):
        ink = ink_mask(glyph_images[GLYPHS.index(char)])
        text.paste(ink, (i * 8, 0))
    text = text.crop(text.getbbox())
    strip = master.crop((0, 96, 160, 128))
    x = (strip.width - text.width) // 2
    y = (strip.height - text.height) // 2 - 1
    strip.paste((248, 40, 64), (x, y, x + text.width, y + text.height), text)
    return strip


def write_panel(out, name, choices, font):
    palettes = [[tuple(bytes.fromhex(color)) for color in row] for row in choices[name]]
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

    master = guide() if name == "guide" else sheet(name).convert("RGB")
    write_map(name, master)
    if name == "memorial":
        for i, reason in enumerate(REASONS):
            write_map(f"reason{i}", reason_strip(master, font, reason))
        label = master.crop((0, 72, 160, 88))
        label.paste(sheet("memorial-record").convert("RGB"), (80, 4))
        write_map("record", label)
        for suffix in ("map", "attrs"):
            maps = ",".join(f"reason{i}_{suffix}" for i in range(len(REASONS)))
            out.write(f"const uint8_t * const reasons_{suffix}[] = {{{maps}}};\n")
    if len(tiles) > (128 if name == "pause" else 320):
        raise ValueError(f"{name} tile budget exceeded ({len(tiles)})")
    carray(out, "uint8_t", name + "_tiles", b"".join(tiles))
    words = [(r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) for row in palettes for r, g, b in row]
    carray(out, "uint16_t", name + "_colors", words)
    out.write(f'const struct Panel {name}_panel = {{{len(tiles)}, {name}_tiles, {name}_map, {name}_attrs, {name}_colors}};\n')


def build():
    choices = json.loads((ART / "panel-palettes.json").read_text())
    font = glyphs()
    build_title(SRC, font)
    banks = (
        ("menu_panel_data.h", ("guide", "pause")),
        ("result_panel_data.h", ("memorial",)),
    )
    for filename, names in banks:
        with (SRC / filename).open("w") as out:
            out.write("/* Generated from art/rooftop by tools/build_panels.py. */\n")
            for name in names:
                write_panel(out, name, choices, font)


if __name__ == "__main__":
    build()

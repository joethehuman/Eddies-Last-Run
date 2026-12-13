"""Compose the V4 illustrations at native color with ordinary CGB maps and objects.

The placement files only allocate palette slots and 8x16 object rectangles.
The packer derives masks, attributes and pattern data from the Aseprite exports.
A pixel that does not fit is an error. No nearest-color or nearest-tile fallback.
"""

import json
from io import StringIO
from pathlib import Path

from PIL import Image

from build_art import FONT
from forest_hills_art import carray, pack

ART = Path(__file__).resolve().parents[1] / "art" / "storm"
DARK = (16, 8, 24)
GOLD = (248, 224, 168)
RED = (232, 16, 56)
WINE = (136, 0, 48)
REASONS = ("CAUGHT BY BATS!", "MISSED THE TURN!", "FELL IN THE RIFT!", "RUN ENDED!")
BANK_SIZE = 160  # Shared with panel_tiles. Bank 0 also holds the dedication at 192.
OBJ_FIRST = 176


def illustration(name):
    image = Image.open(ART / f"{name}.png").convert("RGBA")
    if image.size != (160, 144) or image.getchannel("A").getextrema() != (255, 255):
        raise ValueError(f"{name}: expected an opaque 160 x 144 export")
    return image.convert("RGB")


def caption(phrase):
    mask = Image.new("L", (len(phrase) * 6, 7))
    for i, ch in enumerate(phrase):
        for y, row in enumerate(FONT[ch].split()):
            for x, bit in enumerate(row):
                if bit == "1":
                    mask.putpixel((i*6+x, y), 255)
    return mask.crop(mask.getbbox())


def number(value, top=0):
    strip = Image.new("RGB", (64, 8), DARK)
    for i, digit in enumerate(f"{value:08d}"):
        glyph = caption("O" if digit == "0" else digit)
        x = 8*i + (7-glyph.width)//2
        strip.paste(GOLD, (x, top, x+glyph.width, top+7), glyph)
    return strip


def strip(text, ink=GOLD, rules=False):
    mask = caption(text)
    result = Image.new("RGB", (160 if rules else 80, 8), DARK)
    x = (result.width-mask.width)//2
    y = int(rules)
    result.paste(ink, (x, y, x+mask.width, y+7), mask)
    if rules:
        result.paste(WINE, (10, 4, x-8, 5))
        result.paste(WINE, (168-x, 4, 150, 5))
    else:
        result.paste(WINE, (0, 0, 1, 8))  # Continue the vertical score divider.
    return result


def hardware_color(rgb):
    r, g, b = rgb
    if (r | g | b) & 7:
        raise ValueError(f"{rgb} not in the RGB555 palette")
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def load_layout(name, card=None):
    layout = json.loads((ART / f"{name}.json").read_text())
    if card is not None:
        layout = layout[card]
    bg, obj = [
        [[tuple(bytes.fromhex(ink)) for ink in p] for p in layout[key]]
        for key in ("background", "objects")
    ]
    boxes = layout["pieces"]
    if (len(bg) != 8 or len(obj) != 8 or any(len(p) != 4 for p in bg)
            or any(len(p) != 3 for p in obj) or (card is None and bg[7][::3] != [DARK, GOLD])):
        raise ValueError(f"{name}: invalid CGB palette or missing score pens")
    if len(boxes) > 40 or max(sum(y <= line < y+16 for _, y, _ in boxes) for line in range(144)) > 10:
        raise ValueError(f"{name}: too many objects")
    for x, y, slot in boxes:
        if x % 8 or y % 8 or not (0 <= x <= 152 and 0 <= y <= 128 and 0 <= slot < 8):
            raise ValueError(f"{name}: invalid piece at {x},{y}")
    return bg, obj, boxes


def write_map(out, label, image, layout, tiles, bank_size, pieces=(), resident=None):
    bg, obj, boxes = layout
    ids, attrs = [], []
    for y in range(0, image.height, 8):
        for x in range(0, image.width, 8):
            patch = image.crop((x, y, x+8, y+8))
            if resident and (x, y) in resident:
                if patch.getcolors() != [(64, DARK)]:
                    raise ValueError(f"{label} text covers the master at ({x},{y})")
                tile, attr = resident[x, y]
                ids.append(tile)
                attrs.append(attr)
                continue
            colors = [patch.getpixel((u, v)) for v in range(8) for u in range(8)]
            # At most one opaque pixel per position, even on overlapping objects.
            overlays = [(o, obj[p], y-top) for o, (left, top, p) in zip(pieces, boxes)
                        if left == x and top <= y < top+16]
            extra = {ink for _, palette, _ in overlays for ink in palette}
            options = [p for p in range(8) if set(colors) <= set(bg[p]) | extra]
            if not options:
                raise ValueError(f"{label} cannot represent ({x},{y}) {set(colors)-extra}")
            slot = max(options, key=lambda p: sum(c in bg[p] for c in colors))
            local = Image.new("L", (8, 8))
            for n, color in enumerate(colors):
                pos = n % 8, n // 8
                if color in bg[slot]:
                    local.putpixel(pos, bg[slot].index(color))
                else:
                    layer, inks, dy = next(o for o in overlays if color in o[1])
                    layer.putpixel((pos[0], pos[1]+dy), 1+inks.index(color))
            tile = tiles.setdefault(bytes(pack(local)), len(tiles))
            ids.append(tile - bank_size if tile >= bank_size else tile)
            attrs.append(slot | (8 if tile >= bank_size else 0))
    carray(out, "uint8_t", label + "_map", ids)
    carray(out, "uint8_t", label + "_attrs", attrs)


def digit_tiles(palette, top=0):
    tiles = {bytes(16): 0}
    for digit in range(10):
        glyph = number(digit, top).crop((56, 0, 64, 8))
        local = Image.new("L", (8, 8))
        local.putdata([palette.index(glyph.getpixel((x, y))) for y in range(8) for x in range(8)])
        tiles[bytes(pack(local))] = digit + 1
    if len(tiles) != 11:
        raise ValueError("Live digits must occupy the first eleven tiles")
    return tiles


def encode(out, name, layout_name, poses, strips):
    layout = bg, obj, boxes = load_layout(layout_name)
    tiles = digit_tiles(bg[7], int(layout_name == "Results"))
    obj_tiles, indices = {}, []
    for label, frame in poses:
        pieces = [Image.new("L", (8, 16)) for _ in boxes]
        write_map(out, label, frame, layout, tiles, BANK_SIZE, pieces)
        indices.append([OBJ_FIRST+2*obj_tiles.setdefault(bytes(pack(o)), len(obj_tiles)) for o in pieces])
    for label, image in strips:
        write_map(out, label, image, layout, tiles, BANK_SIZE)
    if len(tiles) > BANK_SIZE+OBJ_FIRST or OBJ_FIRST+len(obj_tiles)*2 > 256:
        raise ValueError(f"{name} VRAM overflow ({len(tiles)} tiles and {len(obj_tiles)} pairs)")
    if len(indices) > 1:
        changes = [v for i, (a, b) in enumerate(zip(*indices)) if a != b for v in (i, a, b)]
        carray(out, "uint8_t", name + "_strokes", changes)
    coords = [v for (x, y, p), tile in zip(boxes, indices[0]) for v in (x+8, y+16, tile, p)]
    carray(out, "uint8_t", name + "_objects", coords)
    carray(out, "uint8_t", name + "_tiles", b"".join(tiles))
    carray(out, "uint8_t", name + "_obj_tiles", b"".join(obj_tiles))
    carray(out, "uint16_t", name + "_colors", [hardware_color(c) for p in bg for c in p])
    carray(out, "uint16_t", name + "_obj_colors", [hardware_color(c) for p in obj for c in [DARK, *p]])
    out.write(f"#define {name.upper()}_OBJ_FIRST {OBJ_FIRST}u\n")
    out.write(f"const struct Panel {name}_panel = {{{len(tiles)}, {name}_tiles, "
              f"{name}_map, {name}_attrs, {name}_colors}};\n")


def record_glints():
    # Two spare cells on either side of the record lettering. The left
    # one contains the vertical rule between the two score columns.
    border = strip("NEW RECORD!")
    glints = Image.new("RGB", (16, 32), DARK)
    for stage, pattern in enumerate((
            (),
            ("o",),
            (".o.", "o#o", ".o."),
            ("..o..", "..#..", ".o#o.", "o###o", ".o#o.", "..#..", "..o.."))):
        for col in (0, 1):
            x = 72*col
            cell = border.crop((x, 0, x+8, 8))
            for dy, row in enumerate(pattern, 3-len(pattern)//2):
                for dx, ink in enumerate(row, 4-col-len(row)//2):
                    if ink != ".":
                        assert cell.getpixel((dx,dy)) == DARK
                        cell.putpixel((dx,dy), GOLD if ink == "#" else RED)
            glints.paste(cell, (8*col,8*stage))
    return glints


def build_illustrations(src):
    title = illustration("Title")
    with StringIO() as out:
        out.write("/* Native art/storm/Title.aseprite. Generated by tools/build_panels.py. */\n")
        encode(out, "title", "Title", [("title", title), ("strum", illustration("Strum"))], [])
        title_data = out.getvalue()
    with StringIO() as out:
        out.write("/* Native art/storm/Results.aseprite. Generated by tools/build_panels.py. */\n")
        strips = [(f"reason{i}", strip(line, RED, True)) for i, line in enumerate(REASONS)]
        strips.append(("record", strip("NEW RECORD!")))
        strips.append(("glints", record_glints()))
        encode(out, "memorial", "Results", [("memorial", illustration("Results"))], strips)
        for suffix in ("map", "attrs"):
            maps = ",".join(f"reason{i}_{suffix}" for i in range(len(REASONS)))
            out.write(f"const uint8_t * const reasons_{suffix}[] = {{{maps}}};\n")
        (src / "result_panel_data.h").write_text(out.getvalue())
    (src / "title_data.h").write_text(title_data)
    player = ART.parents[2] / "preview/player"
    if player.is_dir():
        title.paste(number(0), (64, 136))
        title.save(player / "title.png", optimize=True)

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
BLUE = (128, 152, 184)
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


def record_header():
    """Keep the original six-pixel HIGH SCORE face in both columns."""
    master = illustration("Results")
    high = master.crop((96, 89, 145, 95))
    letters = {
        "E": master.crop((48, 89, 52, 95)),
        "R": master.crop((43, 89, 47, 95)),
    }
    for ch, rows in {
        "N": ("1001", "1101", "1101", "1011", "1001", "1001"),
        "W": ("10001", "10001", "10101", "10101", "10101", "01010"),
        "P": ("1110", "1001", "1001", "1110", "1000", "1000"),
        "V": ("10001", "10001", "10001", "10001", "01010", "00100"),
    }.items():
        glyph = Image.new("RGB", (len(rows[0]), 6))
        glyph.putdata([BLUE if bit == "1" else DARK for row in rows for bit in row])
        letters[ch] = glyph
    result = Image.new("RGB", (160, 8), DARK)
    for x, prefix in ((4, "NEW"), (84, "PREV")):
        for ch in prefix:
            result.paste(letters[ch], (x, 1))
            x += letters[ch].width + 1
        result.paste(high, (x+3, 1))
    result.paste(BLUE, (74, 1, 75, 5))
    result.putpixel((74, 6), BLUE)
    result.paste(WINE, (80, 0, 81, 8))
    return result


def detail_row(reason, long_time):
    """Lay out the fixed parts of the clock and cause, centered as a pair."""
    text = caption(reason)
    width = (6 if long_time else 5)*6-1
    left = (160 - (10 + width + 11 + text.width))//2
    if left < 0:
        raise ValueError(f"Time and {reason} exceed the results panel")
    row = Image.new("RGB", (160, 8), DARK)
    for y, bits in enumerate(("0011100", "0100010", "1001001", "1001101",
                              "1000001", "0100010", "0011100"), 1):
        for x, bit in enumerate(bits):
            if bit == "1":
                row.putpixel((left+x, y), BLUE)
    end = left + 10 + width
    row.paste(WINE, (end+5, 0, end+6, 8))
    row.paste(RED, (end+11, 1, end+11+text.width, 8), text)
    return row, left+10


def write_details(out):
    # Only one row lives in VRAM. Keep the eight possible layouts in ROM
    # and add the cream digits to the selected one at the end of a run.
    bg, obj, boxes = load_layout("Results")
    first = OBJ_FIRST - 20
    carray(out, "uint8_t", "detail_map", range(first, OBJ_FIRST))
    starts, attrs, tiles = [], [], []
    for long_time in (False, True):
        for reason in REASONS:
            row, start = detail_row(reason, long_time)
            starts.append(start)
            for x in range(0, 160, 8):
                block = row.crop((x, 0, x+8, 8))
                colors = list(block.getdata())
                slot = 4 if BLUE in colors else 7
                assert bg[slot][3] == GOLD
                local = Image.new("L", (8, 8))
                local.putdata([bg[slot].index(c) for c in colors])
                tiles.extend(pack(local))
                attrs.append(8 | slot)
    carray(out, "uint8_t", "detail_start", starts)
    carray(out, "uint8_t", "detail_attrs", attrs)
    carray(out, "uint8_t", "detail_tiles", tiles)
    carray(out, "uint8_t", "time_glyphs",
           [int(bits, 2) for ch in "O123456789:" for bits in FONT[ch].split()], 7)
    # The first P and the rule touch one tile. No master BG palette
    # contains both inks. Use a single extra object in the label row only.
    assert obj[0][0] == WINE and len(boxes) < 40
    assert all(sum(y <= line < y+16 for _, y, _ in boxes) < 10 for line in range(88, 104))
    divider = Image.new("L", (8, 16))
    divider.paste(1, (0, 0, 1, 8))
    carray(out, "uint8_t", "record_divider", pack(divider))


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


def encode(out, name, layout_name, poses, strips, reserve=0, reserve_obj=0):
    layout = bg, obj, boxes = load_layout(layout_name)
    tiles = digit_tiles(bg[7], int(layout_name == "Results"))
    obj_tiles, indices = {}, []
    for label, frame in poses:
        pieces = [Image.new("L", (8, 16)) for _ in boxes]
        write_map(out, label, frame, layout, tiles, BANK_SIZE, pieces)
        indices.append([OBJ_FIRST+2*obj_tiles.setdefault(bytes(pack(o)), len(obj_tiles)) for o in pieces])
    for label, image in strips:
        write_map(out, label, image, layout, tiles, BANK_SIZE)
    if len(tiles)+reserve > BANK_SIZE+OBJ_FIRST or OBJ_FIRST+len(obj_tiles)*2+reserve_obj > 256:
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
    # Two spare cells on either side of the winning digits.
    glints = Image.new("RGB", (16, 32), DARK)
    for stage, pattern in enumerate((
            (),
            ("o",),
            (".o.", "o#o", ".o."),
            ("..o..", "..#..", ".o#o.", "o###o", ".o#o.", "..#..", "..o.."))):
        for col in (0, 1):
            cell = Image.new("RGB", (8, 8), DARK)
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
        header = record_header()
        header.paste(DARK, (80, 0, 81, 8))  # Supplied by record_divider.
        strips = [("record", header), ("glints", record_glints())]
        encode(out, "memorial", "Results", [("memorial", illustration("Results"))], strips,
               reserve=20, reserve_obj=2)
        write_details(out)
        (src / "result_panel_data.h").write_text(out.getvalue())
    (src / "title_data.h").write_text(title_data)
    player = ART.parents[2] / "preview/player"
    if player.is_dir():
        title.paste(number(0), (64, 136))
        title.save(player / "title.png", optimize=True)

"""Pack the flat title into native background rows, sprite masks and palette writes."""
import json

from PIL import Image

from cover import illustration, score_digits
from forest_hills_art import carray, pack, palette555

WIDTH, HEIGHT = 160, 144
SCENE_TOP, SCENE_END = 32, 120
TILE_BANK_SIZE = 192


def rgb555(rgb):
    r, g, b = (round(value * 31 / 255) for value in rgb)
    return r | (g << 5) | (b << 10)


def title_rows(layout, colors, ui):
    # A new map row can choose a palette for just part of an eight-pixel tile.
    # Each copy still points at the same graphics and uses the same tile scanline.
    maps = {y: [0] * 20 for y in range(0, SCENE_TOP, 8)}
    for y, groups in layout["strips"]:
        if (y in maps or not SCENE_TOP <= y < SCENE_END or len(groups) != 20
                or any(group not in "01234567" for group in groups)):
            raise ValueError(f"Invalid title map row at {y}")
        maps[y] = [int(group) for group in groups]
    maps.update({y: [7] * 20 for y in range(SCENE_END, HEIGHT, 8)})
    if len(maps) > 64 or not set(range(0, HEIGHT, 8)).issubset(maps):
        raise ValueError("Title rows must cover every tile and fit both hardware maps")

    # Keep ordinary tile rows at slots 0..17, including the runtime score row.
    slots = {y: y // 8 for y in range(0, HEIGHT, 8)}
    for y in sorted(maps):
        if y not in slots:
            slots[y] = len(slots)
    slot_for_line, groups_for_line = [], []
    for y in range(HEIGHT):
        if y in maps:
            groups, slot = maps[y], slots[y]
        groups_for_line.append(groups)
        slot_for_line.append(slot)

    palettes = [ui] * SCENE_TOP
    current = [[colors[c] for c in quartet] for quartet in layout["initialPalettes"]]
    changes = {y: [colors[c] for c in entries] for y, *entries in layout["paletteChanges"]}
    for y in range(SCENE_TOP, SCENE_END):
        if y != SCENE_TOP:
            first = 2 * (y % 4)
            pair = changes[y]
            current = current.copy()
            current[first:first + 2] = [pair[:4], pair[4:]]
        palettes.append(current)
    palettes.extend([ui] * (HEIGHT - SCENE_END))
    return maps, slots, groups_for_line, slot_for_line, palettes


def split_pixels(image, groups, palettes, boxes, obj_palettes):
    bg = Image.new("L", image.size)
    masks = [Image.new("L", (8, 16)) for _ in boxes]
    overlay = Image.new("RGBA", (WIDTH, SCENE_END))
    source = image.convert("RGB")
    for y in range(HEIGHT):
        active = [i for i, (_, top, _) in enumerate(boxes) if top <= y < top + 16]
        if len(active) > 10:
            raise ValueError(f"Title sprites exceed the scanline limit at y={y}")
        for x in range(WIDTH):
            rgb = source.getpixel((x, y))
            color = rgb555(rgb)
            bg_colors = palettes[y][groups[y][x // 8]]
            if color in bg_colors:
                bg.putpixel((x, y), bg_colors.index(color))
                continue
            for i in active:
                left, top, group = boxes[i]
                inks = obj_palettes[group]
                if left <= x < left + 8 and color in inks:
                    masks[i].putpixel((x - left, y - top), inks.index(color) + 1)
                    overlay.putpixel((x, y), (*rgb, 255))
                    break
            else:
                raise ValueError(f"Title layout cannot reproduce pixel ({x}, {y}) with color {rgb}")
    return bg, masks, overlay


def raster_packets(slots, palettes, ui):
    # Prepare three palette pairs during the header. After the illustration,
    # restore the menu and logo palettes for the rest of this and the next frame.
    packets = []
    for y in range(SCENE_TOP - 3, SCENE_END + 2):
        first = 2 * (y % 4)
        banks = palettes[max(y, SCENE_TOP)]
        if y >= SCENE_END:
            first = 6 if y == SCENE_END else 0
            banks = ui
        slot = slots[y]
        scroll = (slot % 32 - y // 8) * 8
        # LCD on, BG on, 8000 tiles, 8x16 objects, selected BG map.
        lcdc = 0x97 | (0x08 if slot >= 32 else 0)
        packets.extend((scroll & 255, lcdc, 0x80 | (first * 8)))
        for palette in banks[first:first + 2]:
            for word in palette:
                packets.extend((word & 255, word >> 8))
    return packets


def build_title(art, src, font):
    layout = json.loads((art / "title-layout.json").read_text())
    colors = [rgb555(bytes.fromhex(c[1:])) for c in layout["colors"]]
    image, ui_inks = illustration(art / "title-scene.png", font)
    ui_words = palette555(ui_inks)
    ui = [ui_words[i:i + 4] for i in range(0, 32, 4)]
    maps, slots, groups, line_slots, palettes = title_rows(layout, colors, ui)
    boxes = layout["sprites"]
    obj_palettes = [[colors[c] for c in inks] for inks in layout["spritePalettes"]]
    if len(boxes) > 40 or len(obj_palettes) > 8:
        raise ValueError("Title layout exceeds the hardware sprite budget")
    bg, masks, overlay = split_pixels(image, groups, palettes, boxes, obj_palettes)

    # The game writes these ten IDs directly when it displays the saved best score.
    tiles = {pack(tile): digit for digit, tile in enumerate(score_digits(font))}
    assert len(tiles) == 10
    tilemap, attrs = [0] * (20 * len(slots)), [0] * (20 * len(slots))
    for y, slot in sorted(slots.items()):
        top = y & ~7
        for col, group in enumerate(maps[y]):
            x = col * 8
            pattern = pack(bg.crop((x, top, x + 8, top + 8)))
            tile = tiles.setdefault(pattern, len(tiles))
            tilemap[slot * 20 + col] = tile % TILE_BANK_SIZE
            attrs[slot * 20 + col] = group | (8 if tile >= TILE_BANK_SIZE else 0)
    bank0, bank1 = list(tiles)[:TILE_BANK_SIZE], list(tiles)[TILE_BANK_SIZE:]
    obj_base = (len(bank1) + 1) & ~1
    obj_tiles, pieces = {}, []
    for (x, y, group), mask in zip(boxes, masks):
        if mask.getbbox():
            pattern = pack(mask)
            pair = obj_tiles.setdefault(pattern, len(obj_tiles))
            pieces.extend((x + 8, y + 16, pair * 2, group))
    if not bank1 or len(bank1) > TILE_BANK_SIZE or obj_base + 2 * len(obj_tiles) > 256:
        raise ValueError("Title background and sprites exceed their VRAM banks")

    image.save(art / "title.png")
    overlay.save(art / "title-overlays.png")
    with (src / "title_data.h").open("w") as out:
        out.write("/* Generated from the flat title artwork by tools/build_art.py. */\n")
        for name, patterns in (("title_tiles_bank0", bank0), ("title_tiles_bank1", bank1),
                               ("title_obj_tiles", obj_tiles)):
            carray(out, "uint8_t", name, [v for pattern in patterns for v in pattern])
        carray(out, "uint8_t", "title_map", tilemap)
        carray(out, "uint8_t", "title_attrs", attrs)
        carray(out, "uint16_t", "title_colors", ui_words)
        carray(out, "uint16_t", "title_obj_colors", [v for p in obj_palettes for v in [0, *p]])
        carray(out, "uint8_t", "title_obj_positions", pieces)
        packets = raster_packets(line_slots, palettes, ui)
        carray(out, "uint8_t", "title_raster", packets, 19)
        out.write(f"#define TITLE_RASTER_LINES {len(packets) // 19}\n")
        out.write(f"#define TITLE_MAP_ROWS {len(slots)}u\n")
        out.write(f"#define TITLE_BANK0_TILES {len(bank0)}u\n")
        out.write(f"#define TITLE_BANK1_TILES {len(bank1)}u\n")
        out.write(f"#define TITLE_OBJ_FIRST_TILE {obj_base}u\n")
        out.write(f"#define TITLE_OBJ_TILE_COUNT {2 * len(obj_tiles)}u\n")
        out.write(f"#define TITLE_OBJ_COUNT {len(pieces) // 4}u\n")

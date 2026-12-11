"""Compile the layered rooftop master to CGB tiles, objects and scanline colors."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from PIL import Image

from forest_hills_art import carray, pack

ART = Path(__file__).resolve().parents[1] / "art/rooftop"
WIDTH, HEIGHT = 160, 144
ART_TOP, ART_BOTTOM = 32, 120
OBJ_FIRST = 208
HAND_X, HAND_Y = 40, 72
# Header, roof sill, and live text. Score glyphs use pens zero and three.
UI = {0: ("100810", "601830", "b01838", "f82840"),
      6: ("181018", "b06058", "f8c880", "181018"),
      7: ("100810", "382838", "e8a050", "f0d8a8")}


def words(image):
    rgb = np.asarray(image, dtype=np.uint16)[..., :3] >> 3
    return rgb[..., 0] | (rgb[..., 1] << 5) | (rgb[..., 2] << 10)


def read_layers():
    layers = {}
    canvas = Image.new("RGBA", (WIDTH, HEIGHT))
    with ZipFile(ART / "title.ora") as archive:
        stack = ElementTree.fromstring(archive.read("stack.xml"))
        for layer in reversed(stack.findall("./stack/layer")):
            if layer.get("visibility") == "hidden":
                continue
            image = Image.open(BytesIO(archive.read(layer.attrib["src"]))).convert("RGBA")
            at = (int(layer.get("x", 0)), int(layer.get("y", 0)))
            full = Image.new("RGBA", canvas.size)
            full.paste(image, at)
            layers[layer.attrib["name"]] = np.asarray(full)
            canvas = Image.alpha_composite(canvas, full)
    return layers, canvas.convert("RGB")


def obj_data(layers):
    objects, tiles, colors = [], [], []
    covered = np.zeros((HEIGHT, WIDTH), bool)
    for name, rgba in layers.items():
        # These two layers fit the background. The other inks share seven OBJ palettes.
        if name in ("Title and figure", "Headstock and nut"):
            continue
        mask = rgba[:, :, 3] != 0
        if np.any(mask & covered):
            raise ValueError(f"Overlapping object inks on {name}")
        covered |= mask
        color = words(rgba)
        inks = sorted(map(int, np.unique(color[mask])))
        if len(inks) > 3:
            raise ValueError(f"{name} exceeds three opaque object inks")
        pixels = np.zeros_like(color, dtype=np.uint8)
        palette = len(colors) // 4
        colors.extend([0] + inks + [0] * (3 - len(inks)))
        for pen, ink in enumerate(inks, 1):
            pixels[mask & (color == ink)] = pen
        for y in range(0, HEIGHT, 8):
            for x in range(0, WIDTH, 8):
                tile = pixels[y:y + 8, x:x + 8]
                if tile.any():
                    objects.extend((x + 8, y + 16, palette))
                    tiles.extend(pack(Image.fromarray(tile)))
    bats = Image.open(ART / "title-bats.png")
    for x in range(0, bats.width, 8):
        piece = bats.crop((x, 3, x + 8, 11))
        if sum(piece.getdata()) != sum(bats.crop((x, 0, x + 8, 16)).getdata()):
            raise ValueError("A wing tip falls outside its native object")
        tiles.extend(pack(piece))
    if len(colors) != 7 * 4 or OBJ_FIRST + len(tiles) // 16 > 256 or len(objects) // 3 + 4 > 40:
        raise ValueError("Rooftop object budget exceeded")
    return covered, objects, tiles, colors


def scanline_objects(objects):
    counts = np.zeros(HEIGHT, int)
    for y in objects[1::3]:
        counts[y - 16:y - 8] += 1
    # Two 8×8 pieces per bat, including their transparent edge pixels. These
    # bounds cover the entire title flight, including the last held pose.
    counts[43:59] += 2
    counts[53:68] += 2
    if counts.max() > 10:
        raise ValueError("More than ten objects can occupy a title scanline")
    return counts


def tile_groups(rest):
    scene = np.array([list(row) for row in (ART / "title-palettes.txt").read_text().splitlines()], int)
    if scene.shape != ((ART_BOTTOM - ART_TOP) // 8, 20) or np.any((scene < 0) | (scene > 7)):
        raise ValueError("Expected a 20×11 illustrated tile palette map")
    attrs = np.zeros((18, 20), int)
    attrs[ART_TOP // 8:ART_BOTTOM // 8] = scene
    ui = {slot: list(map(int, words([list(bytes.fromhex(ink)) for ink in inks]))) for slot, inks in UI.items()}
    for y in range(ART_BOTTOM, HEIGHT, 8):
        for x in range(0, WIDTH, 8):
            inks = set(rest[y:y + 8, x:x + 8].flat)
            attrs[y // 8, x // 8] = next(slot for slot in (7, 6, 0) if inks <= set(ui[slot]))
    slot = np.repeat(np.repeat(attrs, 8, axis=0), 8, axis=1)
    # Each hardware quartet may live for two scanlines. Four become available at a time.
    registers = np.arange(8)
    groups = np.empty_like(slot)
    for y in range(HEIGHT):
        groups[y] = registers[slot[y]] if ART_TOP <= y < ART_BOTTOM else 600 + slot[y]
        start = y % 2 * 4
        registers[start:start + 4] = np.arange(8 + y * 4, 12 + y * 4)
    return attrs, slot, groups, {600 + i: v for i, v in ui.items()}


def pens_for_tiles(rest, stroke, plate, visible, slot, groups, palettes):
    poses = [np.zeros(rest.shape, np.uint8) for _ in range(2)]
    needs = np.full((HEIGHT, 32), -1, int)
    for group in np.unique(groups):
        region = groups == group
        exposed = region & visible
        if group not in palettes:
            inks = sorted(set(rest[exposed]) | set(stroke[exposed]))
            if len(inks) > 4:
                raise ValueError(f"More than four visible inks in background group {group}")
            under = sorted(set(plate[region]) - set(inks))
            palettes[group] = (inks + under + [0] * 4)[:4]
        colors = palettes[group]
        for frame, image in zip(poses, (rest, stroke)):
            # Hidden pixels can use an available background pen. Visible pixels must match exactly.
            source = np.where(visible, image, plate)[region]
            frame[region] = [colors.index(v) if v in colors else 0 for v in source]
            if np.any(np.asarray(colors)[frame[exposed]] != image[exposed]):
                raise ValueError(f"Unrepresentable ink in background group {group}")
            y, x = np.where(exposed)
            needs[y, slot[y, x] * 4 + frame[y, x]] = image[y, x]
    # The saved number can turn any score cell into foreground or background.
    needs[136:, 28] = palettes[607][0]
    needs[136:, 31] = palettes[607][3]
    return poses, needs


def palette_program(needs):
    # A pen may change on any HBlank after its last use and before its next use.
    # Pick an uncrowded line in that interval. Adjacent words share a port index write.
    seed = []
    jobs = []
    for pen, column in enumerate(needs.T):
        used = np.flatnonzero(column >= 0)
        seed.append(int(column[used[0]]) if len(used) else 0)
        for before, after in zip(used, used[1:]):
            if column[before] != column[after]:
                jobs.append((int(before), int(after), pen, int(column[after])))
    rows = defaultdict(dict)

    def cycles(changes):
        return 6 * len(changes) + 5 * sum(k - 1 not in changes for k in changes)

    for lo, hi, pen, value in sorted(jobs, key=lambda j: j[1] - j[0]):
        # The first part of the stationary header also gives the game time to update OAM and audio.
        y = min(range(max(lo, 24), hi), key=lambda i: (cycles({**rows[i], pen: value}), -i))
        rows[y][pen] = value
    return seed, {y: v for y, v in sorted(rows.items()) if v}


def emit_raster(out, rows, objects):
    out.write("/* Generated HBlank palette writes from the layered native title. */\n")
    for y, changes in rows.items():
        # A literal store takes three double-speed M-cycles. The entire burst fits in
        # HBlank plus the following OAM search, when CGB palette RAM is also accessible.
        runs = sum(pen - 1 not in changes for pen in changes)
        # At SCX=0 with the window off, HBlank plus mode 2 offer 284 dots before OBJ fetches.
        # Budget eleven dots per possible OBJ and 32 dots for polling and return.
        dots = 2 * (6 * len(changes) + 5 * runs)
        if dots + 32 > 284 - 11 * objects[y]:
            raise ValueError(f"Rooftop palette burst exceeds the LCD budget on line {y}")
        out.write(f"        ld a,#{y}\n        call 00020$\n")
        for pen, word in sorted(changes.items()):
            if pen - 1 not in changes:
                out.write(f"        ld a,#{128 + 2 * pen}\n        ldh (0x68),a\n")
            out.write(f"        ld (hl),#{word & 255}\n        ld (hl),#{word >> 8}\n")


def build_title(src, font):
    layers, artwork = read_layers()
    plate = words(layers["Title and figure"])
    covered, objects, obj_tiles, colors = obj_data(layers)
    stroke = artwork.copy()
    hand = Image.open(ART / "strum-hand.png").convert("RGBA")
    stroke.paste(hand, (HAND_X, HAND_Y), hand.getchannel("A"))
    if np.any(np.asarray(artwork) & 7) or np.any(np.asarray(stroke) & 7):
        raise ValueError("Author the title in native RGB555 (multiples of eight)")
    if np.any(np.asarray(stroke)[covered] != np.asarray(artwork)[covered]):
        raise ValueError("The strum would be hidden by a foreground object")
    rest = words(artwork)
    attrs, slot, groups, palettes = tile_groups(rest)
    poses, needs = pens_for_tiles(rest, words(stroke), plate, ~covered, slot, groups, palettes)
    seed, rows = palette_program(needs)
    tiles = {bytes(pack(glyph)): i for i, glyph in enumerate(font[:11])}
    with (src / "title_data.h").open("w") as out:
        out.write("/* Generated from art/rooftop/title.ora by tools/build_panels.py. */\n")
        for name, pose in zip(("title", "strum"), poses):
            ids, flags = [], []
            for y in range(0, HEIGHT, 8):
                for x in range(0, WIDTH, 8):
                    tile = bytes(pack(Image.fromarray(pose[y:y + 8, x:x + 8])))
                    number = tiles.setdefault(tile, len(tiles))
                    ids.append(number % 160)
                    flags.append(int(attrs[y // 8, x // 8]) | (8 if number >= 160 else 0))
            carray(out, "uint8_t", name + "_map", ids)
            carray(out, "uint8_t", name + "_attrs", flags)
        if len(tiles) > 320:
            raise ValueError("Background tile budget exceeded")
        carray(out, "uint8_t", "title_tiles", b"".join(tiles))
        carray(out, "uint16_t", "title_colors", seed)
        carray(out, "uint16_t", "title_obj_colors", colors)
        carray(out, "uint8_t", "title_objects", objects)
        carray(out, "uint8_t", "title_obj_tiles", obj_tiles)
        out.write(f"#define TITLE_OBJ_FIRST {OBJ_FIRST}u\n#define TITLE_PIECES {len(objects) // 3}u\n")
        out.write(f"const struct Panel title_panel = {{{len(tiles)}, title_tiles, title_map, title_attrs, title_colors}};\n")
    with (src / "title_raster.inc").open("w") as out:
        emit_raster(out, rows, scanline_objects(objects))
    artwork.save(ART / "title.png", optimize=True)
    stroke.save(ART / "title-strum.png", optimize=True)
    player = ART.parents[2] / "preview/player"
    if player.is_dir():
        artwork.save(player / "title.png", optimize=True)

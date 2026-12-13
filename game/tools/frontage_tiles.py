"""Pack independent, transparent-by-cell roadside passes for the CGB map."""
from functools import lru_cache

from PIL import Image

from landmarks import FRONTAGES, PASS_LENGTH, draw_landmark
from road_geometry import FOCAL, HEIGHT, HORIZON, SRC, bank_file, tile
from road_surface import paint_surface

FIRST_BANK = 140
END_BANK = 188  # Independent hazard graphics start here.
DIRECTORY = 64
TILE_LIMIT = 32
STEP = 1


@lru_cache(None)
def earth_bank():
    """Preserve the fixed shadow at the foot of the trees through a roof tile."""
    floor, _ = paint_surface("straight", 0., 0., 1., 0., HORIZON, FOCAL, HEIGHT)
    # The frontage palette shares soil and shadow with the ground.
    return floor.crop((0, 0, 160, 8)).point([0] + [1]*255)


def patch(kind, age, sky):
    """Each record has a count, map offsets, then aligned 2bpp patterns."""
    layer = Image.new("P", (160, 144))
    draw_landmark(layer, kind, age)
    offsets = []
    patterns = bytearray()
    # Bank 0, tiles 96..127. Below the skyline the first two tones
    # are the earth bank. The game gives hazards and turn cues priority.
    left,top,right,bottom = layer.getbbox() or (0,0,0,0)
    if bottom and (top<40 or bottom>96):
        raise ValueError(f"Lot {kind} at {age} leaves the scenery strip")
    for y in range(top//8*8, bottom, 8):
        for x in range(left//8*8, right, 8):
            box = x,y,x+8,y+8
            chip = layer.crop(box)
            if not chip.getbbox():
                continue
            if y < 56:
                base = sky.crop(box)
            elif y == 56:
                base = earth_bank().crop((x, 0, x+8, 8))
            else:
                base = Image.new("P", (8, 8), 1)
            base.paste(chip, (0,0), chip.point([0]+[255]*255, "L"))
            patterns.extend(tile(base,0,0))
            offsets.append(y//8*32+x//8)
    if len(offsets)>TILE_LIMIT:
        raise ValueError(f"Lot {kind} at {age} needs {len(offsets)} patterns")
    return offsets, bytes(patterns)


def record(kind, age, vistas):
    """Share one cell list across all streets. Each district needs one DMA."""
    variants = {}
    starts = bytearray()
    for sky in vistas:
        cells, pixels = patch(kind, age, sky)
        if not starts:
            offsets = cells
        assert cells == offsets
        starts.append(variants.setdefault(pixels, len(variants)*len(cells)))
    cells = b"".join(n.to_bytes(2,"little") for n in offsets)
    size = (1 + len(starts) + len(cells) + 15) & ~15
    # Offsets are relative to the start of this record, in 16-byte tiles.
    return (bytes([len(offsets)]) + bytes(size//16 + i for i in starts)
            + cells).ljust(size, b"\0") + b"".join(variants)


def pack_frontages(vistas, road_end):
    if road_end >= FIRST_BANK or len(vistas) != 8:
        raise ValueError("Expected eight districts and separate road banks")
    # The renderer selects the bank by pose. Inside each bank, the low
    # six pose bits index 16-bit pointers to variable-length records.
    banks = []
    index = []
    records = {}
    for kind in range(1, len(FRONTAGES)):
        for age in range(0, PASS_LENGTH, STEP):
            data = record(kind, age, vistas)
            slot = 2 * (len(index) % DIRECTORY)
            # Consecutive distance samples sometimes quantize to exactly
            # the same ink and position. Share the bytes when the directory
            # slot is vacant. No extra bank swap or decompression in VBlank.
            for bank, pointer in records.get(data, ()):
                slot_addr = banks[bank][slot:slot+2]
                if not any(slot_addr) or slot_addr == pointer:
                    banks[bank][slot:slot+2] = pointer
                    index.append(FIRST_BANK+bank)
                    break
            else:
                bank = None
            if bank is not None:
                continue
            # Fill the gaps left by large near poses with smaller
            # silhouettes, respecting each bank's fixed directory slots.
            for bank, blob in enumerate(banks):
                if len(blob)+len(data)<=16384 and not any(blob[slot:slot+2]):
                    break
            else:
                bank = len(banks)
                blob = bytearray(2*DIRECTORY)
                banks.append(blob)
            pointer = (0x4000+len(blob)).to_bytes(2,"little")
            records.setdefault(data, []).append((bank, pointer))
            blob[slot:slot+2] = pointer
            blob.extend(data)
            index.append(FIRST_BANK+bank)
    if FIRST_BANK+len(banks)>END_BANK:
        raise ValueError("Roadside poses overlap the hazard banks")
    for bank, blob in enumerate(banks, FIRST_BANK):
        bank_file(f"frontage_{bank}", blob, bank)
    for bank in range(FIRST_BANK+len(banks), END_BANK):
        path = SRC/f"frontage_{bank}.c"
        if path.exists() and path.read_text().startswith(f"#pragma bank {bank}\n#include <gb/gb.h>\nBANKREF(frontage_{bank})"):
            path.unlink()
    with (SRC/"frontages.h").open("w") as out:
        out.write("/* Generated by tools/frontage_tiles.py. */\n")
        out.write(f"#define FRONTAGE_MASK {DIRECTORY-1}u\n")
        out.write(f"#define FRONTAGE_STEP {STEP}u\n#define FRONTAGE_TICKS {PASS_LENGTH}u\n")
        warm = [0] + [int(lot.subject in ("school","ranch","house","warm_trailer")) for lot in FRONTAGES[1:]]
        out.write("static const uint8_t warm_lots[] = {"+",".join(map(str,warm))+"};\n")
        out.write("static const uint8_t frontage_banks[] = {\n")
        for i in range(0,len(index),24):
            out.write("    "+",".join(map(str,index[i:i+24]))+",\n")
        out.write("};\n")

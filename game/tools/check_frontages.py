"""Compare every linked lot with its native artwork on every district and road phase."""
import argparse
import re
from pathlib import Path

import numpy as np
from PIL import Image

from frontage_tiles import DIRECTORY, FIRST_BANK, END_BANK, STEP, TILE_LIMIT
from landmarks import FRONTAGES, PASS_LENGTH, draw_landmark
from road_geometry import FOCAL, HEIGHT, HORIZON, ROAD_REPEAT, SKY, SRC, road_frame
from road_surface import paint_surface


def unpack(binary):
    bits = np.unpackbits(np.frombuffer(binary, dtype=np.uint8)).reshape(-1, 8, 2, 8)
    return bits[:,:,0] + 2 * bits[:,:,1]


def check_horizon(rom):
    """Decode all 16 turn strips, both flip flags, both banks and both sky palettes."""
    def linked(name):
        src = (SRC / f"{name}.c").read_text().split("[] = {")[1].split("}")[0]
        raw = bytes(map(int, re.findall(r"\d+", src)))
        assert raw in rom, f"Unlinked {name}"
        return rom[rom.index(raw):rom.index(raw)+len(raw)]

    atlas = unpack(linked("fh_panorama"))
    maps = np.frombuffer(linked("fh_sky_routes"), dtype=np.uint8).reshape(8,2,2,7,40)
    with Image.open(SKY) as sky:
        assert sky.mode == "P" and sky.size == (160,320)
        source = np.asarray(sky).reshape(8,40,160)-1
    for district, routes in enumerate(maps):
        for direction, (ids, flags) in enumerate(routes):
            other = (district + (1 if direction else -1)) % 8
            pair = (district, other) if direction else (other, district)
            view = np.empty((40,320), dtype=np.uint8)
            for y in range(2,7):
                for x in range(40):
                    attr = int(flags[y,x])
                    n = int(ids[y,x])-16
                    assert 0 <= n < (94 if attr&8 else 56)
                    tile = atlas[n+56 if attr&8 else n]
                    if attr&32:
                        tile = tile[:,::-1]
                    if attr&64:
                        tile = tile[::-1]
                    view[y*8-16:y*8-8, x*8:x*8+8] = tile + 4*(attr&7)
            assert np.array_equal(view, np.hstack([source[i] for i in pair])), pair
    return source[:,24:] & 3


def check(rom):
    skies = check_horizon(rom)
    _, zones = paint_surface("straight", 0., 0., 1., 0., HORIZON, FOCAL, HEIGHT)
    ground = np.stack([np.asarray(road_frame("straight", p)[0])[:40] for p in range(ROAD_REPEAT)])
    # A transparent corner must match ALL rolling phases, even the occasional
    # single-pixel cap on a distant reflector. A sentinel marks any variation.
    soil = np.where((ground == ground[0]).all(axis=0), ground[0], 255)
    header = (SRC / "frontages.h").read_text()
    table = header.split("frontage_banks[] = {")[1].split("}")[0]
    banks = bytes(map(int, re.findall(r"\d+", table)))
    per_lot = PASS_LENGTH // STEP
    assert len(banks) == (len(FRONTAGES)-1)*per_lot and banks in rom
    for pose, bank in enumerate(banks):
        assert FIRST_BANK <= bank < END_BANK
        page = rom[bank*16384:(bank+1)*16384]
        slot = 2*(pose % DIRECTORY)
        start = int.from_bytes(page[slot:slot+2], "little") - 0x4000
        assert 2*DIRECTORY <= start < len(page) and start % 16 == 0
        data = page[start:]
        kind, frame = divmod(pose, per_lot)
        where = kind+1, frame*STEP
        layer = Image.new("P", (160, 144))
        draw_landmark(layer, *where)
        art = np.asarray(layer)
        rows, cols = np.nonzero(art.reshape(18,8,20,8).any(axis=(1,3)))
        count = data[0]
        assert len(rows) == count <= TILE_LIMIT, where
        offsets = np.frombuffer(data, '<u2', count=count, offset=9)
        assert np.array_equal(rows*32+cols, offsets), where
        if not count:
            continue
        # Check actual CGB bitplanes independently of the frontage packer.
        strips = []
        for district in range(8):
            strip = data[1+district]*16
            assert strip >= 9+2*count, where
            strips.append(unpack(data[strip:strip+16*count]))
        expected = np.empty((8, count, 8, 8), dtype=np.uint8)
        for i,(row,col) in enumerate(zip(rows,cols)):
            y, x = int(row)*8, int(col)*8
            cel = art[y:y+8,x:x+8]
            assert 40 <= y < 96, where
            if y < 56:
                base = skies[:,y-40:y-32,x:x+8]
            else:
                assert 0 not in zones.crop((x,y-56,x+8,y-48)).tobytes(), where
                base = soil[y-56:y-48,x:x+8]
            expected[:,i] = np.where(cel, cel&3, base)
        assert np.array_equal(expected, np.stack(strips)), where
    print(f"Matched all 16 turn strips, {len(banks)} poses, 8 skies and {ROAD_REPEAT} moving verges")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom.read_bytes())

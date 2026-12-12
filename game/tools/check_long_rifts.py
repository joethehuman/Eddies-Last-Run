"""Independently decode the linked long cuts against the uncovered native street."""
import argparse
from pathlib import Path
import struct

import numpy as np

from check_road_patches import rgb555
from long_rifts import (BASE, LIMIT, SPILL, FIRST, LAST, LENGTH, DISTANCES, SHAPES,
                        VOID, WALL, LAVA, ROAD_REPEAT, cut, floor_image, nearest)
from obstacle_tiles import MIXED_SLOTS
from road_geometry import GROUND, VERGE


def colors(image):
    rgb = np.asarray(image, dtype='<u2') >> 3
    return rgb[:, :, 0] | rgb[:, :, 1] << 5 | rgb[:, :, 2] << 10


def decode(record, count, floor):
    pairs = np.unpackbits(np.frombuffer(record, 'u1', count=count * 16)).reshape(count, 8, 2, 8)
    tiles = pairs[:, :, 0] | pairs[:, :, 1] << 1
    palette = np.zeros((8, 4), dtype='<u2')
    palette[4:6] = rgb555((*GROUND, *VERGE)).reshape(2, 4)
    inks = np.frombuffer(record, '<u2', 20, count * 16)
    palette[list(MIXED_SLOTS)] = inks[:16].reshape(4, 4)
    header = count * 16 + 40
    pieces = record[header]
    assert pieces <= 23 and BASE + 2 * pieces <= 128
    pos = header + 1 + 2 * pieces
    seen = set()
    out = floor.copy()
    while record[pos] != 255:
        r, x, n = record[pos:pos+3]
        assert r < 11 and n and x + n <= 20
        pos += 3
        for c in range(x, x+n):
            tile, attr = record[pos:pos+2]
            pos += 2
            if attr & 8:
                assert 110 <= tile < 110 + SPILL
                index = LIMIT - BASE + tile - 110
            else:
                index = ((tile - 128) % 256) - BASE
                assert index < LIMIT - BASE
            assert 2 * pieces <= index < count and attr & ~104 in (*MIXED_SLOTS, 4, 5)
            assert (r, c) not in seen
            seen.add((r, c))
            block = tiles[index]
            if attr & 32:
                block = block[:, ::-1]
            if attr & 64:
                block = block[::-1, :]
            out[r*8:r*8+8, c*8:c*8+8] = palette[attr & 7, block]
    rows = np.zeros(144, dtype=int)
    for i in reversed(range(pieces)):
        x, y = record[header+1+2*i:header+3+2*i]
        block = tiles[2*i:2*i+2].reshape(16, 8)
        dy, dx = np.nonzero(block)
        assert x >= 8 and x <= 160 and y-72+dy.min() >= 0 and y-72+dy.max() < 88
        rows[y-16:y] += 1
        out[y-72+dy, x-8+dx] = inks[16+block[dy, dx]]
    assert rows.max() <= 4
    return out


def check(rom):
    poses = bytes(nearest(d) for d in range(FIRST, LAST-1, -1))
    assert rom.count(poses) == 1 and 0x4000 <= rom.index(poses) < 0x8000
    pos = rom.index(poses) + len(poses)
    lips = bytearray()
    total = pixels = 0
    rift = rgb555(((0, 0, 0), VOID, WALL, LAVA))
    for shape in SHAPES:
        for d in DISTANCES:
            address, bank, count = struct.unpack_from('<HBB', rom, pos)
            pos += 4
            assert 0x4000 <= address < 0x8000 and not address % 16
            assert 0 < count <= LIMIT + SPILL - BASE and 0 < bank < 256
            start = (bank-1)*16384 + address
            record = memoryview(rom)[start:(bank+1)*16384]
            # Compare to the original inks, not to the packer's approximation.
            floor = colors(floor_image((-d) % ROAD_REPEAT))
            mask = np.asarray(cut(shape, d))
            expected = np.where(mask, rift[mask], floor)
            actual = decode(record, count, floor)
            assert np.array_equal(expected, actual), (shape, d, np.sum(actual != expected))
            if shape in (3, 2, 1) and d in (LENGTH, LENGTH-2):
                for x in range(30, 130):
                    column = np.flatnonzero(mask[:, x])
                    lips.append((144 if column[-1]==87 else 56 + int(column[-1])) if column.size else 128)
            total += 1
            pixels += expected.size
    assert pos+len(lips) <= 0x8000 and rom[pos:pos+len(lips)] == lips
    print(f'{total} linked long cuts, {pixels} RGB555 samples and {len(lips)} clipping coordinates match')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    check(parser.parse_args().rom.read_bytes())

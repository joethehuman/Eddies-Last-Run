"""Independently decode the linked long cuts against the uncovered native street."""
import argparse
from pathlib import Path
import struct

import numpy as np

from check_road_patches import rgb555
from long_rifts import (BASE, LIMIT, SPILL, FIRST, LAST, LENGTH, DISTANCES, SHAPES,
                        VOID, WALL, LAVA, ROAD_REPEAT, cut, floor_image, nearest, phases)
from obstacle_tiles import MIXED_SLOTS
from road_geometry import GROUND, VERGE


def colors(image):
    rgb = np.asarray(image, dtype='<u2') >> 3
    return rgb[:, :, 0] | rgb[:, :, 1] << 5 | rgb[:, :, 2] << 10


def decode(record, count, floor, phase, bank, address, distance):
    header = count * 16 + 40
    pieces = record[header]
    cursor = header + 1 + 2*pieces
    width = record[cursor]
    delta = record[cursor + 1 + phase]
    assert width < 16 and delta <= address//16
    assert not delta or (width and delta % width == 0)
    data = bytearray(record[:count * 16])
    if delta:
        pos = address - 16*delta
        data[:16*width] = bank[pos:pos + 16*width]
    pairs = np.unpackbits(np.frombuffer(data, 'u1')).reshape(count, 8, 2, 8)
    tiles = pairs[:, :, 0] | pairs[:, :, 1] << 1
    palette = np.zeros((8, 4), dtype='<u2')
    palette[4:6] = rgb555((*GROUND, *VERGE)).reshape(2, 4)
    inks = np.frombuffer(record, '<u2', 20, count * 16)
    palette[list(MIXED_SLOTS)] = inks[:16].reshape(4, 4)
    obj = width + (width%2 if pieces else 0)
    assert pieces <= 23 and BASE + obj + 2 * pieces <= 128
    pos = cursor + 1 + ROAD_REPEAT
    seen = set()
    out = floor.copy()
    while record[pos] != 255:
        n, at = struct.unpack_from("<BH", record, pos)
        r, x = divmod(at, 32)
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
            assert 0 <= index < count and (index < width or index >= obj + 2*pieces)
            assert attr & ~104 in (*MIXED_SLOTS, 4, 5)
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
        block = tiles[obj+2*i:obj+2*i+2].reshape(16, 8)
        dy, dx = np.nonzero(block)
        assert x >= 8 and x <= 160 and y-72+dy.min() >= 0 and y-72+dy.max() < 88
        rows[y-16:y] += 1
        out[y-72+dy, x-8+dx] = inks[16+block[dy, dx]]
    assert rows.max() <= 4
    if 70 <= distance <= 148:
        assert rows[101:121].max() <= 2
        assert rows[123:128].max() <= 3 and rows[128:135].max() <= 2
    return out


def check(rom):
    poses = bytes(nearest(d) for d in range(FIRST, LAST-1, -1))
    assert rom.count(poses) == 1 and 0x4000 <= rom.index(poses) < 0x8000
    pos = rom.index(poses) + len(poses)
    lips = bytearray()
    total = pixels = variants = 0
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
            mask = np.asarray(cut(shape, d))
            page = memoryview(rom)[bank*16384:(bank+1)*16384]
            for phase in phases(d):
                floor = colors(floor_image(phase))
                expected = np.where(mask, rift[mask], floor)
                actual = decode(record, count, floor, phase, page, address-0x4000, d)
                assert np.array_equal(expected, actual), (shape, d, phase, np.sum(actual != expected))
                variants += 1
                pixels += expected.size
            if shape in (3, 2, 1) and d in (LENGTH, LENGTH-2):
                for x in range(30, 130):
                    column = np.flatnonzero(mask[:, x])
                    lips.append((144 if column[-1]==87 else 56 + int(column[-1])) if column.size else 128)
            total += 1
    assert pos+len(lips) <= 0x8000 and rom[pos:pos+len(lips)] == lips
    print(f'{total} linked long cuts, {variants} phases, {pixels} RGB555 samples and {len(lips)} clipping coordinates match')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    check(parser.parse_args().rom.read_bytes())

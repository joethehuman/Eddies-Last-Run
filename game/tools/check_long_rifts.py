"""Decode the linked long rifts, including reflected maps and clipped falls."""
import argparse
from pathlib import Path
import struct

import numpy as np
from long_rifts import (BASE, LIMIT, FIRST, LAST, LENGTH, DISTANCES, SHAPES,
                        PALETTES, paint, nearest)


def colors(image):
    rgb = np.asarray(image, dtype='<u2') >> 3
    return rgb[:, :, 0] | rgb[:, :, 1] << 5 | rgb[:, :, 2] << 10


def decode(record, count, reflected, palette):
    bits = np.unpackbits(np.frombuffer(record, 'u1', count=count * 16))
    pairs = bits.reshape(count, 8, 2, 8)
    tiles = pairs[:, :, 0] | pairs[:, :, 1] << 1
    start = count * 16 + 1
    forward = record[start-1]
    if reflected:
        start += forward
    out = {}
    pos = start
    while record[pos] != 255:
        r, x, n = record[pos:pos+3]
        assert r < 11 and n and x + n <= 20
        pos += 3
        for c in range(x, x+n):
            tile, attr = record[pos:pos+2]
            pos += 2
            index = ((tile - 128) % 256) - BASE
            assert 0 <= index < count and (attr & ~96) in PALETTES
            assert (r, c) not in out
            block = tiles[index]
            if attr & 32:
                block = block[:, ::-1]
            if attr & 64:
                block = block[::-1, :]
            out[r, c] = palette[attr & 7, block]
    assert reflected or pos + 1 - start == forward
    return out


def check(rom):
    # These four consecutive arrays occupy bank 1. Check the directory and
    # pointers in the actual image, including those sharing a bank with a vine.
    poses = bytes(nearest(d) for d in range(FIRST, LAST-1, -1))
    assert rom.count(poses) == 1 and 0x4000 <= rom.index(poses) < 0x8000
    pos = rom.index(poses) + len(poses)
    palette = np.zeros((8, 4), dtype='<u2')
    for slot, inks in PALETTES.items():
        palette[slot] = np.frombuffer(rom, '<u2', 4, pos)
        assert list(palette[slot]) == [(r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
                                       for r, g, b in inks]
        pos += 8
    lips = bytearray()
    total = 0
    for shape in SHAPES:
        for d in DISTANCES:
            address, bank, count = struct.unpack_from('<HBB', rom, pos)
            pos += 4
            assert 0x4000 <= address < 0x8000 and not address % 16
            assert 0 < count <= LIMIT-BASE and 0 < bank < 256
            start = (bank-1)*16384 + address
            record = memoryview(rom)[start:(bank+1)*16384]
            image, cells, mask = paint(shape, d)
            expected = colors(image)
            if d in (LENGTH, LENGTH-2):
                for x in range(30, 130):
                    column = np.flatnonzero(np.asarray(mask)[:, x])
                    lips.append((144 if column[-1]==87 else 56 + int(column[-1])) if column.size else 128)
            for flip in ([False] if shape==2 else [False, True]):
                result = decode(record, count, flip, palette)
                assert len(result) == len(cells)
                for r, c in cells:
                    tile = expected[r*8:r*8+8, c*8:c*8+8]
                    actual = result[r, 19-c if flip else c]
                    assert np.array_equal(actual, tile[:, ::-1] if flip else tile), (shape,d,r,c)
                total += 1
    assert pos+len(lips) <= 0x8000 and rom[pos:pos+len(lips)] == lips
    print(f'{total} linked long-rift maps and {len(lips)} clipping coordinates match')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    check(parser.parse_args().rom.read_bytes())

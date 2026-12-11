"""Read the linked ROM and compare every sparse approach with its native artwork."""
import argparse
import re
from pathlib import Path

import numpy as np

from obstacle_art import hazard_mask, sheet
from obstacle_tiles import MIXED_SLOTS, screen_rows, tile_rows
from road_geometry import GROUND, VERGE, ROAD_REPEAT, SRC, road_frame
from road_patches import BASE, FIRST_DISTANCE, INDEX_SIZE, LIMIT, distances


def rgb555(colors):
    return np.array([(r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
                     for r, g, b in colors], dtype=np.uint16)


def decode(record, floor):
    # Read the same header, map offsets and 2bpp bitplanes as the cartridge.
    palette = np.zeros((8, 4), dtype=np.uint16)
    palette[4:6] = rgb555((*GROUND, *VERGE)).reshape(2, 4)
    colors = np.frombuffer(record, '<u2', count=20)
    palette[list(MIXED_SLOTS)] = colors[:16].reshape(4, 4)
    pieces = record[40]
    header = 41 + 2 * pieces
    cells, start = record[header:header + 2]
    count = pieces * 2 + cells
    assert pieces <= 23 and 0 < count <= LIMIT - BASE
    assert header + 2 + cells * 2 <= start and start % 16 == 0
    planes = np.unpackbits(np.frombuffer(record, 'u1', count=count * 16, offset=start))
    planes = planes.reshape(count, 8, 2, 8)
    pixels = planes[:, :, 0] + 2 * planes[:, :, 1]
    result = floor.copy()
    for i in range(cells):
        pos = header + 2 + i * 2
        offset, slot = record[pos:pos + 2]
        y, x = divmod(offset, 32)
        assert y < 5 and x < 20 and slot in (*MIXED_SLOTS, 4, 5)
        result[y * 20 + x] = palette[slot, pixels[pieces * 2 + i].ravel()]
    image = screen_rows(result)
    for i in reversed(range(pieces)):
        x, y = record[41 + i * 2:43 + i * 2]
        sprite = pixels[i * 2:i * 2 + 2].reshape(16, 8)
        dy, dx = np.nonzero(sprite)
        image[y - 72 + dy, x - 8 + dx] = colors[16 + sprite[dy, dx]]
    return image


def approaches():
    for lanes in ((7,), (3, 6)):
        for length in (1, 2, 3):
            for lane in lanes:
                yield 'rift', lane, length
    yield 'vine', 7, 1
    for lane in (7, 3, 6):
        yield 'creeper', lane, 1


def check(rom):
    raw = (SRC / 'road_patches.h').read_text()
    index = bytes(int(n) for pair in re.findall(r'\{(\d+),(\d+)\}', raw) for n in pair)
    assert index and rom.count(index) == 1, "Missing or stale linked patch index"
    frames = (SRC / 'road_frames.h').read_text()
    first = int(re.search(r'#define ROAD_RIFT (\d+)', frames)[1])
    sizes = [int(n) for n in re.findall(r'forest_road_\d+\+\d+, (\d+)\}', frames)]
    floors = []
    palette = rgb555((*GROUND, *VERGE)).reshape(2, 4)
    for phase in range(ROAD_REPEAT):
        image, attrs = road_frame("straight", phase)
        floors.append(palette[np.array(attrs)[:, None] - 4, tile_rows(image)])
    pose = checked = 0
    for kind, lane, length in approaches():
        dyes = rgb555(((0, 0, 0), *sheet(kind)[1]))
        for distance in distances(lane):
            bank, slot = index[2 * pose:2 * pose + 2]
            assert bool(bank) == (sizes[first + pose] == 0) == (distance >= FIRST_DISTANCE)
            pose += 1
            if not bank:
                continue
            data = memoryview(rom)[bank * 16384:(bank + 1) * 16384]
            mask = np.asarray(hazard_mask(kind, distance, lane, length))
            for phase, floor in enumerate(floors):
                pos = 2 * (slot * ROAD_REPEAT + phase)
                offset = int.from_bytes(data[pos:pos + 2], 'little') - 0x4000
                assert INDEX_SIZE <= offset < len(data) and offset % 16 == 0
                expected = np.where(mask, dyes[mask], screen_rows(floor))
                if not np.array_equal(decode(data[offset:], floor), expected):
                    raise ValueError((kind, lane, length, distance, phase, bank, slot))
                checked += 1
    assert pose * 2 == len(index) and checked
    print(f"Matched {checked} hazard and pavement combinations across {ROAD_REPEAT} phases")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom.read_bytes())

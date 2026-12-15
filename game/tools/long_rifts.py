"""Project long, broken sections of road onto the existing straightaway.

The gameplay mask and native artwork share the same road plane. Short gaps
retain their hand-drawn silhouettes. These long cuts use the rift inks from
the indexed master, with a continuous glowing seam along the dry side.
"""
from functools import lru_cache
from math import floor
import re
from itertools import groupby

import numpy as np
from PIL import Image

from obstacle_art import sheet
from obstacle_tiles import MIXED_SLOTS, draw_hazard, tile_rows
from road_geometry import (
    SRC, HORIZON, FOCAL, HEIGHT, WORLD_PER_DISTANCE, FOOT_Z,
    ROAD_REPEAT, GROUND, VERGE, bank_file, mirrored_tiles, road_frame, tile,
)

LENGTH = 132
# Distances are to the far lip, in travel order. Move both lips on the
# same projection as the cassettes, down to 2-unit steps near the feet.
DISTANCES = tuple(LENGTH+n for n in (164,138,118,102,88,76,66,58,52,46,40,36,32,28,24,20,17,14,11,8,6,4,2,0,-2,-4)) + (
    122,116,110,104,98,92,86,80,74,68,62,56,50,44,40,36,32,28,24,20,17,14,11,8,6,4,2,0,-2,
)
SHAPES = (3,2,1,6,4)
VOID, WALL, LAVA, _ = sheet("rift")[1]

def project(d):
    return HORIZON + (HEIGHT * FOCAL) / max(.1, FOOT_Z + d * WORLD_PER_DISTANCE)


@lru_cache(None)
def floor_image(phase):
    plane, attrs = road_frame("straight", phase)
    picture = Image.new("RGB", plane.size)
    for i, attr in enumerate(attrs):
        x,y = i%20*8, i//20*8
        inks = GROUND if attr == 4 else VERGE
        for j in range(y,y+8):
            for k in range(x,x+8):
                picture.putpixel((k,j),inks[plane.getpixel((k,j))])
    return picture


def triangle(t):
    return abs(t - floor(t) - .5) * 4 - 1


def cut(shape, distance):
    """Zero is solid road. At row 127 a divider is 17 pixels from center."""
    # Reflect just the fracture. Curb reflectors, gravel and lane dashes
    # belong to the current road, never to the opposite shoulder.
    if shape & 4:
        return cut(3 if shape == 6 else 1, distance).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    m = Image.new("L", (160,88))
    p = m.load()
    far = project(distance)
    near = project(distance-LENGTH)
    for row in range(88):
        y = row + 56.5
        v = y-HORIZON
        scale = v/75.
        # A continuous swept path. The rock faces undulate as the same
        # fracture travels down the screen. Keep the center of each lane dry
        # or missing along its whole length.
        travel = distance - (HEIGHT*FOCAL/v-FOOT_Z)/WORLD_PER_DISTANCE
        ridge = triangle(travel/23) + .65*triangle((travel+1)/9)
        other = triangle((travel-3)/16) + .65*triangle((travel+4)/7)
        left = (-17 if shape==2 else -58)*scale + 80
        right = (-17 if shape==1 else 17)*scale + 80
        # Each boot boundary converges on its exact lane at row 127.
        spread = min(1.,abs(127.5-y)/6.)
        for x in range(max(0,int(left)-5),min(160,int(right)+5)):
            xx = (x+.5-80)/scale
            tip = triangle(xx/19)+.63*triangle((xx+4)/8)
            end = triangle((xx+7)/25)+.54*triangle((xx+5)/7)
            a = x+.5-left - ridge*scale*2.26*spread
            b = right-x-.5 - other*scale*2.1*spread
            c = y-far + tip*scale*2.45*spread+1.
            d = near-y + end*scale*3.25*spread+1.
            edge = min(a,b,c,d)
            if edge<0: continue
            # Leave the continuous exterior curb and reflector tiles alone.
            if v>=13 and x+.5 < 80-v*.83: continue
            wall = min(a*(1.1+ridge*.35),b*(.97-other*.33),c*.69,d*1.9)
            ink = 1
            if wall<max(1.3,scale*7): ink=2
            if edge<max(.88,scale*1.5):
                # Broken highlights along both walls, strongest on the inside.
                ink = 3 if edge==b or edge==d or edge==c or ridge>-.45 else 2
            if scale>.25 and 2.0*scale < edge < 4.6*scale and abs(wall-3.3*scale)<.35 and ridge>.06:
                ink=3
            p[x,row] = ink
    return m


@lru_cache(None)
def surface(phase):
    return road_frame("straight", phase)


@lru_cache(None)
def pavement():
    return np.stack([tile_rows(surface(i)[0]) for i in range(ROAD_REPEAT)])


@lru_cache(None)
def phases(distance):
    # During the approach the asphalt is easing into register, so any
    # phase can occur. Inside 60 units of the near lip the game tracks
    # exact distance, even while the nearest painted lip is unchanged.
    values = [d for d in range(FIRST, LAST-1, -1) if DISTANCES[nearest(d)] == distance]
    if max(values) > LENGTH + 60:
        return tuple(range(ROAD_REPEAT))
    return tuple(-d % ROAD_REPEAT for d in values)


def paint(shape, distance):
    base = -distance % ROAD_REPEAT
    plane, attrs = surface(base)
    mask = cut(shape, distance)
    variants = pavement()[list(phases(distance))]
    # Three tapes sit 82..131 units from the exit. Allow for the road
    # preview and the two-refresh map swap on either end of the line.
    image, slots, touched, pieces, palette = draw_hazard(
        plane, attrs, mask, (VOID, WALL, LAVA), variants, pickup=70<=distance<=148)
    cells = {}
    ramps = {4: GROUND, 5: VERGE}
    ramps.update({slot: palette[i*4:i*4+4] for i, slot in enumerate(MIXED_SLOTS)})
    open_road = tile_rows(mask) == 0
    still = tile_rows(image)
    alternate = {}
    for i in sorted(touched):
        pos = divmod(i, 20)
        cells[pos] = tile(image, pos[1]*8, pos[0]*8), slots[i]
        changes = (variants[:,i] != pavement()[base,i]) & open_road[i]
        if not changes.any():
            continue
        # The projected road uses GROUND in every tile that can have
        # a moving lane dash or asphalt fleck under the glowing rim.
        assert attrs[i] == 4
        rows = np.tile(still[i], (len(variants), 1))
        for j, x in zip(*np.nonzero(changes)):
            rows[j,x] = ramps[slots[i]].index(GROUND[variants[j,i,x]])
        planes = np.stack((rows & 1, rows >> 1), axis=1).reshape(-1,2,8,8)
        alternate[pos] = np.packbits(planes.transpose(0,2,1,3), axis=-1).reshape(-1,16)
    return cells, pieces, palette, mask, alternate


# The most expensive straight uses 82 dynamic patterns. These cells and
# the leading part of the straight must fit on a single hidden page.
BASE = 84
LIMIT = 144
SPILL = 18
FIRST = DISTANCES[0]
LAST = DISTANCES[-1]


def nearest(d):
    return min(range(len(DISTANCES)), key=lambda i:abs(DISTANCES[i]-d))


def span_map(ids):
    """Contiguous runs, including breaks at the jagged bottom of the lip."""
    result = bytearray()
    for _, cells in groupby(enumerate(sorted(ids)), key=lambda t:(t[1][0],t[1][1]-t[0])):
        run = [cell for _,cell in cells]
        row,col = run[0]
        result.append(len(run))
        result.extend((row*32 + col).to_bytes(2, "little"))
        for cell in run:
            result.extend(ids[cell])
    result.append(255)
    return result


def pack(cells, pieces, palette, distance, alternate):
    # Consecutive patterns at the start of the strip are the only ones
    # that move. Each phase selects its version by a backward tile offset.
    # The default, for a stationary lip, is always at offset zero.
    phases_here = phases(distance)
    strips = {phase: b"".join(t[i].tobytes() for t in alternate.values())
              for i,phase in enumerate(phases_here)}
    width = len(alternate)
    assert width < 16
    normal = strips[-distance % ROAD_REPEAT]
    offsets = bytearray(ROAD_REPEAT)
    spans = {normal: 0}
    for phase, strip in strips.items():
        offsets[phase] = spans.setdefault(strip, len(spans)*width)
    variants = b"".join(reversed(list(spans)[1:]))
    bits = bytearray(normal)
    if width & 1 and pieces:
        bits.extend(bytes(16))  # OBJ pairs must start on even tiles.
    bits.extend(b"".join(pair for _, _, pair in pieces))
    assert BASE + len(bits) // 16 <= 128 and len(pieces) <= 23
    patterns = {}
    ids = {pos: (128+BASE+i, cells[pos][1]) for i,pos in enumerate(alternate)}
    for pos, (data, slot) in cells.items():
        if pos in ids:
            continue
        if data not in patterns:
            index = BASE + len(bits) // 16
            assert index < LIMIT + SPILL, index
            entry = (128 + index) & 255 if index < LIMIT else 110 + index - LIMIT
            for reflected, flags in mirrored_tiles(data):
                patterns.setdefault(reflected, (entry, flags | (8 if index >= LIMIT else 0)))
            bits.extend(data)
        idx, flags = patterns[data]
        ids[pos] = (idx, flags | slot)
    record = bytearray(variants + bits)
    for r, g, b in palette:
        record.extend(((r >> 3) | (g >> 3) << 5 | (b >> 3) << 10).to_bytes(2, "little"))
    record.append(len(pieces))
    for x, y, _ in pieces:
        record.extend((x + 8, y + 72))
    record.append(width)
    record.extend(offsets)
    record.extend(span_map(ids))
    return len(bits) // 16, len(variants), record.ljust((len(record) + 15) & ~15, b"\0")


def available():
    # Append to aligned road and distance banks only. Source order places
    # split_* after both of them and the linker resolves the base pointers.
    rooms = {132: 16384}
    for pattern in ("distance_*.c", "forest_road_*.c"):
        for path in sorted(SRC.glob(pattern)):
            text = path.read_text()
            n = int(text.splitlines()[0].split()[-1])
            assert n not in rooms
            assert 5 <= n < 120 or 133 <= n < 140 or 188 <= n < 200 or 202 <= n < 254
            size = len(text.split('{')[1].split('}')[0].split(','))
            assert size % 16 == 0
            rooms[n] = 16384-size
    return rooms


def distribute(records):
    # Put large indivisible strips first. Keep each complete record and
    # its phase directory together so selecting a phase needs no bank call.
    rooms = available()
    data = {}
    poses = [None] * len(records)
    for i in sorted(range(len(records)), key=lambda i: -len(records[i][2])):
        count, start, record = records[i]
        bank = min((n for n in data if len(data[n])+len(record)<=rooms[n]),
                   key=lambda n: rooms[n]-len(data[n]), default=None)
        if bank is None:
            bank = max((n for n in rooms if n not in data), key=rooms.get, default=None)
            if bank is None or len(record) > rooms[bank]:
                raise ValueError(f"No aligned bank can hold the {len(record)}-byte cut at index {i}")
            data[bank] = bytearray()
        poses[i] = bank, len(data[bank])+start, count
        data[bank].extend(record)
    return poses, data


def build():
    assert len(DISTANCES)<=64
    sizes = re.findall(r'forest_road_\d+\+\d+, (\d+)\}', (SRC/'road_frames.h').read_text())
    assert max(map(int,sizes[:36]))<=BASE*16
    records = []
    lips = []
    for shape in SHAPES:
        for d in DISTANCES:
            cells,pieces,palette,mask,alternate = paint(shape,d)
            records.append(pack(cells,pieces,palette,d,alternate))
            # At boot height a four-pixel sole needs at least half support.
            for x in (46,80,114):
                assert bool(mask.getpixel((x,71))) == (0<=d<=LENGTH and bool(shape & (1<<((x-46)//34))))
            if shape in (3,2,1) and d in (LENGTH,LENGTH-2):
                edge = []
                for x in range(30,130):
                    box = mask.crop((x,0,x+1,88)).getbbox()
                    edge.append(128 if not box else (144 if box[3]==88 else 55+box[3]))
                lips.append(edge)
    poses, data = distribute(records)
    for bank,b in data.items():
        bank_file(f"split_{bank}",b,bank)
    for path in SRC.glob('split_*.c'):
        if not path.stem[6:].isdigit(): continue
        n = int(path.stem[6:])
        if n not in data and path.read_text().startswith(f'#pragma bank {n}\n#include <gb/gb.h>\nBANKREF(split_{n})'):
            path.unlink()
    with (SRC/'long_rifts.h').open('w') as out:
        out.write("/* Generated by tools/long_rifts.py. */\n")
        out.write(f'#define SPLIT_POSES {len(DISTANCES)}u\n')
        out.write(f'#if SPLIT_LENGTH != {LENGTH} || SPLIT_BASE != {BASE} || SPLIT_FAR != {FIRST} || SPLIT_LAST != {LAST}\n#error "Rebuild the long rifts"\n#endif\n')
        for bank in data:
            out.write(f"extern const uint8_t split_{bank}[];\n")
        out.write("static const uint8_t split_pose[] = {"+",".join(str(nearest(d)) for d in range(FIRST,LAST-1,-1))+"};\n")
        out.write("static const RoadPatch split_patch[] = {\n")
        for n, offset, count in poses:
            out.write(f"    {{split_{n}+{offset},{n},{count}}},\n")
        out.write("};\nstatic const uint8_t split_lips[][100] = {\n")
        for edge in lips:
            out.write("    {"+",".join(map(str,edge))+"},\n")
        out.write("};\n")
    print(f"{len(poses)} long rift poses, {sum(map(len,data.values()))} bytes, {len(data)} banks")


if __name__ == "__main__":
    build()

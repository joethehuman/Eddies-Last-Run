"""Project long, broken sections of road onto the existing straightaway.

The gameplay mask and native artwork share the same road plane. Short gaps
retain their hand-drawn silhouettes. These long cuts use the rift inks from
the indexed master, with a continuous glowing seam along the dry side.
"""
from functools import lru_cache
from math import floor
import re
from itertools import groupby

from PIL import Image

from obstacle_art import sheet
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
SHAPES = (3,2,1)
VOID, WALL, LAVA, _ = sheet("rift")[1]
ASPHALT, GRAVEL, STRIPE = GROUND[2], VERGE[1], GROUND[3]
PALETTES = {
    2: (ASPHALT, VOID, WALL, LAVA),
    3: (GRAVEL, STRIPE, VOID, LAVA),
    6: (ASPHALT, GRAVEL, VOID, LAVA),
    7: (ASPHALT, STRIPE, VOID, LAVA),
}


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
def choose_palette(colors):
    def cost(ink,slot):
        # Preserve a clear drop and a bright lip even at the horizon.
        return sum((i-j)**2 for i,j in zip(ink,slot)) * (12 if ink in (VOID,LAVA,GRAVEL,STRIPE) else 1)
    def error(p):
        return sum(n*min(cost(k,v) for v in PALETTES[p]) for k,n in colors)
    return min(PALETTES,key=error)


def paint(shape, distance):
    phase = (-distance)%ROAD_REPEAT
    floor = floor_image(phase)
    mask = cut(shape,distance)
    source = floor.copy()
    for i,ink in enumerate((VOID,WALL,LAVA),1):
        source.paste(ink,(0,0,160,88),mask.point(lambda v: 255 if v==i else 0))
    pixels = Image.new("L",floor.size)
    actual = floor.copy()
    cells = {}
    for y in range(0,88,8):
        for x in range(0,160,8):
            box = (x,y,x+8,y+8)
            if not mask.crop(box).getbbox(): continue
            colors = tuple(sorted((c,n) for n,c in source.crop(box).getcolors()))
            p = choose_palette(colors)
            inks = PALETTES[p]
            lut = {c:min(range(4),key=lambda i:sum((a-b)**2 for a,b in zip(c,inks[i]))) for c,_ in colors}
            for yy in range(y,y+8):
                for xx in range(x,x+8):
                    index = lut[source.getpixel((xx,yy))]
                    actual.putpixel((xx,yy),inks[index])
                    pixels.putpixel((xx,yy),index)
            cells[(y//8,x//8)] = (tile(pixels,x,y),p)
    return actual,cells,mask


# The most expensive straight uses 82 dynamic patterns. These cells and
# the leading part of the straight must fit on a single hidden page.
BASE = 84
LIMIT = 144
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
        result.extend((row, col, len(run)))
        for cell in run:
            result.extend(ids[cell])
    result.append(255)
    return result


def pack(cells, shape):
    bits = bytearray()
    patterns = {}
    ids = {}
    for pos, (data,palette) in cells.items():
        if data not in patterns:
            index = BASE+len(bits)//16
            assert index < LIMIT, (shape,index)
            for reflected, flags in mirrored_tiles(data):
                patterns.setdefault(reflected, ((128+index)&255,flags))
            bits.extend(data)
        idx, flags = patterns[data]
        ids[pos] = (idx, flags|palette)
    forward = span_map(ids)
    assert 0<len(bits) and len(forward)<256
    reverse = b'' if shape==2 else span_map({(r,19-c):(t,a^32) for (r,c),(t,a) in ids.items()})
    record = bits + bytes((len(forward),)) + forward + reverse
    return len(bits)//16, record.ljust((len(record)+15)&~15,b'\0')


def available():
    # Reserve intact banks first, then fill aligned tails of the sparse
    # distance_* banks. Their directory must remain at $4000. Source order
    # places split_* after distance_* and the linker resolves the pointers.
    rooms = {n:16384 for n in (132,133,134)}
    for path in sorted(SRC.glob('distance_*.c')):
        n = int(path.stem.split('_')[1])
        size = len(path.read_text().split('{')[1].split('}')[0].split(','))
        assert size%16 == 0
        rooms[n] = 16384-size
    for path in SRC.glob("forest_road_*.c"):
        assert int(path.read_text().splitlines()[0].split()[-1]) not in rooms
    return rooms


def build():
    assert len(DISTANCES)<=64 and LENGTH>38*776/256
    sizes = re.findall(r'forest_road_\d+\+\d+, (\d+)\}', (SRC/'road_frames.h').read_text())
    assert max(map(int,sizes[:36]))<=BASE*16
    rooms = available()
    data = {}
    poses = []
    lips = []
    for shape in SHAPES:
        for d in DISTANCES:
            _,cells,mask = paint(shape,d)
            count,record = pack(cells,shape)
            # At boot height a four-pixel sole needs at least half support.
            for x in (46,80,114):
                assert bool(mask.getpixel((x,71))) == (0<=d<=LENGTH and bool(shape & (1<<((x-46)//34))))
            bank = next((n for n in data if len(data[n])+len(record)<=rooms[n]),None)
            if bank is None:
                bank = max((n for n in rooms if n not in data),key=rooms.get)
                assert len(record)<=rooms[bank]
                data[bank] = bytearray()
            poses.append((bank,len(data[bank]),count))
            data[bank].extend(record)
            if d in (LENGTH,LENGTH-2):
                edge = []
                for x in range(30,130):
                    box = mask.crop((x,0,x+1,88)).getbbox()
                    edge.append(128 if not box else (144 if box[3]==88 else 55+box[3]))
                lips.append(edge)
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
        out.write("static const palette_color_t split_colors[] = {")
        out.write(','.join(str((r>>3)|((g>>3)<<5)|((b>>3)<<10)) for p in PALETTES.values() for r,g,b in p)+"};\n")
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

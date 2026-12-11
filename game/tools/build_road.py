"""Bake projected roads, junctions and supernatural hazards into CGB tiles."""

import json
import re
from collections import Counter
from functools import lru_cache
from math import ceil
from PIL import Image

from road_geometry import (
    ROOT, SRC, SKY, HORIZON, HEIGHT, FOCAL, FOOT_Z, WORLD_PER_DISTANCE,
    GROUND, VERGE, ARROW, PAVEMENT_SIGN, ROAD_REPEAT, APPROACH_LAST, APPROACH_LENGTH,
    TURN_ARC_LENGTH, TURN_EXIT_PHASE, road_frame,
    tile, mirrored_tiles, pack_rows, bank_file,
)
from road_sky import build_sky_assets
from rift_art import paint_rift, rift_inks
from vine_art import paint_vine, vine_inks
from landmarks import FRONTAGES, PASS_LENGTH, PASS_STEP, draw_landmark
import welcome_ink
from build_roadside import BUILDING, BRICK, WELCOME, pack as pack_roadside_art

LOT_SHADE = (VERGE[0], VERGE[1], VERGE[2], BUILDING[3])
LOT_SILVER = (VERGE[1], VERGE[2], BUILDING[2], BUILDING[3])

STATIC_GROUND = 24
DYNAMIC_TILES = 144
SPILL_TILES = 56 - STATIC_GROUND
FAR = 156
NEAR = -20
STEP = 4
PARTIAL_DISTANCES = (*range(FAR,60,-12), *range(60,20,-6), *range(20,NEAR-1,-4))
# Lane dividers are at x=±0.24 on the ground plane. Right-side views reuse
# the left-side mask over their original road and shoulder.
LANE_BOUNDS = {1:(-1.10,-.25), 2:(-.23,.23), 3:(-1.10,.23)}
RIFT = (GROUND[2], *rift_inks()[1])
# Retain the base inks around the native vine strokes. Road tiles with
# pale paint get a separate palette; the verge keeps its original palette.
VINE = (GROUND[2], *vine_inks()[1])
VINE_CURB = (GROUND[2], GROUND[0], GROUND[3], vine_inks()[1][1])
TEXT = ((15, 18, 34), (51, 62, 79), (143, 176, 188), (235, 242, 218))
NOTICE = (TEXT[0], (88, 37, 54), (170, 55, 75), (244, 80, 88))
NOTICE_ALERT = (255, 117, 109)


VINE_ROAD = (GROUND[0], GROUND[1], GROUND[2], vine_inks()[1][1])
VINE_VERGE = (*VERGE[:3], vine_inks()[1][1])
RIFT_CURB = (GROUND[0], GROUND[2], GROUND[3], RIFT[2])


@lru_cache(None)
def boundary_inks(kind, material, uncovered, counts):
    """Keep every exposed ground color; spend remaining inks on the obstacle."""
    floor = GROUND if material == 4 else VERGE
    if kind == "rift":
        subject = RIFT
        choices = ((2, RIFT), (6, RIFT_CURB), (material, floor))
    else:
        subject = (None, vine_inks()[1][0], *vine_inks()[1][1:])
        choices = ((6, VINE), (2, VINE_CURB), (3, VINE_ROAD), (7, VINE_VERGE), (material, floor))
    best = None
    for slot, palette in choices:
        if any(floor[i] not in palette for i in uncovered):
            continue
        back = [palette.index(c) if c in palette else 0 for c in floor]
        ink = [0]
        error = 0
        for color, count in zip(subject[1:], counts):
            # The vine shadow is also the native ground outline. On a
            # four-color boundary, reduce the number of vine inks rather
            # than painting any part of the vine with asphalt or lane paint.
            allowed = [(j,c) for j,c in enumerate(palette)
                       if kind == "rift" or c in subject[1:]]
            if not allowed:
                break
            cost, index = min((sum((a-b)**2 for a,b in zip(color, candidate)), j)
                              for j,candidate in allowed)
            ink.append(index)
            error += count * cost
        if len(ink)==4 and (best is None or error < best[0]):
            best = error, slot, back, ink
    return best[1:]


def hazard_mask(kind, ahead, lanes, length, mirror):
    depth = FOOT_Z + ahead * WORLD_PER_DISTANCE
    mask = Image.new("L", (160, 88))

    def point(x, height=0, z=0):
        scale = FOCAL / max(.12, depth+z)
        return round(80+x*scale), round(HORIZON+(HEIGHT-height)*scale)-56

    if kind == "rift":
        left,right = (-1.10,1.10) if lanes==7 else LANE_BOUNDS[lanes]
        paint_rift(mask,point,left,right,length,WORLD_PER_DISTANCE)
    else:
        paint_vine(mask,point,depth,FOCAL,kind=="creeper",lanes!=7)
    if mirror:
        mask = mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return mask


def draw_hazard(ground, attrs, kind, ahead, lanes=7, length=1, protected=None, mirror=False, accent=None):
    mask = hazard_mask(kind, ahead, lanes, length, mirror)
    box = mask.getbbox()
    if not box:
        return ground, attrs
    result = ground.copy()
    attrs = attrs.copy()
    for ty in range(box[1]//8, ceil(box[3]/8)):
        for tx in range(box[0]//8, ceil(box[2]/8)):
            x0, y0 = tx*8, ty*8
            if not mask.crop((x0, y0, x0+8, y0+8)).getbbox():
                continue
            idx = ty*20+tx
            if protected is not None:
                protected.add(idx)
            coverage = mask.crop((x0, y0, x0+8, y0+8)).tobytes()
            floor = ground.crop((x0, y0, x0+8, y0+8)).tobytes()
            uncovered = tuple(sorted({c for c, ink in zip(floor, coverage) if not ink}))
            counts = tuple(coverage.count(ink) for ink in (1, 2, 3))
            attrs[idx], backdrop, strand = boundary_inks(kind, attrs[idx], uncovered, counts)
            if accent is not None:
                palette = {2:VINE_CURB, 3:VINE_ROAD, 4:GROUND, 5:VERGE, 6:VINE, 7:VINE_VERGE}[attrs[idx]]
                ink_colors = vine_inks()[1]
            for y in range(y0, y0+8):
                for x in range(x0, x0+8):
                    ink = mask.getpixel((x, y))
                    if accent is not None and ink and palette[strand[ink]] != ink_colors[ink-1]:
                        accent.putpixel((x,y),ink)
                    result.putpixel((x,y), strand[ink] if ink else backdrop[ground.getpixel((x,y))])
    return result, attrs


def ink_pieces(image):
    """Cover remaining native ink with transparent 8x16 OBJ pairs.

    Pack only the missing pixels. The frames already include their shaped
    shadow, so transparent areas leave every road and verge pixel untouched.
    """
    if image is None:
        return []
    points = {(x,y) for y in range(image.height) for x in range(image.width) if image.getpixel((x,y))}
    pieces = []
    while points:
        x = min(p[0] for p in points)
        column = sorted(y for xx,y in points if x<=xx<x+8)
        # Cover the top of this column without adding empty scanlines above it.
        y = column[0]
        covered = {(xx,yy) for xx,yy in points if x<=xx<x+8 and y<=yy<y+16}
        pieces.append((x,covered))
        points -= covered
    # A narrow glint may sit anywhere inside its 16-pixel object. Stagger
    # the transparent padding so unrelated pieces do not consume the same
    # scanline's ten object evaluations.
    rows = [0]*120
    result = []
    for x,covered in sorted(pieces,key=lambda p:- (max(y for _,y in p[1])-min(y for _,y in p[1]))):
        ys=[y for _,y in covered]
        y=min(range(max(ys)-15,min(ys)+1),
              key=lambda y:sum(3**n for n in rows[y+16:y+32]))
        for row in range(y+16,y+32):
            rows[row]+=1
        art = Image.new("L",(8,16))
        for xx,yy in covered:
            art.putpixel((xx-x,yy-y),image.getpixel((xx,yy)))
        result.append((x,y,tile(art,0,0)+tile(art,0,8)))
    if max(rows)>10:
        raise ValueError("Native ink overlay exceeds the CGB scanline limit")
    return result


def resident_tiles(atlas, cache):
    lookup = {}
    for i, bits in enumerate(atlas):
        number, bank = (16+i,0) if i<56 else (16+i-56,8)
        for variant, flip in mirrored_tiles(bits):
            lookup.setdefault(variant,(number,bank|flip))
    for i,bits in enumerate(cache):
        for variant,flip in mirrored_tiles(bits):
            lookup.setdefault(variant,(72+i,flip))
    return lookup


def shared_ground(views, atlas):
    """Reserve common patterns until every straight and obstacle fits exactly."""
    resident = resident_tiles(atlas, [])
    needed = []
    for label, img, *_ in views:
        patterns = {tile(img,x,y) for y in range(0,88,8) for x in range(0,160,8)}
        needed.append({min(v for v,_ in mirrored_tiles(t)) for t in patterns if t not in resident})
    cache = []
    for _ in range(STATIC_GROUND):
        crowded = [v for v,frame in zip(needed, views)
                   if frame[0] not in ('approach','turn') and len(v)+2*len(frame[-1])>DYNAMIC_TILES+SPILL_TILES]
        freq = Counter(t for patterns in (crowded or needed) for t in patterns)
        if not freq:
            break
        best = max(freq,key=lambda t:(freq[t],t))
        cache.append(best)
        for patterns in needed:
            patterns.discard(best)
    return cache


def packed_frame(image, attrs, mirror, protected, pieces, resident):
    tiles, lookup = [], resident.copy()
    for _,_,pair in pieces:
        tiles.extend((pair[:16],pair[16:]))
    ids, marked = [0]*220, [0]*220
    # Both map pages share the resident patterns. The banked turn must fit
    # its own page and every painted tile must have an exact representation.
    budget = DYNAMIC_TILES + (0 if mirror else SPILL_TILES)
    for i in sorted(range(220), key=lambda i: (i not in protected, attrs[i]==5)):
        y,x=divmod(i,20)
        pixels=tile(image,x*8,y*8)
        if pixels not in lookup:
            if len(tiles)>=budget:
                raise ValueError(f"Road frame exceeds {budget} patterns with {len(pieces)} overlay pairs")
            idx=len(tiles)
            tiles.append(pixels)
            for pattern,flags in mirrored_tiles(pixels):
                lookup[pattern]=(((idx+128)&255,128|flags) if idx<DYNAMIC_TILES else (72+STATIC_GROUND+idx-DYNAMIC_TILES,flags))
        idx,flags=lookup[pixels]
        ids[i]=idx
        marked[i]=attrs[i]|flags
    bits=b"".join(tiles)
    def bank_maps(values):
        return pack_rows([a&127 for a in values])+pack_rows([(a&127)|8 if a&128 else a for a in values])
    record = bits + pack_rows(ids) + bank_maps(marked)
    if mirror:
        def reverse_rows(values):
            return [v for row in range(11) for v in values[row*20:row*20+20][::-1]]
        record += pack_rows(reverse_rows(ids))
        mirrored = [a ^ 32 for a in reverse_rows(marked)]
        record += bank_maps(mirrored)
    return len(bits), record


def scene_base(sky,ground,attrs):
    full=Image.new("P",(160,144))
    full.paste(sky,(0,0))
    for y in range(11):
        for x in range(20):
            offset=attrs[y*20+x]*4
            cell=ground.crop((8*x,8*y,8*x+8,8*y+8))
            full.paste(cell.point(lambda n: n+offset),(8*x,56+8*y))
    return full


@lru_cache(maxsize=8192)
def ink_masks(bits):
    low = int.from_bytes(bits[::2], "big")
    high = int.from_bytes(bits[1::2], "big")
    # The three thresholds between successively lighter inks. Matching these
    # preserves a pale letter or stripe even when its two-bit value is 3.
    return low | high, high, low & high


def lot_tile_table(cells, resident, palettes, pairs=()):
    lookup = resident.copy()
    dynamic = [pair[offset:offset+16] for pair in pairs for offset in (0,16)]
    def register(bits, number, bank):
        for pattern, flip in mirrored_tiles(bits):
            lookup.setdefault(pattern, (number, bank | flip))

    def keep(bits):
        if bits not in lookup:
            idx=len(dynamic)
            if idx<DYNAMIC_TILES:
                register(bits,(128+idx)&255,128)
            else:
                register(bits,72+STATIC_GROUND+idx-DYNAMIC_TILES,0)
            dynamic.append(bits)

    for idx,bits in enumerate(dynamic):
        register(bits,128+idx,128)

    counts = Counter((bits, pal) for bits, pal, _ in cells if bits is not None)
    # Reserve the physical lettering and every exposed ground tile before
    # fitting the interior details of large buildings.
    for bits, _, lettering in cells:
        if lettering:
            keep(bits)
    if len(dynamic)>DYNAMIC_TILES+SPILL_TILES:
        raise ValueError(f"Landmark edges exceed the moving tile page: {len(dynamic)}")
    needed = {min(p for p,_ in mirrored_tiles(bits)) for bits,_ in counts if bits not in lookup}
    if len(needed)+len(dynamic)<=DYNAMIC_TILES+SPILL_TILES:
        for bits,_ in counts:
            keep(bits)
        return dynamic, {key:lookup[key[0]] for key in counts}

    weights = []
    for q in range(8):
        inks=palettes[4*q:4*q+4]
        weights.append(tuple(sum(abs(a-b) for a,b in zip(first,second))
                             for first,second in zip(inks,inks[1:])))
    best = {}
    for key in counts:
        if key[0] in lookup:
            best[key]=(0,key[0])
            continue
        best[key]=(float("inf"),None)

    def consider(patterns):
        options=[(pattern,*ink_masks(pattern)) for pattern in patterns]
        for (bits,pal),(cost,nearest) in best.items():
            if cost==0:
                continue
            a,b,c=ink_masks(bits)
            w1,w2,w3=weights[pal]
            for other,x,y,z in options:
                error=((a^x).bit_count()*w1 + (b^y).bit_count()*w2 + (c^z).bit_count()*w3)
                if error < cost:
                    cost,nearest=error,other
                    if error==0:
                        break
            best[bits,pal]=cost,nearest

    # Share the 144 slots across the whole view. The next slot goes to the
    # most visible error still on screen, including the road below the lot.
    consider(lookup)
    while len(dynamic)<DYNAMIC_TILES+SPILL_TILES:
        key=max(best,key=lambda k:best[k][0]*counts[k]**.5)
        if not best[key][0]:
            break
        bits=key[0]
        keep(bits)
        consider(p for p,_ in mirrored_tiles(bits))
    return dynamic, {key:lookup[match] for key,(_,match) in best.items()}


def pack_landmark(full, sky, atlas, palettes, signs, welcome=False):
    accent = {}
    def color_distance(a,b):
        return sum((c-d)**2 for c,d in zip(a,b))
    costs=[[min((color_distance(source,palettes[q*4+i]),i) for i in range(4))
            for source in palettes] for q in range(8)]
    cells=[]
    for y in range(0,144,8):
        for x in range(0,160,8):
            box=(x,y,x+8,y+8)
            cell=full.crop(box)
            if y<16 or (y<56 and cell.tobytes()==sky.crop(box).tobytes()):
                cells.append((None,0,False))
                continue
            histogram=cell.getcolors()
            options={c//4 for _,c in histogram}
            floor = {c for _,c in histogram if y>=56 and c//4 in (4,5)}
            sky_inks = {c//4 for _,c in histogram if y<56 and c<8}
            if sky_inks:
                # An edge and the gaps under a tower keep the actual district
                # sky, including its changing lightning palette.
                options = sky_inks
            if floor:
                if not welcome and any(c//4 in (2,6) for _,c in histogram):
                    options.update((3,7))
                # Mixed CGB cells have one palette. Preserve the real curb and
                # verge RGB555 colors under the projected silhouette.
                options = {q for q in options if all(
                    cgb_color(palettes[q*4+costs[q][c][1]])==cgb_color(palettes[c])
                    for c in floor)}
            palette=min(options,key=lambda q:sum(n*costs[q][c][0] for n,c in histogram))
            mono=cell.point([costs[palette][c][1] for c in range(32)]+[0]*224)
            on_sign=welcome and any(24<=c<=27 for _,c in histogram)
            if on_sign:
                mono,palette=welcome_ink.pack_cell(cell,palette,palettes,costs,accent,x,y)
            lettering=any(x<right and x+8>left and y<bottom and y+8>top
                          for left,top,right,bottom in signs)
            cells.append((tile(mono,0,0),palette,on_sign or lettering or bool(floor) or bool(sky_inks)))
    pieces=[]
    if welcome:
        cells,pieces=welcome_ink.pack_welcome(cells,accent,full,atlas,DYNAMIC_TILES+SPILL_TILES,tile,mirrored_tiles)
    pairs=[p[3] for p in pieces]
    dynamic, mapping = lot_tile_table(cells,atlas,palettes,pairs)
    ids,attrs=[],[]
    for bits,pal,_ in cells:
        if bits is None:
            ids.append(0)
            attrs.append(16)
        else:
            ident,flags=mapping[bits,pal]
            ids.append(ident)
            attrs.append(pal|flags)
    tiles=b"".join(dynamic)
    record=tiles+pack_rows(ids)+pack_rows([v&127 for v in attrs])+pack_rows(
        [(v&127)|8 if v&128 else v for v in attrs])
    return len(tiles),record,pieces


def cgb_color(rgb):
    r, g, b = rgb
    return (r>>3) | ((g>>3)<<5) | ((b>>3)<<10)


def bake_rift_edges():
    # A fall freezes one of the same 4-unit road poses used at the collision
    # plane. The last rift pixel in each column is its foreground lip.
    edges = bytearray()
    for length in (1, 2, 3):
        for lanes, mirror in ((7, False), (3, False), (3, True)):
            for ahead in range(-12, 13, 4):
                mask = hazard_mask("rift", ahead, lanes, length, mirror)
                for x in range(160):
                    box = mask.crop((x, 0, x + 1, 88)).getbbox()
                    if not box:
                        edges.append(128)  # Intact pavement beside a partial rift.
                    else:
                        edges.append(144 if box[3] == 88 else 55 + box[3])
    bank_file("rift_near_edges", bytes(edges), 254)


def road_bank(index):
    # Guide/pause and results occupy banks 200 and 201; title uses 255.
    return index + (5 if index < 195 else 7)


def write_views(views, filename):
    header=SRC / filename
    prior_banks=set(re.findall(r"^BANKREF_EXTERN\((forest_road_\d+)\)$",header.read_text(),re.M)) if header.exists() else set()
    descriptors, banks = [], [bytearray()]
    for label, tiles, record in views:
        if len(banks[-1])+len(record) > 15700:
            banks.append(bytearray())
        descriptors.append((label,len(banks)-1,len(banks[-1]),tiles))
        banks[-1].extend(record)
    names = [f"forest_road_{i:02}" for i in range(len(banks))]
    if road_bank(len(banks)-1) >= min(254, json.loads((ROOT/"build.json").read_text())["romBanks"]):
        raise ValueError(f"Road assets require {len(banks)+5} ROM banks")
    for index, (name, data) in enumerate(zip(names, banks)):
        bank_file(name, data, road_bank(index))
    symbols = ["fh_panorama", "fh_sky_routes", "fh_ground_cache", *names]
    with header.open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        for name in symbols:
            out.write(f"BANKREF_EXTERN({name})\nextern const uint8_t {name}[];\n")
        for label in dict.fromkeys(label for label, *_ in descriptors):
            index = next(i for i, row in enumerate(descriptors) if row[0] == label)
            out.write(f"#define ROAD_{label.upper()} {index}u\n")
        out.write(f"#define SHARED_GROUND_COUNT {STATIC_GROUND}u\n#define PAGE_TILE_BYTES {DYNAMIC_TILES*16}u\n")
        out.write(f"#define TURN_ARC_LENGTH {TURN_ARC_LENGTH}u\n")
        out.write(f"#define TURN_EXIT_PHASE {TURN_EXIT_PHASE}u\n")
        out.write(f"#define APPROACH_LAST {APPROACH_LAST}u\n")
        out.write(f"#define APPROACH_LENGTH {APPROACH_LENGTH}u\n")
        out.write(f"#define LANDMARK_STEP {PASS_STEP}u\n#define LANDMARK_FRAMES {PASS_LENGTH//PASS_STEP}u\n")
        out.write(f"#define PARTIAL_POSES {len(PARTIAL_DISTANCES)}u\n")
        out.write(f"#define FULL_RIFT_POSES {(FAR-NEAR)//STEP+1}u\n")
        indices = [min(range(len(PARTIAL_DISTANCES)),
                       key=lambda i:abs(d-PARTIAL_DISTANCES[i]))
                   for d in range(FAR,NEAR-1,-1)]
        out.write("static const uint8_t partial_pose[] = {" + ",".join(map(str,indices)) + "};\n")
        out.write("static const RoadFrame frames[] = {\n")
        for _, bank, offset, tiles in descriptors:
            name = names[bank]
            out.write(f"    {{BANK({name}), {name}+{offset}, {tiles}}},\n")
        out.write("};\n")
    # The GBDK build compiles every C file in src. Retire only previously
    # indexed bank files bearing this generator's exact bank and symbol header.
    for name in prior_banks.difference(names):
        path=SRC / (name+".c")
        bank=road_bank(int(name.rsplit("_",1)[1]))
        prefix=f"#pragma bank {bank}\n#include <gb/gb.h>\nBANKREF({name})\n"
        if path.exists() and path.read_text().startswith(prefix):
            path.unlink()
    return len(banks)


def build():
    pack_roadside_art()
    sky = Image.open(SKY)
    # Shift the opening palette toward a bruised crimson storm. All skyline
    # recipes still use the original material groups and their tile banks.
    sky.putpalette([12,11,26, 42,23,44, 104,37,62, 120,49,70,
                    12,13,27, 34,34,51, 76,58,77, 145,108,106])
    atlas, vistas = build_sky_assets(sky, tile, mirrored_tiles, pack_rows, bank_file)
    # Shared panoramas travel left or right according to the actual junction.
    original = sky.getpalette()
    palettes = [tuple(original[i:i+3]) for i in range(0, 24, 3)]
    palettes += list(RIFT)+list(NOTICE)+list(GROUND)+list(VERGE)+list(ARROW)+list(TEXT)
    (SRC / "road_palettes.h").write_text(
        "/* Generated by tools/build_road.py. */\n"
        "static const palette_color_t road_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in palettes) + "};\n"
        f"static const palette_color_t notice_alert_color = {cgb_color(NOTICE_ALERT)};\n"
        "static const palette_color_t rift_curb_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in RIFT_CURB) + "};\n" +
        "static const palette_color_t pavement_sign_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in PAVEMENT_SIGN) + "};\n" +
        "static const palette_color_t vine_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in VINE) + "};\n" +
        "static const palette_color_t vine_curb_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in VINE_CURB) + "};\n" +
        "static const palette_color_t building_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BUILDING) + "};\n" +
        "static const palette_color_t brick_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BRICK) + "};\n" +
        "static const palette_color_t welcome_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in WELCOME) + "};\n"
    )
    with (SRC/"vine_mix.h").open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        for name,colors in (("vine_road",VINE_ROAD),("vine_verge",VINE_VERGE),
                            ("lot_shade",LOT_SHADE),("lot_silver",LOT_SILVER),
                            ("vine_obj",((0,0,0),*vine_inks()[1])), ("turn_obj",ARROW),
                            ("hud_score_colors",TEXT),("hud_notice_colors",NOTICE)):
            out.write("static const palette_color_t "+name+"[] = {"+",".join(str(cgb_color(c)) for c in colors)+"};\n")
    views = []
    straight = [road_frame("straight", s) for s in range(ROAD_REPEAT)]
    for img, attrs in straight:
        views.append(("straight", img, attrs, False, (), ()))
    for kind, count in (("approach", APPROACH_LAST+1), ("turn", TURN_ARC_LENGTH)):
        for step in range(count):
            accent = Image.new("L", (160,88))
            ground, attrs = road_frame(kind, step, accent)
            views.append((kind, ground, attrs, True, (), ink_pieces(accent)))
    for kind in ("rift", "vine", "creeper"):
        for d in range(FAR, NEAR-1, -STEP):
            ground, attrs = straight[(-d)%ROAD_REPEAT]
            protected = set()
            accent = None if kind=="rift" else Image.new("L",ground.size)
            painted, colors = draw_hazard(ground, attrs, kind, d, protected=protected,accent=accent)
            views.append((kind, painted, colors, False, protected,ink_pieces(accent)))
    for length in (1,2,3):
        for lanes, mirror in ((1,False),(2,False),(3,False),(1,True),(3,True)):
            for d in PARTIAL_DISTANCES:
                ground,attrs=straight[(-d)%ROAD_REPEAT]
                protected = set()
                img,colors=draw_hazard(ground,attrs,"rift",d,lanes,length,protected,mirror)
                views.append(("partial_rift",img,colors,False,protected,()))
    for kind in ("vine","creeper"):
        for mirror in (False,True):
            for d in PARTIAL_DISTANCES:
                ground,attrs=straight[(-d)%ROAD_REPEAT]
                protected = set()
                accent=Image.new("L",ground.size)
                img,colors=draw_hazard(ground,attrs,kind,d,3,protected=protected,mirror=mirror,accent=accent)
                views.append(("partial_vine",img,colors,False,protected,ink_pieces(accent)))
    cache = shared_ground(views, atlas)
    bank_file('fh_ground_cache',b''.join(cache),1)
    resident = resident_tiles(atlas, cache)
    with (SRC/"vine_overlay.h").open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        for family, types in (("vine", ("vine","creeper","partial_vine")), ("turn", ("approach","turn"))):
            positions = bytearray()
            indices = []
            for name, *_, pieces in views:
                if name in types:
                    indices.append(len(positions))
                    positions.append(len(pieces))
                    for x,y,_ in pieces:
                        positions.extend((x+8,y+56+16))
            out.write(f"static const uint16_t {family}_offsets[] = {{" + ",".join(map(str,indices)) + "};\n")
            out.write(f"static const uint8_t {family}_positions[] = {{" + ",".join(map(str,positions)) + "};\n")
    views = [(name,*packed_frame(img,attrs,mirror,protected,pieces,resident))
             for name,img,attrs,mirror,protected,pieces in views]
    lot_palettes = palettes.copy()
    lot_palettes[8:12] = BUILDING
    # Each frontage uses the exact panorama it shares with the running game.
    welcome_positions=[]
    welcome_offsets=[]
    for kind in range(len(FRONTAGES)):
        lot_palettes[24:28] = WELCOME if kind==0 else BRICK
        lot_palettes[12:16] = NOTICE if kind==0 else LOT_SHADE
        lot_palettes[28:32] = TEXT if kind==0 else LOT_SILVER
        for progress in range(0,PASS_LENGTH,PASS_STEP):
            ground,attrs=straight[progress%ROAD_REPEAT]
            backdrop=vistas[kind % len(vistas)]
            full=scene_base(backdrop,ground,attrs)
            signs=draw_landmark(full,kind,progress)
            size,record,pieces=pack_landmark(full,backdrop,resident,lot_palettes,signs,kind==0)
            views.append(("landmark",size,record))
            if kind==0:
                welcome_offsets.append(len(welcome_positions))
                welcome_positions.append(len(pieces))
                for x,y,slot,_ in pieces:
                    welcome_positions.extend((x+8,y+16,slot))
    with (SRC/"welcome_overlay.h").open("w") as out:
        # Nine runner and eight chase/shadow entries leave at most 23 slots.
        if any(welcome_positions[i] > 23 for i in welcome_offsets):
            raise ValueError("Welcome sprite list exceeds the available OAM slots")
        out.write("/* Generated by tools/build_road.py. */\n")
        out.write("#define WELCOME_MAX_PIECES 23u\n")
        out.write("static const uint16_t welcome_offsets[] = {"+",".join(map(str,welcome_offsets))+"};\n")
        out.write("static const uint8_t welcome_positions[] = {"+",".join(map(str,welcome_positions))+"};\n")
    with (SRC/"welcome_colors.h").open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        lot_palettes[24:28]=WELCOME
        for name, inks in [(f"welcome_mix_{slot}", inks) for slot,inks in welcome_ink.MIXED_INKS.items()] + [
                (f"welcome_obj_{slot}",(0,*inks)) for slot,inks in zip(welcome_ink.OBJ_SLOTS,welcome_ink.OBJ_INKS)]:
            out.write("static const palette_color_t "+name+"[] = {"+",".join(str(cgb_color(lot_palettes[i])) for i in inks)+"};\n")
    # Extend the accepted road sheets with full-width double and triple
    # trenches, using their actual collision length and the same native inks.
    for length in (2, 3):
        for d in range(FAR, NEAR - 1, -STEP):
            ground, attrs = straight[(-d)%ROAD_REPEAT]
            protected = set()
            img, colors = draw_hazard(ground, attrs, "rift", d, length=length, protected=protected)
            views.append(("long_rift", *packed_frame(img, colors, False, protected, (), resident)))
    bake_rift_edges()
    banks = write_views(views, "road_frames.h")
    print(f"{len(views)} road, bank and hazard views in {banks} ROM banks")


if __name__ == "__main__":
    build()

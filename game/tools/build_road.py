"""Bake projected roads, junctions and supernatural hazards into CGB tiles."""

import json
import re
from collections import Counter
from functools import lru_cache
from PIL import Image

from road_geometry import (
    ROOT, SRC, SKY,
    GROUND, VERGE, ARROW, PAVEMENT_SIGN, ROAD_REPEAT, APPROACH_LAST, APPROACH_LENGTH,
    TURN_ARC_LENGTH, TURN_EXIT_PHASE, road_frame,
    tile, mirrored_tiles, pack_rows, bank_file,
)
from road_sky import build_sky_assets
from obstacle_tiles import draw_hazard
from obstacle_art import FAR, NEAR, STEP, FULL_DISTANCES, PARTIAL_DISTANCES, hazard_mask, sheet
from landmarks import WELCOME_STEP, WELCOME_LENGTH, draw_landmark
import welcome_ink
import road_patches
import long_rifts
from frontage_tiles import pack_frontages
from build_roadside import BUILDING, BRICK, WELCOME, pack as pack_roadside_art


STATIC_GROUND = 24
DYNAMIC_TILES = 144
SPILL_TILES = 18
RIFT_INKS = sheet("rift")[1]
RIFT = (GROUND[2], *RIFT_INKS[:3])
TEXT = ((15, 18, 34), (51, 62, 79), (143, 176, 188), (235, 242, 218))
NOTICE = (TEXT[0], (88, 37, 54), (170, 55, 75), (244, 80, 88))
NOTICE_ALERT = (255, 117, 109)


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
    # Bias the cache toward the rarest heavy frames first, then maximize
    # reuse across straight roads. packed_frame checks the hard VRAM limit.
    heavy = DYNAMIC_TILES + 32
    cache = []
    for _ in range(STATIC_GROUND):
        crowded = [v for v,frame in zip(needed, views)
                   if frame[0] not in ('approach','turn') and len(v)+2*len(frame[-1])>heavy]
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
                lookup[pattern]=(((idx+128)&255,128|flags) if idx<DYNAMIC_TILES else (110+idx-DYNAMIC_TILES,8|flags))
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
                register(bits,110+idx-DYNAMIC_TILES,8)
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


def varying_sky(vistas):
    # Pixels already identical across the eight shipped panoramas can share BG ink.
    return [len(set(colors))>1 for colors in zip(*(v.tobytes() for v in vistas))]


def pack_landmark(full, sky, atlas, palettes, signs, sky_changes=None):
    welcome=sky_changes is not None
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
            if (welcome and y<56 and any(24<=c<=27 for _,c in histogram) and
                    any(c<8 and sky_changes[(y+j//8)*160+x+j%8] for j,c in enumerate(cell.tobytes()))):
                # A mixed sky cell belongs to this run's actual district. Draw
                # the enamel over its untouched tile using transparent OBJ ink.
                for j,c in enumerate(cell.tobytes()):
                    if 24<=c<=27:
                        accent[x+j%8,y+j//8]=c
                cells.append((None,0,False))
                continue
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
    supports = []
    for length in (1, 2, 3):
        for lanes in (7, 3, 6):
            # A planted boot straddles five pixels at LCD row 127. Only the
            # void and its colored walls remove support. Asphalt chips do not.
            at_foot = {x: [] for x in range(46,115)}
            for ahead in range(-12, 13, 4):
                mask = hazard_mask("rift", ahead, lanes, length)
                for x, depths in at_foot.items():
                    if sum(0<mask.getpixel((col,71))<4 for col in range(x-2,x+3))>=3:
                        depths.append(ahead)
                for x in range(160):
                    box = mask.crop((x, 0, x + 1, 88)).getbbox()
                    if not box:
                        edges.append(128)  # Intact pavement beside a partial rift.
                    else:
                        edges.append(144 if box[3] == 88 else 55 + box[3])
            # The freeze renderer rounds to the nearest four-unit native cel.
            supports.append([(min(12,max(ds)+1),max(-12,min(ds)-2)) if ds else (-128,127)
                             for ds in at_foot.values()])
    with (SRC/"rift_support.h").open("w") as out:
        out.write("/* Generated from the painted rifts by tools/build_road.py. */\n")
        out.write("typedef struct { int8_t near, far; } RiftContact;\n")
        out.write("static const RiftContact rift_support[9][69] = {\n")
        for row in supports:
            out.write("    {"+",".join("{%d,%d}"%pair for pair in row)+"},\n")
        out.write("};\n")
    bank_file("rift_near_edges", bytes(edges), 254)


def road_bank(index):
    # Guide/pause and results occupy banks 200 and 201; title uses 255.
    return index + (5 if index < 195 else 7)


def write_views(views, filename):
    header=SRC / filename
    prior_banks=set(re.findall(r"^BANKREF_EXTERN\((forest_road_\d+)\)$",header.read_text(),re.M)) if header.exists() else set()
    descriptors, banks = [], [bytearray()]
    for label, tiles, record in views:
        if not record:
            # A sparse pose resolves through patch_index instead of a full
            # road record. Keep a stable pose ID for cue and collision logic.
            descriptors.append((label,0,0,0))
            continue
        if len(banks[-1])+len(record) > 16384:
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
        out.write(f"#define WELCOME_STEP {WELCOME_STEP}u\n")
        out.write(f"#define WELCOME_FRAMES {WELCOME_LENGTH//WELCOME_STEP}u\n")
        for lanes,name in ((3,"partial"),(7,"full")):
            n=len(road_patches.distances(lanes))
            define="PARTIAL_POSES" if lanes==3 else "FULL_RIFT_POSES"
            out.write(f"#define {define} {n}u\n")
            out.write(f"static const uint8_t {name}_pose[] = {{" +
                      ",".join(map(str,road_patches.pose_table(lanes)))+"};\n")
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
    assert len(atlas) <= 168-SPILL_TILES
    # Shared panoramas travel left or right according to the actual junction.
    original = sky.getpalette()
    palettes = [tuple(original[i:i+3]) for i in range(0, 24, 3)]
    # Use identical dark inks for the trees and verge, so entering a
    # warm or cool lot never changes the brightness of the treeline.
    palettes[4:6] = VERGE[:2]
    palettes += list(RIFT)+list(NOTICE)+list(GROUND)+list(VERGE)+list(ARROW)+list(TEXT)
    (SRC / "road_palettes.h").write_text(
        "/* Generated by tools/build_road.py. */\n"
        "static const palette_color_t road_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in palettes) + "};\n"
        f"static const palette_color_t notice_alert_color = {cgb_color(NOTICE_ALERT)};\n"
        "static const palette_color_t pavement_sign_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in PAVEMENT_SIGN) + "};\n" +
        "static const palette_color_t building_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BUILDING) + "};\n" +
        "static const palette_color_t brick_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BRICK) + "};\n" +
        "static const palette_color_t welcome_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in WELCOME) + "};\n"
    )
    with (SRC/"road_detail_colors.h").open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        for name,colors in (("turn_obj",ARROW),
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
    hazard_palettes = {}
    sparse=set()

    def add_hazard(label, kind, lanes, length=1):
        for d in road_patches.distances(lanes):
            ground, attrs = straight[(-d)%ROAD_REPEAT]
            if d>=road_patches.FIRST_DISTANCE:
                sparse.add(len(views))
                views.append((label,ground,attrs,False,(),()))
                continue
            pose=road_patches.silhouette(lanes,d)
            painted, colors, protected, pieces, palette = draw_hazard(
                ground, attrs, hazard_mask(kind,pose,lanes,length), sheet(kind)[1])
            hazard_palettes[len(views)] = palette
            views.append((label, painted, colors, False, protected, pieces))

    add_hazard("rift", "rift", 7)
    for length in (2, 3):
        add_hazard("long_rift", "rift", 7, length)
    for length in (1, 2, 3):
        for lanes in (3, 6):
            add_hazard("partial_rift", "rift", lanes, length)
    add_hazard("vine", "vine", 7)
    add_hazard("creeper", "creeper", 7)
    for lanes in (3, 6):
        add_hazard("partial_vine", "creeper", lanes)
    cache = shared_ground(views, atlas)
    bank_file('fh_ground_cache',b''.join(cache),1)
    resident = resident_tiles(atlas, cache)
    assert all(not (bank & 8 and number>=110) for number,bank in resident.values())
    with (SRC/"turn_overlay.h").open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        positions = bytearray()
        indices = []
        for name, *_, pieces in views:
            if name in ("approach", "turn"):
                indices.append(len(positions))
                positions.append(len(pieces))
                for x,y,_ in pieces:
                    positions.extend((x+8,y+56+16))
        out.write("static const uint16_t turn_offsets[] = {" + ",".join(map(str,indices)) + "};\n")
        out.write("static const uint8_t turn_positions[] = {" + ",".join(map(str,positions)) + "};\n")
    packed = []
    for i,(name,img,attrs,mirror,protected,pieces) in enumerate(views):
        if i in sparse:
            packed.append((name,0,b""))
            continue
        size,record = packed_frame(img,attrs,mirror,protected,pieces,resident)
        if name=="straight":
            assert size<=16*road_patches.BASE, "Floor overlaps sparse patterns"
        if i in hazard_palettes:
            # RoadPaint, followed by count and x/y pairs in hardware coordinates.
            tail = bytearray()
            for color in hazard_palettes[i]:
                tail.extend(cgb_color(color).to_bytes(2,"little"))
            tail.append(len(pieces))
            for x,y,_ in pieces:
                tail.extend((x+8,y+72))
            record += tail.ljust(96,b"\0")  # Keep subsequent GBC DMA records aligned.
        packed.append((name,size,record))
    views = packed
    lot_palettes = palettes.copy()
    lot_palettes[8:12] = BUILDING
    # Each frontage uses the exact panorama it shares with the running game.
    sky_changes=varying_sky(vistas)
    welcome_positions=[]
    welcome_offsets=[]
    lot_palettes[24:28] = WELCOME
    previous_left = None
    for progress in range(0,WELCOME_LENGTH,WELCOME_STEP):
        ground,attrs=straight[progress%ROAD_REPEAT]
        full=scene_base(vistas[0],ground,attrs)
        signs=draw_landmark(full,0,progress)
        if signs:
            # New asphalt alone can hide a stalled inscription in a frame diff.
            left = signs[0][0]
            if previous_left is not None and left >= previous_left:
                raise ValueError(f"Welcome lettering stalls at road distance {progress}")
            previous_left = left
        # The short lightning tip in build_bolt.py can reach LCD row 44.
        assert full.crop((0,0,160,45)).tobytes()==vistas[0].crop((0,0,160,45)).tobytes()
        size,record,pieces=pack_landmark(full,vistas[0],resident,lot_palettes,signs,sky_changes)
        views.append(("landmark",size,record))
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
    bake_rift_edges()
    banks = write_views(views, "road_frames.h")
    pack_frontages(vistas,road_bank(banks-1))
    road_patches.build(road_bank(banks-1))
    long_rifts.build()
    print(f"{len(views)} road, bank and hazard views in {banks} ROM banks")


if __name__ == "__main__":
    build()

"""Bake projected roads, junctions and supernatural hazards into CGB tiles."""

import json
import re
from collections import Counter
from functools import lru_cache
from math import ceil, sin
from PIL import Image, ImageDraw

from road_geometry import (
    ROOT, SRC, SKY, HORIZON, HEIGHT, FOCAL, FOOT_Z, WORLD_PER_DISTANCE,
    GROUND, VERGE, ARROW, APPROACH_Z, bank_path, road_frame,
    tile, mirrored_tiles, pack_rows, bank_file,
)
from road_sky import build_sky_assets
from landmarks import draw_landmark

TURN_ENTRY = 44
FAR = 156
NEAR = -20
STEP = 4
PARTIAL_DISTANCES = (*range(FAR,60,-12), *range(60,20,-6), *range(20,NEAR-1,-4))
# Lane dividers are at x=±0.24 on the ground plane. Right-side views reuse
# the left-side geometry and mirror its tilemap.
LANE_BOUNDS = {1:(-1.10,-.25), 2:(-.23,.23), 3:(-1.10,.23)}
RIFT = (GROUND[2], (12, 6, 22), (177, 48, 76), (255, 160, 114))
VINE = (GROUND[2], (29, 17, 34), (130, 65, 82), (216, 136, 123))
BUILDING = ((16, 25, 38), (45, 65, 79), (90, 123, 133), (173, 200, 196))
BRICK = ((28, 22, 34), (99, 56, 65), (173, 108, 89), (243, 202, 146))
WELCOME = ((17, 38, 42), (39, 77, 71), (102, 146, 121), (249, 219, 161))
TEXT = ((15, 18, 34), (51, 62, 79), (143, 176, 188), (235, 242, 218))
NOTICE = (TEXT[0], (88, 37, 54), (170, 55, 75), (244, 80, 88))
NOTICE_ALERT = (255, 117, 109)


def draw_rift(draw, point, line, left, right, length):
    # The lips follow the collision span. Displaced shelves and the lit
    # undersides establish depth even while the projected mouth is only 2 px high.
    stations=(0, .10, .18, .29, .37, .51, .58, .70, .79, .91, 1)
    breaks=(.01,.110,.045,-.105,-.050,.135,.044,-.090,-.012,.110,.014)
    half=4*WORLD_PER_DISTANCE*length
    def side(f):
        return left+f*(right-left)
    far=[(side(f),0,half+z) for f,z in zip(stations,breaks)]
    near=[(side(f),0,-half+z+(.041 if i%3==1 else -.023)) for i,(f,z) in enumerate(zip(stations,breaks))]
    # A stepped sidewall is important on the long one- and two-lane tears.
    right_edge=[(right-.035,0,half*.46),(right-.008,0,half*.12),(right-.042,0,-half*.30)]
    left_edge=[(left+.028,0,-half*.47),(left+.005,0,half*.01),(left+.044,0,half*.58)]
    outline=far+right_edge+near[::-1]+left_edge
    draw.polygon([point(*p) for p in outline],fill=1)
    # A sliver of the exposed inner wall is visible on the long lane gaps.
    # Keep it inside the broken asphalt and taper it away at the viewer's feet.
    if length>1:
        lip=right-left
        wall=[far[0],(left+.045,0,half*.62),(left+.014,0,half*.12),
              (left+.031,0,-half*.46),near[0],(left+lip*.04,0,-half*.52),
              (left+lip*.09,0,-half*.04),(left+lip*.07,0,half*.46)]
        draw.polygon([point(*p) for p in wall],fill=2)
        line([(left+lip*.022,0,half*.38),(left+lip*.053,0,half*.09),
              (left+lip*.039,0,-half*.19)],1,.021)
    # Each overhang has a sheared end and drops into the dark center.
    for i,depth in ((0,.58),(2,.81),(4,.44),(6,.66),(8,.50)):
        a,_,za=far[i]; b,_,zb=far[i+1]; c,_,zc=far[i+2]
        face=[far[i],far[i+1],far[i+2],(c-(c-b)*.28,0,zc-half*depth),
              (b,0,zb-half*(depth+.20)),(a+(b-a)*.16,0,za-half*depth)]
        draw.polygon([point(*p) for p in face],fill=2)
        line([far[i+1],(b+.12*(c-b),0,zb-half*depth)],1,.021)
        if i in (2,6):
            # Hot seams end on the face. The black channel runs continuously beneath them.
            line([(a+(b-a)*.26,0,za-half*.13),(b,0,zb-half*.25),
                  (b+.28*(c-b),0,zb-half*.19)],3,.018)
    line(far,2,.060)
    line(near,2,.065)
    line([far[-1]]+right_edge+[near[-1]],2,.036)
    line([near[0]]+left_edge+[far[0]],2,.036)
    for lo,hi in ((0,2),(3,5),(7,8),(9,10)):
        line(far[lo:hi+1],3,.023)
    for lo,hi in ((1,2),(5,6),(8,10)):
        line(near[lo:hi+1],3,.019)
    if abs(point(right,0,0)[0]-point(left,0,0)[0])<32:
        # At distance both lips can round to the same scanline; keep a broken
        # dark opening below the ember line in this smallest perspective pose.
        a,b=point(side(.17),0,0); c,e=point(side(.76),0,0)
        draw.line((a,b+1,c,e+1),fill=1)
    # A few detached embers sit below the far shelf. Keep the center open.
    for at,z in ((.26,.21),(.60,-.12),(.83,.17)):
        a,b=point(side(at),0,half*z)
        if abs(point(side(at+.08),0,half*z)[0]-a)>1:
            draw.line((a,b,a+1,b),fill=2)
    # Hairline fractures split off the hot far edge; avoid the safe lanes.
    for i in (2,5,8):
        x,_,z=far[i]
        w=(right-left)*.042
        line([(x,0,z),(x+w*.43,0,z+.10),(x+w,0,z+.17),(x+w*1.24,0,z+.28)],2,.020)


def root_buds(draw, point, line, path, indexes):
    # Barbed, alternating growths along the dorsal ridge, with light just on their tips.
    for j,i in enumerate(indexes):
        x,h,z=path[i]
        hand=-1 if j%2 else 1
        tri=[(x-.045,h,z),(x+.045,h,z),(x+.105*hand,h+.13,z-.028)]
        draw.polygon([point(*p) for p in tri],fill=1)
        line([tri[1],tri[2]],2,.024)


def draw_partial_hazard(draw, point, line, kind, lanes, length):
    left, right = LANE_BOUNDS[lanes]
    if kind=="rift":
        draw_rift(draw,point,line,left,right,length)
        return

    if kind=="creeper":
        # An asphalt root climbs from the shoulder and frays before the clear lane.
        root=[(-1.33,.024,.38),(-1.08,.078,.23),(-.84,.14,.07),
              (-.65,.08,.16),(-.44,.10,.27),(-.27,.18,.08),
              (-.10,.068,-.01),(.06,.11,-.13),(.21,.042,.01)]
        line(root,1,.135)
        line([(x,h+.033,z) for x,h,z in root],2,.049)
        for index, direction in ((2,1),(3,-1),(5,1),(7,-1)):
            x,h,z=root[index]
            line([(x,h,z),(min(right,x+.13),.075,z+.20*direction),
                  (min(right,x+.23),.02,z+.36*direction)],1,.051)
        root_buds(draw,point,line,root,(2,5,7))
        line(root[4:6],3,.032)
        return

    # One bank anchors the hanging growth. The other end hangs over the
    # divider with an open corridor beside it.
    trunk=[(-1.57,0,.56),(-1.30,.22,.44),(-1.43,.57,.27),
           (-1.25,.84,.19),(-1.05,.91,.09),(-.85,.80,.03)]
    canopy=[(-1.12,.84,.14),(-.88,.73,.04),(-.68,.58,-.03),
            (-.50,.52,-.06),(-.32,.59,.01),(-.15,.57,.05),
            (.02,.64,.11),(.18,.51,.15),(.20,.42,.13)]
    knot=[(-1.37,.49,.25),(-1.13,.55,.12),(-.90,.67,.02),(-.70,.69,.06),
          (-.52,.48,.10),(-.32,.46,.12),(-.12,.53,.17),(.05,.59,.16),
          (.16,.49,.21)]
    for growth, width in ((trunk,.147),(canopy,.110),(knot,.085)):
        line(growth,1,width)
        line([(x,h+.026,z) for x,h,z in growth],2,width*.43)
    for index in (2,4,6):
        x,h,z=canopy[index]
        line([(x,h,z),(x+.05,h-.14,z+.04),(x-.03,h-.23,z+.06)],1,.056)
        line([(x,h+.05,z),(x+.07,h+.12,z+.03)],3,.020)
    root_buds(draw,point,line,knot,(2,5,7))


def draw_hazard(ground, attrs, kind, ahead, lanes=7, length=1):
    depth = FOOT_Z + ahead * WORLD_PER_DISTANCE
    mask = Image.new("L", ground.size)
    draw = ImageDraw.Draw(mask)

    def point(x, height=0, z=0):
        scale = FOCAL / max(.12, depth+z)
        return round(80+x*scale), round(HORIZON+(HEIGHT-height)*scale)-56

    def line(points, ink, width):
        draw.line([point(*p) for p in points], fill=ink,
                  width=max(1, round(width*FOCAL/max(.12, depth))))

    if lanes != 7:
        draw_partial_hazard(draw,point,line,kind,lanes,length)
    elif kind == "rift":
        draw_rift(draw,point,line,-1.10,1.10,1)
    elif kind == "creeper":
        path = [(-1.23,.035,.26),(-1.01,.065,.20),(-.79,.15,.06),(-.62,.09,.16),
                (-.47,.061,.27),(-.24,.13,.11),(-.08,.069,-.02),(.13,.087,-.13),
                (.33,.19,.03),(.53,.087,-.12),(.77,.095,.02),(1.01,.083,.16),
                (1.23,.021,.18)]
        line(path,1,.14)
        line([(x,h+.033,z) for x,h,z in path],2,.052)
        for i,direction in ((2,-1),(4,1),(7,-1),(9,1),(11,-1)):
            x,h,z=path[i]
            line([(x,h,z),(x+.12,.08,z+direction*.19),
                  (x+.24,.025,z+direction*.40)],1,.062)
            line([(x,h+.028,z),(x+.12,.10,z+direction*.19)],2,.025)
        root_buds(draw,point,line,path,(2,5,8,10))
        for i in (2,5,8,9):
            line(path[i:i+2],3,.018)
    else:
        # The arch is a knot of asymmetric growth, rooted at different depths
        # on both banks. Crossed tendrils hang down into Eddie's line of travel.
        left=[(-1.58,0,.65),(-1.27,.21,.51),(-1.44,.54,.33),(-1.26,.81,.20),
              (-1.03,.91,.12),(-.86,.80,.04),(-.72,.68,.04)]
        right=[(1.58,0,-.15),(1.29,.27,.00),(1.46,.47,.24),(1.27,.62,.38),
               (1.37,.94,.46),(1.07,1.02,.33),(.84,.77,.19)]
        bridge=[(-1.14,.85,.14),(-.91,.76,.03),(-.68,.59,-.01),(-.52,.56,-.05),
                (-.31,.52,-.07),(-.08,.58,.01),(.17,.47,-.02),(.39,.51,-.02),
                (.61,.65,.10),(.78,.64,.16),(1.05,.82,.26),(1.32,.84,.43)]
        loop=[(-1.37,.44,.25),(-1.03,.53,.09),(-.79,.69,.07),(-.56,.64,.12),
              (-.41,.50,.13),(-.18,.48,.12),(.04,.52,.15),(.27,.59,.17),
              (.51,.53,.23),(.72,.66,.27),(.98,.73,.30),(1.36,.69,.38)]
        for path in (left,right,loop,bridge):
            line(path,1,.157 if path in (left,right) else .120)
            line([(x,h+.028,z) for x,h,z in path],2,.065)
        for path in (
            [(-1.37,.52,.31),(-1.60,.51,.33),(-1.75,.63,.44)],
            [(1.31,.32,.12),(1.66,.39,.09),(1.83,.52,.06)],
            [(-.91,.76,.03),(-.95,1.02,.04),(-1.08,1.15,.10)],
            [(1.07,1.02,.33),(.97,1.23,.36),(1.09,1.37,.41)],
            [(-.68,.59,-.01),(-.62,.48,-.06),(-.68,.36,-.10)],
            [(-.31,.52,-.07),(-.28,.36,-.04),(-.37,.29,.02)],
            [(.17,.47,-.02),(.22,.37,.03),(.15,.29,.13)],
            [(.61,.65,.10),(.67,.46,.08),(.78,.43,.04)],
        ):
            line(path,1,.058)
            line(path[:2],2,.024)
        for i in (2,5,8):
            x,h,z=bridge[i]
            tassel=[(x,h,z),(x+.045,h-.10,z-.03),(x+.018,h-.20,z-.06),
                    (x-.040,h-.23,z-.03),(x-.065,h-.19,z-.01)]
            line(tassel,1,.072)
            line(tassel[:3],2,.033)
        for p in (left[2:4],right[4:6],bridge[2:4],bridge[5:7],bridge[8:10],loop[5:7]):
            line([(x,h+.058,z) for x,h,z in p],3,.020)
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
            attrs[idx] = 2 if kind == "rift" else 6
            for y in range(y0, y0+8):
                for x in range(x0, x0+8):
                    ink = mask.getpixel((x, y))
                    original = ground.getpixel((x, y))
                    if attrs[idx] == 6 and original == 3 and not ink:
                        # Keep a dim curb underneath the root's four-color tile.
                        original = 2
                    result.putpixel((x,y), ink or (1,1,0,2)[original])
    return result, attrs


def packed_frame(image, attrs, mirror):
    tiles, lookup = [], {}
    ids, marked = [0]*220, [0]*220
    # Keep rift lips and the road in full fidelity. Any overflow is confined
    # to less distinct ground textures on the shoulders.
    for i in sorted(range(220),key=lambda i: {2:0,6:0,4:1,5:2}[attrs[i]]):
        y,x=divmod(i,20)
        pixels=tile(image,x*8,y*8)
        if pixels not in lookup:
            if len(tiles)>=144:
                needle=int.from_bytes(pixels,"big")
                pixels=min(lookup,key=lambda k:(int.from_bytes(k,"big")^needle).bit_count())
            else:
                idx=len(tiles)
                tiles.append(pixels)
                for pattern,flags in mirrored_tiles(pixels):
                    lookup[pattern]=(idx,flags)
        idx,flags=lookup[pixels]
        ids[i]=(idx+128)&255
        marked[i]=attrs[i]|flags
    bits=b"".join(tiles)
    attrs=marked
    record = bits + pack_rows(ids) + pack_rows(attrs) + pack_rows([a+8 for a in attrs])
    if mirror:
        def reverse_rows(values):
            return [v for row in range(11) for v in values[row*20:row*20+20][::-1]]
        record += pack_rows(reverse_rows(ids))
        mirrored = [a ^ 32 for a in reverse_rows(attrs)]
        record += pack_rows(mirrored) + pack_rows([a+8 for a in mirrored])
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


def lot_tile_table(cells, atlas, palettes):
    lookup = {}
    dynamic = []
    def register(bits, number, bank):
        for pattern, flip in mirrored_tiles(bits):
            lookup.setdefault(pattern, (number, bank | flip))

    for n, bits in enumerate(atlas):
        register(bits, 16+n if n<56 else 16+n-56, 0 if n<56 else 8)

    def keep(bits):
        if bits not in lookup:
            register(bits, (128+len(dynamic)) & 255, 128)
            dynamic.append(bits)

    counts = Counter((bits, pal) for bits, pal, _ in cells if bits is not None)
    # Keep the physical sign lettering verbatim, including tiles at its edges.
    for bits, _, lettering in cells:
        if lettering:
            keep(bits)
    if len(dynamic)>144:
        raise ValueError("Landmark lettering exceeds the moving tile page")
    needed = {min(p for p,_ in mirrored_tiles(bits)) for bits,_ in counts if bits not in lookup}
    if len(needed)+len(dynamic)<=144:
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
    while len(dynamic)<144:
        key=max(best,key=lambda k:best[k][0]*counts[k]**.5)
        if not best[key][0]:
            break
        bits=key[0]
        keep(bits)
        consider(p for p,_ in mirrored_tiles(bits))
    return dynamic, {key:lookup[match] for key,(_,match) in best.items()}


def pack_landmark(full, sky, atlas, palettes, signs):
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
            palette=min(options,key=lambda q:sum(n*costs[q][c][0] for n,c in histogram))
            mono=cell.point([costs[palette][c][1] for c in range(32)]+[0]*224)
            lettering=any(x<right and x+8>left and y<bottom and y+8>top
                          for left,top,right,bottom in signs)
            cells.append((tile(mono,0,0),palette,lettering))
    dynamic, mapping = lot_tile_table(cells,atlas,palettes)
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
    return len(tiles),record


def cgb_color(rgb):
    r, g, b = rgb
    return (r>>3) | ((g>>3)<<5) | ((b>>3)<<10)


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
    if len(banks)+5 > json.loads((ROOT/"build.json").read_text())["romBanks"]:
        raise ValueError(f"Road assets require {len(banks)+5} ROM banks")
    for index, (name, data) in enumerate(zip(names, banks)):
        bank_file(name, data, index+5)
    symbols = ["fh_panorama", "fh_sky_routes", *names]
    with header.open("w") as out:
        out.write("/* Generated by tools/build_road.py. */\n")
        for name in symbols:
            out.write(f"BANKREF_EXTERN({name})\nextern const uint8_t {name}[];\n")
        for label in dict.fromkeys(label for label, *_ in descriptors):
            index = next(i for i, row in enumerate(descriptors) if row[0] == label)
            out.write(f"#define ROAD_{label.upper()} {index}u\n")
        out.write(f"#define TURN_ARC_LENGTH {bank_path(TURN_ENTRY)[1]}u\n")
        out.write(f"#define PARTIAL_POSES {len(PARTIAL_DISTANCES)}u\n")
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
        bank=int(name.rsplit("_",1)[1])+5
        prefix=f"#pragma bank {bank}\n#include <gb/gb.h>\nBANKREF({name})\n"
        if path.exists() and path.read_text().startswith(prefix):
            path.unlink()
    return len(banks)


def build():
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
        "static const palette_color_t vine_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in VINE) + "};\n" +
        "static const palette_color_t building_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BUILDING) + "};\n" +
        "static const palette_color_t brick_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in BRICK) + "};\n" +
        "static const palette_color_t welcome_colors[] = {" +
        ",".join(str(cgb_color(p)) for p in WELCOME) + "};\n"
    )
    views = []
    straight = [road_frame("straight", s) for s in range(12)]
    for img, attrs in straight:
        views.append(("straight", *packed_frame(img, attrs, False)))
    for s in range(TURN_ENTRY+1):
        views.append(("approach", *packed_frame(*road_frame("approach", s), True)))
    for s in range(1, 17):
        views.append(("turn", *packed_frame(*road_frame("turn", s, TURN_ENTRY), True)))
    for kind in ("rift", "vine", "creeper"):
        for d in range(FAR, NEAR-1, -STEP):
            ground, attrs = straight[((-d)%36)//3]
            views.append((kind, *packed_frame(*draw_hazard(ground, attrs, kind, d), False)))
    for length in (1,2,3):
        for lanes in (1,2,3):
            for d in PARTIAL_DISTANCES:
                ground,attrs=straight[((-d)%36)//3]
                img,colors=draw_hazard(ground,attrs,"rift",d,lanes,length)
                views.append(("partial_rift",*packed_frame(img,colors,lanes!=2)))
    for kind in ("vine","creeper"):
        for d in PARTIAL_DISTANCES:
            ground,attrs=straight[((-d)%36)//3]
            img,colors=draw_hazard(ground,attrs,kind,d,3)
            views.append(("partial_vine",*packed_frame(img,colors,True)))
    lot_palettes = palettes.copy()
    lot_palettes[8:12] = BUILDING
    # Match the surrounding skyline at the three fixed opening encounters.
    for kind, district in enumerate((0, 0, 7, 6)):
        lot_palettes[24:28] = WELCOME if kind==0 else BRICK
        for progress in range(0,181,6):
            ground,attrs=straight[(progress%36)//3]
            backdrop=vistas[district]
            full=scene_base(backdrop,ground,attrs)
            signs=draw_landmark(full,kind,progress)
            views.append(("landmark",*pack_landmark(full,backdrop,atlas,lot_palettes,signs)))
    banks = write_views(views, "road_frames.h")
    print(f"{len(views)} road, bank and hazard views in {banks} ROM banks")


if __name__ == "__main__":
    build()

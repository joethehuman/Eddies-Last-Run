"""Encode a native road cel using CGB tile palettes and sparse, transparent OBJ accents."""

from functools import lru_cache
from itertools import combinations

import numpy as np
from PIL import Image

from road_geometry import GROUND, VERGE, tile

# HUD slots 3 and 7 are available again below the 16-pixel HUD band.
MIXED_SLOTS = (2, 3, 6, 7)


def tile_rows(pixels):
    return np.asarray(pixels).reshape(11,8,20,8).transpose(0,2,1,3).reshape(220,64)


def screen_rows(tiles):
    return tiles.reshape(11,20,8,8).transpose(0,2,1,3).reshape(88,160)


@lru_cache(None)
def palette_choices(inks):
    colors = tuple(dict.fromkeys((*GROUND, *VERGE, *inks)))
    floors = [[colors.index(c) for c in p] for p in (GROUND, VERGE)]
    choices = list(combinations(range(len(colors)), 4))
    masks = np.array([sum(1<<c for c in p) for p in choices])
    resident = [choices.index(tuple(sorted(p))) for p in floors]
    return colors, np.array(floors), np.array(choices), masks, resident


def pack_accents(pixels, reverse, canopy=False):
    """Stagger the empty rows of each 8×16 object away from the runner and flock."""
    yy, xx = np.nonzero(pixels)
    points = set(zip(xx.tolist(), yy.tolist()))
    pieces = []
    while points:
        x = max(p[0] for p in points)-7 if reverse else min(p[0] for p in points)
        column = [(a,b) for a,b in points if x<=a<x+8]
        y = min(b for _,b in column)
        kept = [(a,b) for a,b in column if b<y+16]
        pieces.append((x, kept, max(b for _,b in kept)-15, y))
        points.difference_update(kept)

    # Heights are in road-relative coordinates, padded for partly offscreen objects.
    baseline = np.zeros(120, dtype=int)
    baseline[16:48] = 2
    baseline[48:84] = 4
    baseline[84:104] = 5
    if canopy:
        # LCD rows 103..118 carry three slide pieces, then four.
        # Steer accents away from both reserved shadow slots even
        # though the current shadow cel only uses one of them.
        baseline[103-40:119-40] = 6
        baseline[119-40:128-40] = 7
        baseline[128-40:135-40] = 9
        baseline[135-40:144-40] = 5
    usage = baseline.copy()
    tops = []
    for _,_,first,last in pieces:
        top = last
        usage[top+16:top+32] += 1
        tops.append(top)
    for _ in range(3):
        for i,(_,_,first,last) in enumerate(pieces):
            top = tops[i]
            usage[top+16:top+32] -= 1
            # A prefix sum scores every legal origin, including partly offscreen padding.
            costs = np.zeros_like(usage)
            costs[16:104] = 4**usage[16:104]
            sums = np.r_[0,costs.cumsum()]
            starts = np.arange(first,last+1)+16
            top = first + int(np.argmin(sums[starts+16]-sums[starts]))
            usage[top+16:top+32] += 1
            tops[i] = top
    load = usage[16:104]
    score = (int(max(load)), int(np.sum(4**load)), len(pieces))
    return score, [(x,top,kept) for (x,kept,*_),top in zip(pieces,tops)]


def draw_hazard(ground, attrs, mask, inks, pavement=None, canopy=False):
    """Preserve every exposed pavement pixel and every ink in the authored cel."""
    colors, floors, choices, bits, resident = palette_choices(inks)
    cover = tile_rows(mask)
    touched = np.flatnonzero(cover.any(axis=1))
    blank = ((0,0,0),)*20
    if not len(touched):
        return ground, attrs, set(), [], blank

    original = tile_rows(ground)
    floor_pixels = floors[np.array(attrs)[touched,None]-4, original[touched]]
    dyes = np.array([0, *(colors.index(c) for c in inks)])
    target = np.where(cover[touched], dyes[cover[touched]], floor_pixels)
    counts = np.stack([(target==c).sum(axis=1) for c in range(len(colors))], axis=1)
    color_bits = 1<<np.arange(len(colors))
    missing = ((counts>0) @ color_bits)[None,:] & ~bits[:,None]
    absent = (bits[:,None] & color_bits)==0
    # Favor tiles that fit entirely in the BG, then fewer individual OBJ pixels.
    costs = (missing!=0)*80 + absent.astype(int) @ counts.T
    if pavement is not None:
        # Moving asphalt and stripe pixels must stay in the background.
        # A static transparent accent cannot stand in for a moving pixel.
        versions = np.where(cover[touched], target, pavement[:, touched])
        moving = (versions != target).any(axis=0)
        required = np.bitwise_or.reduce(color_bits[versions] * moving, axis=(0, 2))
        costs[(bits[:,None] & required) != required] = 5000
    if canopy:
        # Slide pixels span x=33..127 and y=109..128, including a lane
        # change. Give these mixed cells one asphalt pen (zero) and
        # three opaque vine pens. Spare pavement marks stay in OBJ
        # behind the runner, so only the painted strands occlude Eddie.
        front = ((touched%20>=4) & (touched%20<16) &
                 (touched//20>=6) & (touched//20<=9))
        strand = (colors.index(GROUND[2]), *dyes[1:])
        fixed = int(np.flatnonzero(bits == sum(1<<c for c in strand))[0])
        costs[:,front] = 5000
        costs[fixed,front] = 0
    importance = 1+(touched//20>=4)
    options = {}
    for obj in combinations(range(len(colors)), 3):
        obj_bits = sum(1<<i for i in obj)
        cost = np.where((missing & ~obj_bits)==0, costs, 5000)*importance
        selected = [fixed] if canopy else []
        base = cost[resident+selected].min(axis=0)
        for _ in MIXED_SLOTS[len(selected):]:
            i = int(np.argmin(np.minimum(cost,base).sum(axis=1)))
            selected.append(i)
            base = np.minimum(base,cost[i])
        for j in range(int(canopy),len(selected)):
            base = cost[resident+selected[:j]+selected[j+1:]].min(axis=0)
            selected[j] = int(np.argmin(np.minimum(cost,base).sum(axis=1)))
        slots = resident+selected
        winners = cost[slots].argmin(axis=0)
        errors = cost[slots][winners,np.arange(len(touched))]
        if errors.max()>=5000:
            continue
        gaps = missing[np.array(slots)[winners],np.arange(len(touched))]
        key = gaps.tobytes()
        score = int(errors.sum())
        if key not in options or score<options[key][0]:
            options[key] = (score, obj, selected, winners, gaps)
    if not options:
        raise ValueError("Cannot reproduce all native obstacle and terrain inks")

    best = None
    candidates = sorted(options.values(), key=lambda o:o[0])
    for _,obj,selected,winners,gaps in candidates if pavement is not None else candidates[:8]:
        accents = np.zeros_like(original)
        for i,c in enumerate(obj, 1):
            accents[touched] += ((target==c) & ((gaps[:,None] & (1<<c))!=0))*np.uint8(i)
        pixels = screen_rows(accents)
        for reverse in (False, True):
            score, positions = pack_accents(pixels, reverse, canopy)
            if pavement is not None:
                peak = max(sum(y <= line < y+16 for _,y,_ in positions) for line in range(88))
                if peak > 4:
                    continue
            if best is None or score<best[0]:
                best = score, positions, pixels, obj, selected, winners
    if best is None:
        raise ValueError("Cannot fit the long rift within four accents per line")
    _, positions, pixels, obj, selected, winners = best
    if canopy:
        for y in range(103,144):
            slide = 3 if y<119 else 4 if y<135 else 0
            live = slide + 3 + int(y>=128)  # close pursuer and ground shadow
            if live + sum(top+56<=y<top+72 for _,top,_ in positions)>10:
                raise ValueError(f"Hanging vine crowds the slide on row {y}")
    if any(sum(top<=row<top+16 for _,top,_ in positions)>10 for row in range(88)):
        raise ValueError("Obstacle exceeds the ten-object scanline limit")
    pieces = []
    for x,y,points in positions:
        part = Image.new("L",(8,16))
        for a,b in points:
            part.putpixel((a-x,b-y),int(pixels[b,a]))
        pieces.append((x,y,tile(part,0,0)+tile(part,0,8)))
    if len(pieces)>23:
        raise ValueError("Obstacle exceeds its available OAM entries")

    selected_colors = [tuple(p) for p in choices[selected]]
    if canopy:
        selected_colors[0] = strand
    table = np.array([*floors, *selected_colors])
    rgb = np.asarray(colors)
    # Approximation is only the underpaint beneath an opaque, exact OBJ pixel.
    remap = np.array([((rgb[:,None]-rgb[p])**2).sum(axis=2).argmin(axis=1)
                      for p in table])
    output = original.copy()
    output[touched] = remap[winners[:,None], target]
    attributes = np.array(attrs)
    attributes[touched] = np.array([4,5,*MIXED_SLOTS])[winners]
    if canopy:
        # Any remaining OBJ marks must be exposed asphalt under pen zero.
        output[touched[front]] = cover[touched[front]]
        attributes[touched[front]] |= 256  # Temporary flag until bank assignment.
    palette = [colors[c] for p in selected_colors for c in p]+[(0,0,0)]+[colors[c] for c in obj]
    return Image.fromarray(screen_rows(output)), attributes.tolist(), set(touched.tolist()), pieces, palette

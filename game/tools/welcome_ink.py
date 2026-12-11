"""Pack only Welcome sign pixels that do not fit their background tile."""

from collections import Counter
from PIL import Image

# The chase and shadow only draw in the lower playfield. Their OBJ palettes
# cover the sign until line 98, then switch back before either actor appears.
OBJ_INKS = ((24, 25, 26), (25, 26, 27))
OBJ_SLOTS = (3, 5)
# The sign has its own lot. Slot 2 can carry both dark treeline inks and
# its two dark enamels along the silhouette.
MIXED_INKS = {2: (4, 5, 24, 25), 3: (20, 21, 22, 24), 7: (21, 24, 25, 26)}


def pack_cell(cell, base, colors, costs, accent, x, y):
    """Keep the baseline exterior; fit the sign to BG plus transparent OBJ ink."""
    values = cell.tobytes()
    targets = {c: colors[c] if 24 <= c <= 27 else colors[base*4+costs[base][c][1]]
               for c in set(values)}
    options = {base: colors[4*base:4*base+4]}
    # Skyline palette zero changes with lightning. Keep it on its original cells.
    if base != 0:
        options.update({slot: [colors[c] for c in inks] for slot, inks in MIXED_INKS.items()})
    counts = Counter(values)
    best = None
    for slot, inks in options.items():
        missing = {c for c, color in targets.items() if color not in inks}
        if any(c < 24 or c > 27 for c in missing):
            continue
        cost = sum(counts[c] for c in missing)
        if best is None or cost < best[0]:
            best = (cost, slot, inks, missing)
    _, slot, inks, missing = best
    mono = Image.new("L", (8, 8))
    encoded = []
    for i, c in enumerate(values):
        if c in missing:
            accent[x+i%8, y+i//8] = c
            # This pixel is entirely covered by an object. Preserve the native
            # baseline underneath if possible (including behind moving actors).
            encoded.append(costs[base][c][1] if slot == base else 0)
        else:
            encoded.append(inks.index(targets[c]))
    mono.putdata(encoded)
    return mono,slot


def candidate(points, flip, rise, weight, anchor_y=False):
    remaining = {(flip*x,rise*y): ink for (x,y),ink in points.items()}
    rows = Counter()
    pieces = []
    while remaining:
        x,y = min(remaining,key=lambda pt:pt[::-1]) if anchor_y else min(remaining)
        column = [(a,b,c) for (a,b),c in remaining.items() if x<=a<x+8]
        best = None
        for top in range(y-15,y+1):
            for palette,inks in enumerate(OBJ_INKS):
                if remaining[x,y] not in inks:
                    continue
                covered = [(a,b) for a,b,c in column if top<=b<top+16 and c in inks]
                load = sum(2**rows[row] for row in range(top,top+16))
                score = len(covered)/(1+weight*load)
                if best is None or score>best[0]:
                    best = score,top,palette,covered
        _,top,palette,covered = best
        left = x if flip==1 else -x-7
        screen_y = top if rise==1 else -top-15
        image = Image.new("L",(8,16))
        for a,b in covered:
            c = remaining.pop((a,b))
            image.putpixel((flip*a-left,rise*b-screen_y),OBJ_INKS[palette].index(c)+1)
        rows.update(range(top,top+16))
        pieces.append((left,screen_y,OBJ_SLOTS[palette],image))
    return max(rows.values(),default=0),pieces


def pack_welcome(cells, points, full, atlas, limit, tile, mirrored_tiles):
    if not points:
        return cells,[]
    if max(y for x,y in points)>=98:
        raise ValueError("Welcome ink crosses the chase palette split")
    # A centered sign uses many more transparent sky-edge pixels. Try a
    # top-to-bottom cover first; the other orders handle the close-up silhouette.
    orders=[(1,1,.05,True)]+[(x,y,w,a) for a in (False,True) for x in (1,-1)
                            for y in (1,-1) for w in (.001,.008,.025,.05,.12,.2,.4,.7,1.5)]
    for order in orders:
        peak,pieces=candidate(points,*order)
        if peak>6 or len(pieces)>23:
            continue
        for extend in (False,True):
            accent=points.copy()
            objects=object_tiles(pieces,accent,full,tile,extend)
            pairs=[bits for _,_,_,bits in objects]
            fitted=cells.copy()
            fit_covered_tiles(fitted,accent,atlas,pairs,mirrored_tiles)
            known=set(atlas)
            for pair in pairs:
                for bits in (pair[:16],pair[16:]):
                    known.update(pattern for pattern,_ in mirrored_tiles(bits))
            needed={min(pattern for pattern,_ in mirrored_tiles(bits))
                    for bits,_,_ in fitted if bits is not None and bits not in known}
            if 2*len(objects)+len(needed)<=limit:
                return fitted,objects
    raise ValueError("Welcome frame cannot preserve all background tiles within its OBJ budget")


def object_tiles(pieces,points,full,tile,extend):
    # A sign pixel inside a piece already on this scanline can also be
    # carried by that piece. This frees its BG ink bits for exact tile reuse.
    pieces=[(x,y,slot,image.copy()) for x,y,slot,image in pieces]
    for x,y,slot,image in pieces if extend else ():
        inks=OBJ_INKS[OBJ_SLOTS.index(slot)]
        for sy in range(max(16-y,0),min(98-y,16)):
            for sx in range(max(-x,0),min(160-x,8)):
                c=full.getpixel((x+sx,y+sy))
                if c in inks:
                    image.putpixel((sx,sy),inks.index(c)+1)
                    points[x+sx,y+sy]=c
    return [(x,y,palette,tile(im,0,0)+tile(im,0,8)) for x,y,palette,im in pieces]


def fit_covered_tiles(cells, accent, atlas, pairs, mirrored_tiles):
    """Pixels drawn by an opaque sign OBJ can reuse any BG ink underneath."""
    masks = {}
    for x,y in accent:
        index = y//8*20+x//8
        masked = masks.setdefault(index, bytearray(16))
        bit = 128>>(x%8)
        masked[2*(y%8)] |= bit
        masked[2*(y%8)+1] |= bit

    known = dict.fromkeys(atlas)
    def add(bits):
        for pattern,_ in mirrored_tiles(bits):
            known[pattern]=None
    for pair in pairs:
        add(pair[:16])
        add(pair[16:])
    for i,(bits,_,_) in enumerate(cells):
        if bits is not None and i not in masks:
            add(bits)
    groups=[]
    for i,blank in sorted(masks.items(),key=lambda item:sum(v.bit_count() for v in item[1])):
        bits,slot,keep = cells[i]
        if bits is None:  # Actual district sky is restored to this cell at runtime.
            continue
        mask = ~int.from_bytes(blank,"big") & ((1<<128)-1)
        target = int.from_bytes(bits,"big") & mask
        match = next((p for p in known if int.from_bytes(p,"big") & mask == target),None)
        if match is not None:
            cells[i]=(match,slot,keep)
            continue
        for group in groups:
            for (v,flip),(m,_) in zip(mirrored_tiles(bits),mirrored_tiles(mask.to_bytes(16,"big"))):
                aligned_mask=int.from_bytes(m,"big")
                value=int.from_bytes(v,"big") & aligned_mask
                if (value^group[0]) & aligned_mask & group[1]:
                    continue
                group[0] |= value
                group[1] |= aligned_mask
                group[2].append((i,flip))
                break
            else:
                continue
            break
        else:
            groups.append([target,mask,[(i,0)]])
    for value,_,members in groups:
        variants={flip:v for v,flip in mirrored_tiles(value.to_bytes(16,"big"))}
        for i,flip in members:
            _,slot,keep=cells[i]
            cells[i]=(variants[flip],slot,keep)

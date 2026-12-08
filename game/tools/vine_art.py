"""Place hand-authored native indexed ink along the two vine obstacle silhouettes."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

SOURCE = Path(__file__).resolve().parents[1] / "art" / "vine-inks.png"


@lru_cache(maxsize=1)
def vine_inks():
    atlas = Image.open(SOURCE)
    if (atlas.mode != "P" or atlas.size != (72,24)
            or atlas.info.get("transparency") != 0 or atlas.getextrema() != (0,3)):
        raise ValueError("Vine brush atlas must be 72×24 indexed and use zero for transparency")
    pal = atlas.getpalette()
    stamps = []
    for i in range(12):
        x,y=i%6*12,i//6*12
        tile=atlas.crop((x,y,x+12,y+12))
        stamps.append([(a-5,b-5,tile.getpixel((a,b))) for a in range(12) for b in range(12)
                       if tile.getpixel((a,b))])
    return stamps, tuple(tuple(pal[i:i+3]) for i in (3,6,9))


# These are projected anchor points, not raster samples from the generation.
# The floor vine's branches stay low; the suspended center never reaches the road.
LOW = (
    (-1.32,.024,.30),(-1.10,.051,.22),(-.93,.102,.14),(-.75,.15,.12),
    (-.61,.13,.10),(-.43,.081,.08),(-.28,.061,.10),(-.10,.085,.19),
    (.04,.134,.19),(.24,.151,.14),(.39,.112,.08),(.53,.068,.05),
    (.73,.071,.07),(.92,.126,.12),(1.08,.10,.22),(1.28,.02,.29),
)
LOW_SHORT = LOW[:8] + ((.01,.109,.17),(.12,.13,.15),(.20,.071,.13))
ARCH = (
    (-1.72,0,.60),(-1.54,.10,.48),(-1.40,.21,.39),(-1.26,.47,.24),(-1.08,.72,.14),
    (-.91,.83,.10),(-.73,.78,.075),(-.48,.64,.035),(-.26,.57,.015),
    (-.01,.58,.03),(.22,.65,.06),(.48,.67,.10),(.69,.63,.14),
    (.87,.70,.20),(1.01,.80,.29),(1.16,.76,.36),(1.31,.58,.39),
    (1.43,.31,.31),(1.55,.12,.24),(1.73,0,.14),
)
ARCH_SHORT = ARCH[:10] + ((.10,.61,.06),(.19,.663,.09))

LOW_BRAID = (
    (-1.24,.040,.15),(-1.02,.081,.13),(-.83,.088,.11),(-.63,.079,.02),
    (-.45,.057,.055),(-.26,.08,.12),(-.1,.126,.18),(.08,.14,.22),
    (.26,.099,.17),(.45,.049,.07),(.65,.05,.03),(.85,.068,.05),
    (1.06,.091,.14),(1.28,.038,.20),
)
ARCH_BRAID = (
    (-1.50,0,.37),(-1.37,.28,.27),(-1.19,.57,.16),(-.97,.64,.10),
    (-.72,.64,.085),(-.48,.68,.09),(-.21,.65,.075),(.04,.58,.05),
    (.23,.55,.04),(.47,.58,.105),(.74,.64,.14),(1.02,.71,.25),
    (1.24,.67,.29),(1.39,.44,.24),(1.52,.19,.17),
)


def paint_vine(mask, project, depth, focal, low, partial):
    stamps, _ = vine_inks()
    width,height=mask.size
    right_edge = min(width, project(.23,0,.06)[0]+1) if partial else width
    scale = focal/max(.12,depth)
    px=mask.load()

    def place(x,y,index, dim=False, highlight=False):
        for dx,dy,c in stamps[index]:
            p,q=x+dx,y+dy
            if 0<=p<right_edge and 0<=q<height:
                if highlight and (px[p,q] != 2 or c != 3):
                    continue
                px[p,q]=1 if dim else c

    def samples(path):
        # Paint at every pixel of the projected line using native brushes.
        # Iterating coordinate lines is not scaling or painting from a raster.
        # Keep strokes bounded to the viewport even at the final camera pose.
        dots=Image.new("1",mask.size)
        ImageDraw.Draw(dots).line([project(*pt) for pt in path],fill=1)
        box=dots.getbbox()
        if box is None:
            return
        pts=dots.load()
        for y in range(box[1],box[3]):
            for x in range(box[0],min(right_edge,box[2])):
                if pts[x,y]:
                    yield x,y

    def stroke(path, weight, dim=False, light=False):
        diam=scale*weight
        brush=sum(diam>=v for v in (1.9,3.5,5.2,7.2,9.2))
        if light:
            brush=6+min(2,int(scale>=44)+int(scale>=95))
        # Paint the silhouette first; second pass restores its upper ink so
        # an overlapping stroke cannot leave accidental black seams.
        coords=list(samples(path))
        for x,y in coords:
            place(x,y,brush,dim,light)
        if not (dim or light or brush==0):
            for x,y in coords:
                for dx,dy,c in stamps[brush]:
                    p,q=x+dx,y+dy
                    if c==2 and 0<=p<right_edge and 0<=q<height and px[p,q]:
                        px[p,q]=2

    def ribbon(path, width, crest, lift):
        stroke(path,width,dim=True)
        # A narrow inner ribbon follows the top of the dark body.
        # Keeping the outer brush in shadow gives both ropes an actual edge.
        stroke([(x,h+lift,z) for x,h,z in path],crest)

    def vein(path, girth=.056):
        # Smaller brushes at the end leave tapered tips, not disconnected dots.
        for j in range(len(path)-1):
            width=girth*(1-j*.62/(len(path)-1))
            stroke(path[j:j+2],width)

    def wrist(x,h,z,hand):
        # Both forks are continuous with the shoulder tendril. The tile mixer
        # paints them in existing verge colors rather than tinting their floor.
        vein([(x,h,z),(x+hand*.16,.043,z-.10),(x+hand*.31,.019,z-.24),
              (x+hand*.47,.008,z-.24)],.062)
        vein([(x+hand*.15,.044,z-.09),(x+hand*.22,.027,z+.025),
              (x+hand*.37,.010,z+.12)],.033)

    if low:
        stem = LOW_SHORT if partial else LOW
        braid = LOW_BRAID[:9] if partial else LOW_BRAID
        for i,b,t in [(2,-1,-1),(4,1,1),(6,-1,-1),(8,-1,1)] + ([] if partial else [(10,1,-1),(13,1,1)]):
            x,h,z=stem[i]
            vein([(x,h*.83,z),(x+b*.065,.058,z+t*.065),
                  (x+b*.15,.038,z+t*.17),(x+b*.22,.018,z+t*.20)],.062)
        wrist(*stem[0],-1)
        if not partial: wrist(*stem[-1],1)
        ribbon(braid,.076,.042,.009)
        ribbon(stem,.133,.076,.013)
        if scale >= 25:
            # Cross the crest with short diagonal ribs, leaving open gaps.
            for j in ((2,3,6,7,8) if partial else (2,3,6,7,9,11,13)):
                x,h,z=stem[j]
                stroke([(x-.024,h+.021,z+.020),(x+.037,h-.007,z-.017)],.022,light=True)
            for j in ((3,8) if partial else (3,8,13)):
                x,h,z=stem[j]
                vein([(x,h,z),(x+.040,h+.076,z+.03),(x+.103,h+.075,z+.08)],.040)
        for a,b in [(2,4),(7,9)] + ([] if partial else [(12,14)]):
            stroke([(x,h+.015,z) for x,h,z in stem[a:b]],.027,light=True)
    else:
        stem=ARCH_SHORT if partial else ARCH
        braid=ARCH_BRAID[:8]+((.13,.551,.085),) if partial else ARCH_BRAID
        # Small attached hook at the partial tip, and one on the full arch.
        curl = ([(.135,.620,.075),(.184,.555,.075),(.163,.482,.080),
                  (.091,.450,.080),(.041,.491,.075),(.069,.529,.075)]
                if partial else
                [(1.29,.600,.36),(1.26,.48,.30),(1.18,.38,.24),
                 (1.04,.353,.22),(.953,.406,.22),(.961,.486,.23)])
        wrist(*stem[0],-1)
        if not partial: wrist(*stem[-1],1)
        vein(curl,.089)
        if scale>=20:
            for j,side,drop in ((6,-1,.17),(8,1,.13)) + (() if partial else ((11,1,.17),(13,-1,.14))):
                x,h,z=stem[j]
                vein([(x,h-.005,z),(x+side*.059,h-drop*.51,z+.03),
                      (x+side*.041,h-drop,z+.06),(x-side*.027,h-drop-.015,z+.045)],.065)
            for j,hand in ((3,-1),(5,-1)) + (() if partial else ((14,1),(16,1))):
                x,h,z=stem[j]
                vein([(x,h,z),(x+hand*.12,h+.066,z+.018),
                      (x+hand*.218,h+.128,z+.068),(x+hand*.175,h+.183,z+.092)],.067)
        ribbon(braid,.108,.051,.011)
        ribbon(stem,.155,.089,.017)
        for a,b in [(4,6),(7,10)] + ([] if partial else [(11,13),(14,16)]):
            stroke([(x,h+.017,z) for x,h,z in stem[a:b]],.024,light=True)
        if scale>=27:
            for j in ((3,5,6,8) if partial else (3,5,6,8,10,11,13,15,17)):
                x,h,z=stem[j]
                stroke([(x-.026,h+.024,z+.018),(x+.044,h-.017,z-.016)],.025,light=True)

    # Coarse projection can leave a tip or a glint disjoint; discard islands,
    # retaining border-clipped trunks and every physically joined detail.
    unseen={(x,y) for y in range(height) for x in range(right_edge) if px[x,y]}
    while unseen:
        first=unseen.pop()
        joined=[first]
        for x,y in joined:
            for q in ((x-1,y),(x+1,y),(x,y-1),(x,y+1),
                      (x-1,y-1),(x-1,y+1),(x+1,y-1),(x+1,y+1)):
                if q in unseen:
                    unseen.remove(q)
                    joined.append(q)
        if len(joined)<=3 and not any(x in (0,width-1) or y in (0,height-1) for x,y in joined):
            for x,y in joined:
                px[x,y]=0

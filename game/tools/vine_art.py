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
    (-1.57,0,.48),(-1.40,.21,.39),(-1.26,.47,.24),(-1.08,.72,.14),
    (-.91,.83,.10),(-.73,.78,.075),(-.48,.64,.035),(-.26,.57,.015),
    (-.01,.58,.03),(.22,.65,.06),(.48,.67,.10),(.69,.63,.14),
    (.87,.70,.20),(1.01,.80,.29),(1.16,.76,.36),(1.31,.58,.39),
    (1.43,.31,.31),(1.60,0,.27),
)
ARCH_SHORT = ARCH[:9] + ((.10,.61,.06),(.19,.663,.09))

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
                if highlight and (px[p,q] == 0 or c != 3):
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

    if low:
        stem = LOW_SHORT if partial else LOW
        braid = LOW_BRAID[:8] if partial else LOW_BRAID
        # The rear braid passes behind the raised part at its crossover.
        stroke([(x,0.,z-.035) for x,_,z in stem], .105, dim=True)
        for i,b in [(2,-1),(5,1),(7,-1)] + ([] if partial else [(10,1),(13,1)]):
            x,h,z=stem[i]
            stroke([(x,h*.74,z),(x+b*.13,.036,z-.10),(x+b*.21,.021,z-.19)],.049)
        ribbon(braid,.100,.059,.012)
        ribbon(stem,.144,.093,.019)
        for a,b in [(2,4),(7,9)] + ([] if partial else [(12,14)]):
            path=[(x,h+.039,z) for x,h,z in stem[a:b]]
            stroke(path,.030,light=True)
    else:
        stem=ARCH_SHORT if partial else ARCH
        braid=ARCH_BRAID[:8]+((.13,.551,.085),) if partial else ARCH_BRAID
        # A hooked terminal on the half arch; a longer curl on the full
        # arch stays near the far shoulder, away from Eddie's duck passage.
        curl = ([(.135,.620,.075),(.174,.555,.075),(.158,.474,.080),
                  (.078,.428,.080),(.002,.464,.075),(.014,.531,.075),(.061,.537,.075)]
                if partial else
                [(1.29,.600,.36),(1.26,.48,.30),(1.18,.38,.24),
                 (1.04,.353,.22),(.953,.406,.22),(.961,.486,.23),(1.028,.519,.23)])
        ribbon(curl,.107,.058,.012)
        ribbon(braid,.124,.068,.015)
        ribbon(stem,.175,.110,.023)
        if scale>=23:
            brush=9+int(scale>=42)+int(scale>=62)
            for i in ((5,) if partial else (5,8,12)):
                x,h,z=stem[i]
                p,q=project(x,h-.045,z)
                place(p,q,brush if i==8 else max(9,brush-1))
        for a,b in [(3,5),(7,10)] + ([] if partial else [(12,15)]):
            path=[(x,h+.048,z) for x,h,z in stem[a:b]]
            stroke(path,.030,light=True)

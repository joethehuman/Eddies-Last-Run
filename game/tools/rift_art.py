"""Place native lip pixels within the existing projected rift footprint."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

SOURCE = Path(__file__).resolve().parents[1] / "art" / "rift-lips.png"


@lru_cache(maxsize=1)
def rift_inks():
    atlas = Image.open(SOURCE)
    if (atlas.size != (32, 64) or atlas.mode != "P" or
            atlas.info.get("transparency") != 0 or atlas.getextrema() != (0, 3)):
        raise ValueError("Rift lips must be a 32×64 indexed PNG with slot zero transparent")
    colors = atlas.getpalette()
    return atlas, tuple(tuple(colors[i:i+3]) for i in (3, 6, 9))


def paint_rift(mask, point, left, right, length, world_per_distance):
    # This is the pre-existing lane and collision footprint in world space.
    # Keep the edge anchors exactly; only the ink inside the mask changes.
    stations = (0, .10, .18, .29, .37, .51, .58, .70, .79, .91, 1)
    breaks = (.01, .110, .045, -.105, -.050, .135, .044, -.090, -.012, .110, .014)
    half = 4 * world_per_distance * length
    far = [(left+f*(right-left), 0, half+z) for f,z in zip(stations,breaks)]
    near = [(left+f*(right-left), 0, -half+z+(.041 if i%3==1 else -.023))
            for i,(f,z) in enumerate(zip(stations,breaks))]
    right_edge = [(right-.035,0,half*.46), (right-.008,0,half*.12), (right-.042,0,-half*.30)]
    left_edge = [(left+.028,0,-half*.47), (left+.005,0,half*.01), (left+.044,0,half*.58)]
    outline = far + right_edge + near[::-1] + left_edge
    ImageDraw.Draw(mask).polygon([point(*p) for p in outline],fill=1)
    bounds = mask.getbbox()
    if bounds is None:
        return

    # Four independently hand-placed bands at their original pixel size.
    # Projection positions the silhouettes; no image or brush is scaled.
    atlas, _ = rift_inks()
    x0,y0,x1,y1 = bounds
    projected_width = point(right,0,0)[0]-point(left,0,0)[0]
    sample = 0 if projected_width<19 else 1 if projected_width<42 else 2 if projected_width<82 else 3
    bank = sample*8
    px = mask.load()
    footprint = mask.copy().load()
    if length > 1:
        # A dim, two-to-three-pixel sidewall inside longer trenches, never
        # enough to read as pavement and never across the safe dividing line.
        wall = max(1,min(3,projected_width//19))
        for y in range(y0+2,y1-2):
            xs = [x for x in range(x0,x1) if footprint[x,y]]
            if len(xs)>=8:
                for d in range(wall-((y-y0)//3&1)):
                    px[xs[d],y] = 2

    for x in range(x0,x1):
        ys = [y for y in range(y0,y1) if footprint[x,y]]
        if not ys:
            continue
        top,bottom = ys[0],ys[-1]
        depth = bottom-top+1
        # Keep a continuous dark opening between the two lips. At far
        # distance the dark pixel wins over decoration if they overlap.
        cap = min(7, max(1,(depth-1)*2//5))
        u = (x-point(left,0,0)[0]) % 32
        for row in range(cap):
            y = top+row
            if footprint[x,y] and (depth>1 or sample==0):
                ink = atlas.getpixel((u, bank+row))
                if ink:
                    px[x,y]=ink
            y = bottom-row
            if footprint[x,y] and depth>=4:
                ink = atlas.getpixel(((u+7)%32, 32+bank+row))
                # The warmer near edge lives on a single inward step.
                if ink:
                    px[x,y]=ink

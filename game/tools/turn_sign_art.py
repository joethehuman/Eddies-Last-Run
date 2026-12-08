"""Read the authored indexed sign cels and select one for the road camera."""

from functools import lru_cache
from pathlib import Path

from PIL import Image

SOURCE = Path(__file__).resolve().parents[1] / "art" / "turn-sign.png"
# The three arrow cels are drawn individually. The camera only projects
# their existing indexed inks; it does not use the generated reference.
CELS = ((0, 0, 13, 5), (0, 5, 29, 14), (0, 14, 61, 33))
INKS = ((18, 21, 33), (41, 33, 49), (112, 120, 130), (253, 200, 104))


@lru_cache(maxsize=1)
def turn_cels():
    art = Image.open(SOURCE)
    if art.mode != "P" or art.size != (61, 33) or art.getextrema() != (0, 3):
        raise ValueError("Turn sign source must remain 61 × 33 and indexed")
    palette = art.getpalette()
    if tuple(palette[:12]) != tuple(v for ink in INKS for v in ink):
        raise ValueError("Turn sign palette order must be dark, shadow, gray, amber")
    return tuple(art.crop(box).load() for box in CELS)


def paint_turn_sign(pixels, mask, camera, bounds):
    """Project the hand-drawn arrow and keep the gray inline exactly one pixel."""
    ca, sa, cx, dz, focal, horizon, eye = camera
    left, bottom, right, top = bounds
    # Determine detail by screen-space size, before near-plane/viewport clipping.
    near_depth = max(.12, dz * ca - (.34-cx)*sa)
    projected_height = focal*(top-bottom)/near_depth
    size = 0 if projected_height < 7 else 1 if projected_height < 13 else 2
    source = turn_cels()[size]
    x0,y0,x1,y1 = CELS[size]
    width,height = x1-x0,y1-y0
    marked = mask.load()
    x0,y0,x1,y1 = mask.getbbox() or (0,0,0,0)
    full_border = y1-y0 >= 7 and projected_height >= 7

    def uv(x,y):
        t=(x-80)/focal
        q=ca+t*sa
        if abs(q)<1e-7:
            return -1., -1.
        dx=dz*(t*ca-sa)/q
        depth=dz*ca-dx*sa
        if depth < .12:
            return -1., -1.
        h=eye-(y+56-horizon)*depth/focal
        return (cx+dx-left)/(right-left), (top-h)/(top-bottom)

    def inside(x,y):
        if 0<=x<160 and 0<=y<88:
            return bool(marked[x,y])
        u,v=uv(x,y)
        return 0<=u<=1 and 0<=v<=1

    for y in range(y0,y1):
        for x in range(x0,x1):
            if not marked[x,y]:
                continue
            u,v=uv(x,y)
            col=max(0,min(width-1,int(u*width)))
            row=max(0,min(height-1,int(v*height)))
            # Keep a dark padded rim on the arrow at all sizes. Only the
            # contact edge can be gray, never the inside of the plaque.
            edge=not all(inside(x+a,y+b) for a,b in ((-1,0),(1,0),(0,-1),(0,1)))
            # The sky layer occludes a few top pixels on the approach.
            # Close the visible outline there once there is room for both
            # the border and the signal; don't frame a distant one-line cue.
            if full_border and (edge or y==0):
                ink=2
            elif source[col,row]==3:
                ink=3
            else:
                ink=0
            pixels[x,y]=ink

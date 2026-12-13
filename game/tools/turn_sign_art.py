"""Fit a hand-pixeled arrow to the visible plaque without warping its shape."""

from functools import lru_cache
from pathlib import Path

from PIL import Image

SOURCE = Path(__file__).resolve().parents[1] / "art" / "turn-sign.png"
INKS = ((18, 21, 33), (41, 33, 49), (112, 120, 130), (253, 200, 104))
HEIGHTS = tuple(range(3, 26, 2))
WIDTH = 32


@lru_cache(maxsize=1)
def arrow_rows():
    """Read authored native spans. Never sample them through the camera."""
    art = Image.open(SOURCE)
    if art.mode != "P" or art.size != (WIDTH, sum(HEIGHTS)):
        raise ValueError("Turn sign source must be 32 × 168 indexed")
    if tuple(art.getpalette()[:12]) != tuple(v for ink in INKS for v in ink):
        raise ValueError("Turn sign source has the wrong palette")
    cels={}
    offset=0
    for height in HEIGHTS:
        rows=[]
        for y in range(offset,offset+height):
            xs=[x for x in range(WIDTH) if art.getpixel((x,y))==3]
            if not xs or len(xs)!=xs[-1]-xs[0]+1:
                raise ValueError("Arrow rows must be one unbroken span")
            rows.append((xs[0],xs[-1]))
        if rows!=rows[::-1] or [x for x,_ in rows] != [
                abs(i-height//2) for i in range(height)]:
            raise ValueError("Arrowhead must have symmetric one-pixel steps")
        cels[height]=rows
        offset+=height
    return cels


def paint_turn_sign(pixels, mask, corners, endpoints=None):
    """Keep the board in perspective; lay a symmetric glyph over its face."""
    if not (box := mask.getbbox()):
        return
    x0,y0,x1,y1=box
    projected_left=min(x for x,y in corners)
    projected_right=max(x for x,y in corners)
    span=projected_right-projected_left+1
    margin=max(1,min(10,round(span*.11)))
    left,right=endpoints or (projected_left+margin,projected_right-margin)
    middle=(y0+y1-1)//2
    marked=mask.load()
    border=set()
    for y in range(y0,y1):
        for x in range(x0,x1):
            if not marked[x,y]:
                continue
            edge=any(0<=a<160 and 0<=b<88 and not marked[a,b]
                     for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
            if y1-y0>=7 and (edge or y==0):
                border.add((x,y))
                pixels[x,y]=2
            else:
                pixels[x,y]=0
    cels=arrow_rows()
    for height in reversed(HEIGHTS):
        # Leave comfortable padding for the silhouette. No partial height
        # arrows while the plaque is still behind the skyline.
        if height>max(3,round((y1-y0)*.70)) or height>y1-y0:
            continue
        shape=cels[height]
        head=max(r for l,r in shape if r<WIDTH-1)
        if right-left < head+2:
            continue
        for tail_trim in range(0,max(1,min(13,span//5))):
            for shift in (0,-1,1,-2,2):
                start=left+shift
                end=right+shift-tail_trim
                if start<0 or start>=160 or end-start < head+2:
                    continue
                for dy in (0,-1,1,-2,2,-3,3,-4,4):
                    top=middle-height//2+dy
                    if top<y0 or top+height>y1:
                        continue
                    rows=[(start+l,min(159,end if r==WIDTH-1 else start+r))
                          for l,r in shape]
                    if all(marked[x,top+j] and (x,top+j) not in border
                           for j,(a,b) in enumerate(rows) for x in range(a,b+1)):
                        for j,(a,b) in enumerate(rows):
                            for x in range(a,b+1):
                                pixels[x,top+j]=3
                        return

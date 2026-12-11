"""Native roadside elevations. Draw each distance on its final pixel grid.

The inboard wall and the eye line are the two datums. Place every jamb,
lintel and roof edge relative to those lines. Resizing a finished bitmap
would repeatedly drop and restore one-pixel windows and braces.
"""
from functools import lru_cache

from PIL import Image, ImageDraw

from build_roadside import ART, LOTS, source

NAMES = ("tower","school","lab","house","trailer","ranch","warm_trailer")
# Width at 100 pixels of lateral travel, measured from the road center.
WIDTH = (74, 120, 125, 98, 120, 118, 124)
DARK, WALL, TRIM, LIGHT = 1, 2, 3, 4
EYE = 54
FAR = 3
FIRST = 16
LAST = 80
CELL = (104, 40)


@lru_cache(None)
def lettering(subject):
    row = {"tower":0, "school":2, "lab":3}[subject]
    ink = source("type/Small sign type").crop((0,6*row,40,6*row+5))
    return ink.crop(ink.getbbox()).point([0]+[255]*255,"L")


@lru_cache(None)
def distant(subject, depth):
    """Complete skyline silhouettes, before the 16-unit elevation fits."""
    if depth >= 10:
        return elevation(subject, depth)
    width = round(depth * WIDTH[NAMES.index(subject)] / 100)
    im = Image.new("P", CELL)
    d = ImageDraw.Draw(im)
    left = 0 if subject in ("tower", "lab", "ranch") else CELL[0] - width
    right = left + width - 1
    mid = (left + right) // 2
    # While the inside edge is within two tiles of center, the ground
    # cells can belong to a distant obstacle. Stay in the skyline there.
    eye = EYE - 40 - (depth < 8)
    base = eye + round(depth * (.37 if subject == "tower" else .27))
    if depth < 8:
        base = min(15, base)
    # Roof and foot are separate anchors. Crossing the skyline/road
    # boundary must never drag the roof a pixel back down with the base.
    peak = EYE - 40 - max(1, round(depth * .26))
    roof = EYE - 40 - max(1, round(depth * .17))
    # Use only the middle tones on the horizon. Lights resolve once
    # there is room for an individual window and its surrounding wall.
    lit = LIGHT if depth >= 8 else TRIM
    if subject == "tower":
        d.line((left+1, eye, left, base), TRIM)
        d.line((right-1, eye, right, base), TRIM)
        if width >= 6:
            d.line((left+1, eye+1, right-1, base-1), TRIM)
            d.line((right-1, eye+1, left+1, base-1), TRIM)
        d.rectangle((left, roof, right, eye+1), WALL)
        d.polygon([(left, roof), (mid, peak), (right, roof)], TRIM)
        d.line((left, eye, right, eye), lit)
    else:
        d.rectangle((left, eye, right, base), WALL)
        if subject in ("school", "house"):
            span = width // 5 if subject == "school" else (width - 1) // 2
            d.polygon([(mid-span, eye), (mid, peak),
                       (min(mid+span, right), eye)], TRIM)
        else:
            d.rectangle((left+1, roof, right-1, eye), WALL)
            d.line((left+1, roof, right-1, roof), TRIM)
            if subject == "lab":
                d.line((mid, peak, mid, roof), TRIM)
        d.line((left, base, right, base), DARK)
        if width >= 6:
            d.line((mid, eye+1, mid, base), DARK)
        for x in (left+width//4, right-width//4):
            d.line((x, eye+1, min(x+width//8, right), max(eye+1, base-2)), lit)
        if subject == "school" and width >= 9:
            d.line((mid-1, eye-1, mid+1, eye-1), lit)
    return im


def elevation(subject, depth):
    """One left-shoulder elevation. The type is placed after mirroring."""
    width = round(depth * WIDTH[NAMES.index(subject)]/100)
    im = Image.new("P",CELL)
    d = ImageDraw.Draw(im)
    def x(u):
        return round((width-1)*u/100)
    def y(v):
        # Keep tips beneath the storm band as the roof exits the LCD.
        scale = min(depth,48) if v<0 else depth
        return EYE-40+round(v*scale/100)
    def rect(l,t,r,b,ink):
        d.rectangle((x(l),y(t),x(r),y(b)),ink)
    def line(a,b,c,e,ink):
        d.line((x(a),y(b),x(c),y(e)),ink)
    def poly(points,ink):
        d.polygon([(x(a),y(b)) for a,b in points],ink)
    def pane(l,t,r,b,ink=LIGHT):
        # A projecting dark frame never consumes the glass at small sizes.
        u,v,w,h=x(l),y(t),x(r),y(b)
        d.rectangle((u-1,v-1,w+1,h+1),DARK)
        d.rectangle((u,v,w,h),ink)
    def plate(left,right,center):
        # Hold the same sign band through the reveal of complete letters.
        text = lettering(subject)
        if subject in ("tower","lab"):
            text = text.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        l,r,cy = x(left),x(right),y(center)
        h = min(3,max(1,round(depth*.073)))
        d.rectangle((l,cy-h,r,cy+h),DARK)
        if r-l+1>=text.width and h>=2:
            # Reveal the complete glyphs at the first width that fits.
            d.rectangle((l,cy-3,r,cy+3),DARK)
            im.paste(LIGHT,((l+r+1-text.width)//2,cy-2),text)
        else:
            # At distance keep the lettering in a single muted band.
            d.line((l+1,cy,r-1,cy),TRIM)
            for pos in range(l+1,r,3):
                d.point((pos,cy),LIGHT)
    if subject=="tower":
        for a,b in ((21,7),(79,93)):
            line(a,5,b,36,DARK)
            # Offset in screen pixels to keep the diagonals parallel.
            d.line((x(a)+1,y(5),x(b)+1,y(36)),TRIM)
            if depth>=38:
                d.line((x(a)+2,y(5),x(b)+2,y(36)),DARK)
            rect(b-5,36,b+5,37,DARK)
        line(22,10,90,32,TRIM)
        line(78,10,10,32,TRIM)
        line(12,32,88,32,DARK)
        line(12,31,88,31,TRIM)
        poly([(6,-13),(94,-13),(89,6),(72,10),(28,10),(11,6)],DARK)
        rect(11,-12,89,5,WALL)
        line(12,6,86,6,TRIM)
        line(16,-12,16,4,LIGHT)
        poly([(0,-13),(48,-29),(55,-29),(100,-13)],DARK)
        poly([(10,-15),(48,-26),(84,-15)],TRIM)
        line(15,-15,45,-23,LIGHT)
        line(4,-11,95,-11,TRIM)
        line(13,-10,33,-10,LIGHT)
        line(18,7,78,7,TRIM)
        line(24,8,66,8,WALL)
        plate(7,93,-3)
    elif subject=="school":
        rect(2,-6,97,27,DARK)
        rect(4,-3,95,24,WALL)
        rect(6,-2,86,21,TRIM)
        rect(0,-8,99,-5,DARK)
        line(5,-7,91,-7,TRIM)
        for a in (9,22,69,81):
            pane(a,3,a+6,14)
        line(5,19,94,19,DARK)
        line(5,22,93,22,WALL)
        rect(34,-15,64,28,DARK)
        rect(36,-11,62,26,TRIM)
        poly([(29,-11),(48,-25),(52,-25),(69,-11)],DARK)
        line(36,-14,50,-22,LIGHT)
        line(51,-22,64,-14,TRIM)
        rect(39,2,59,24,DARK)
        rect(42,6,46,14,LIGHT)
        rect(52,6,56,14,LIGHT)
        line(49,16,49,23,TRIM)
        rect(32,25,66,26,LIGHT)
        plate(33,65,-7)
    elif subject=="lab":
        rect(2,-7,97,26,DARK)
        rect(4,-4,94,24,WALL)
        rect(2,-9,96,-8,TRIM)
        for a in (6,64):
            rect(a,-2,a+23,16,DARK)
            rect(a,1,a+23,5,TRIM)
            rect(a,10,a+23,14,LIGHT)
            for j in (7,16):
                line(a+j,0,a+j,14,DARK)
        rect(32,-15,60,27,DARK)
        rect(34,-13,58,24,TRIM)
        rect(36,-10,56,-4,WALL)
        rect(39,0,53,23,DARK)
        rect(41,4,45,13,LIGHT)
        rect(48,4,51,13,LIGHT)
        line(35,24,57,24,LIGHT)
        rect(66,-20,75,-10,DARK)
        rect(68,-17,73,-12,TRIM)
        line(39,-26,39,-16,TRIM)
        line(36,-22,42,-22,LIGHT)
        line(91,-2,91,23,DARK)
        rect(39,16,53,22,WALL)
        line(46,16,46,22,DARK)
        plate(60,91,19)
    elif subject in ("ranch","house"):
        rect(6,0,95,27,DARK)
        rect(9,2,92,24,WALL)
        rect(10,2,77,21,TRIM)
        rect(70,-19,78,-6,DARK)
        line(69,-19,80,-19,LIGHT)
        if subject=="house":
            poly([(0,0),(40,-29),(53,-29),(100,0)],DARK)
            poly([(10,-3),(41,-25),(73,-3)],TRIM)
            line(7,-3,41,-27,LIGHT)
            pane(38,-14,45,-8,WALL)
        else:
            poly([(0,0),(21,-14),(71,-14),(100,0)],DARK)
            poly([(8,-3),(22,-12),(65,-12),(79,-3)],WALL)
            line(68,-12,90,-3,TRIM)
        line(2,0,81,0,LIGHT)
        rect(19,3,36,24,DARK)
        rect(23,6,31,14,TRIM)
        pane(47,6,70,16)
        line(58,6,58,16,DARK)
        rect(83,6,87,15,DARK)
        line(9,19,77,19,DARK)
        line(13,2,13,21,LIGHT)
        line(75,2,75,21,LIGHT)
        rect(14,24,40,25,LIGHT)
    else:
        # Trailers keep the same wheel wells, flashing, window and side
        # door in every pose. The cool variant has a horizontal stripe.
        rect(68,-15,78,-9,DARK)
        rect(69,-14,76,-13,TRIM)
        poly([(0,0),(9,-8),(24,-11),(74,-11),(95,-6),(100,1),
              (100,22),(2,22)],DARK)
        poly([(4,1),(10,-6),(26,-9),(71,-9),(94,-4),(96,1),
              (96,19),(5,19)],WALL)
        line(10,-6,27,-9,TRIM)
        line(26,-9,70,-9,LIGHT)
        line(70,-9,94,-4,TRIM)
        rect(4,-2,96,0,TRIM)
        if subject=="trailer":
            rect(5,10,95,13,TRIM)
        rect(18,1,36,21,DARK)
        rect(21,3,33,19,WALL)
        rect(24,5,30,10,LIGHT)
        pane(48,4,75,13)
        line(61,4,61,13,DARK)
        rect(85,4,89,13,DARK)
        line(80,0,80,18,TRIM)
        line(8,18,95,18,TRIM)
        line(40,15,77,15,DARK)
        line(40,16,77,16,TRIM)
        if depth>=35:
            line(87,6,87,10,TRIM)
            line(49,4,74,4,TRIM)
            line(61,4,61,13,DARK)
        rect(17,21,37,22,LIGHT)
        rect(15,24,39,25,DARK)
        for a in (52,73):
            rect(a,21,a+8,25,DARK)
    if subject in ("tower","lab","ranch"):
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    aligned = Image.new("P",CELL)
    left,_,right,_=im.getbbox()
    dx = -left if subject in ("tower","lab","ranch") else CELL[0]-right
    aligned.paste(im,(dx,0))
    return aligned


def export():
    """One editable indexed strip per elevation, smallest to largest."""
    directory=ART/"roadside"/"passes"
    directory.mkdir(exist_ok=True)
    for name in NAMES:
        sheet=Image.new("P",(CELL[0]*13,CELL[1]*5))
        sheet.putpalette(source(LOTS[name][0]).getpalette())
        for i,depth in enumerate(range(FIRST,LAST+1)):
            sheet.paste(elevation(name,depth),((i%13)*CELL[0],(i//13)*CELL[1]))
        sheet.save(directory/(name+".png"),transparency=0)


if __name__=="__main__":
    export()

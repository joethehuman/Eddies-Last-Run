"""Place each native frontage on a roadside parcel in any district."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageDraw
from frontage_art import FAR, FIRST, LAST, CELL, distant

from build_roadside import LOTS, source
from road_geometry import HORIZON

class Frontage(NamedTuple):
    subject: str
    side: int
    mailbox: bool = False


# The seven shuffle entries follow the sign. A second ranch and house
# alternate on subsequent draws of the same subject (see route.c).
FRONTAGES = (
    Frontage("welcome", -1),
    Frontage("school", -1),
    Frontage("lab", 1),
    Frontage("warm_trailer", -1, mailbox=True),
    Frontage("tower", 1),
    Frontage("ranch", 1, mailbox=True),
    Frontage("trailer", -1),
    Frontage("house", 1, mailbox=True),
    Frontage("ranch", 1),
    Frontage("house", -1, mailbox=True),
)
WELCOME_LENGTH = 120
PASS_LENGTH = 144
WELCOME_STEP = 2

@lru_cache(None)
def town_sign():
    # Keep the backing and both inks in one native, unscaled inscription.
    plate = source("type/Small sign type").crop((0,30,38,42))
    return plate.point([25,24,25,26,27]+[0]*251)


def distant_type(d, mid, cy, width):
    """Two lines of enamel. Resolve the town name and overpaint together."""
    if width >= 34:
        # A three-pixel cap height bridges the gap to the native title.
        for dy, line in enumerate((
            "#.#.###.#....##..#..#.#.###",
            "#.#.##..#...#...#.#.###.##.",
            "###.###.###..##..#..#.#.###",
            "...........................",
            "#.#..#..#.#.#.#..#..#.#..##",
            "###.#.#.#.#.##...#..###..#.",
            "#.#.###.###.#.#..#..#.#.##.",
        )):
            for dx, ink in enumerate(line):
                if ink == "#":
                    d.point((mid-13+dx,cy-3+dy),26)
        d.line((mid-9,cy+3,mid+9,cy+1),27,width=2)
    else:
        span = (width-6)//2
        y = cy - max(1, width//12)
        for x in range(mid-span,mid+span,3):
            d.line((x,y,x+1,y),26)
            if width >= 22:
                d.point((x,y+1),26)
        if width >= 14:
            spread = round(width*.28)
            d.line((mid-spread,cy+1,mid+spread,cy+1),26)
            d.line((mid-spread+2,cy+1,mid+spread-2,cy+2),27)


def draw_welcome(image, progress):
    # Keep the lettering on a moving center, including the frame where
    # the full inscription fits. The center advances at least one pixel
    # per two-unit drawing and accelerates as the posts leave the screen.
    mid = 69 - progress//2 - round((progress/30)**2 + .019*max(0,progress-70)**2)
    width = 4 + round(progress * (1 - .002*progress))
    right = mid + width//2
    if right < 0:
        return []
    left = right-width+1
    cy = HORIZON + round((width-4)*.09)
    top = HORIZON - min(5, 1 + round((width-4)*.1))
    bottom = 2*cy - top
    foot = HORIZON + 3 + round((width-4)*.39)
    d = ImageDraw.Draw(image)
    post = width//20
    inset = round(width*.17)
    for x in (left+inset,right-inset):
        d.rectangle((x-post,bottom,x+post,foot),24)
        if post:
            d.rectangle((x-post+1,bottom,x+post-1,foot-1),26)
    if width < 10:
        d.rectangle((left,top,right,bottom),25)
        d.line((left,top,right,top),26)
        return []
    crest = round(width*.14)
    rise = min(3, width//10)
    for inset,ink in enumerate((24,26,25)):
        l,r,t,b = left+inset,right-inset,top+inset,bottom-inset
        d.rectangle((l,t+1,r,b-1),ink)
        d.rectangle((l+1,t,r-1,b),ink)
        d.polygon(((mid-crest-2,t),(mid-crest+2,t-rise),
                   (mid+crest-2,t-rise),(mid+crest+2,t)),ink)
    if width < 42:
        distant_type(d,mid,cy,width)
        return []
    letters = town_sign()
    l,t = mid-letters.width//2,cy-letters.height//2
    image.paste(letters,(l,t))
    return [(l,t,l+letters.width,t+letters.height)]


@lru_cache(None)
def strip(name):
    sheet=source("passes/"+name)
    if sheet.size != (13*CELL[0],5*CELL[1]):
        raise ValueError(f"{name}: expected 65 indexed elevations")
    ramp=LOTS[name][3]
    return sheet.point([0]+list(range(ramp,ramp+4))+[0]*251)


def mailbox(image,side,radius):
    # Keep flag, latch and post continuous even at five pixels across.
    u=round(radius*1.22)
    if u<24 or u>=80:
        return
    x=(80 if side>0 else 79)+side*u
    width=round(u*.19)
    y=54+round(u*.32)
    floor=54+round(u*.46)
    d=ImageDraw.Draw(image)
    def box(a,b,c,e,ink):
        left,right=sorted((x+side*a,x+side*c))
        d.rectangle((left,b,right,e),ink)
    stem=width//2
    if u<35:
        # Resolve the post before the box and its flag. Keep it three
        # tile columns outside center, clear of the projected pavement.
        half=(u-23)//3
        box(stem,y,stem,floor,24)
        if half:
            box(stem-half,y,stem+half,y+2,24)
            box(stem-half+1,y+1,stem+half-1,y+1,26)
        if u>=32:
            box(stem,y-1,stem+1,y,26)
        return
    box(stem-1,y,stem+1,floor,24)
    box(stem,y,stem,floor-1,26)
    h=width//2
    box(0,y+1,width,y+h,24)
    box(1,y,width-1,y+h,24)
    box(2,y+1,width-2,y+h-1,25)
    box(2,y+1,width-3,y+1,27)
    box(stem,y-2,stem,y+h-2,26)
    box(stem,y-2,stem+2,y-1,26)


def draw_landmark(image,kind,progress):
    if not kind:
        return draw_welcome(image,progress)
    lot=FRONTAGES[kind]
    # Project one complete elevation per step. Its inboard edge moves
    # away from the vanishing point as its footprint descends the verge.
    t=progress/(PASS_LENGTH-4)
    depth=FAR+(LAST-FAR)*(.64*t+.36*t*t)
    z=round(depth)
    if z>=LAST:
        return []
    w,h=CELL
    if z<FIRST:
        ramp=LOTS[lot.subject][3]
        pose=distant(lot.subject,z).point([0]+list(range(ramp,ramp+4))+[0]*251)
    else:
        row,col=divmod(z-FIRST,13)
        pose=strip(lot.subject).crop((col*w,row*h,(col+1)*w,(row+1)*h))
    if lot.subject=="house" and lot.side>0:
        pose=pose.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    # Select the drawing and its screen position independently. Rounding
    # a rounded elevation again produces holds followed by two-pixel hops.
    radius=8+depth if depth<FIRST else 24+(depth-FIRST)*.875
    x=80+round(radius) if lot.side>0 else 80-round(radius)-w
    image.paste(pose,(x,40),pose.point([0]+[255]*255,"L"))
    if lot.mailbox:
        mailbox(image,lot.side,radius)
    return []

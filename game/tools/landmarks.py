"""Place each native frontage on a single parcel of the district it belongs to."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageDraw
from frontage_art import FAR, FIRST, LAST, CELL, distant

from build_roadside import LOTS, source
from road_geometry import FOCAL, HEIGHT, HORIZON, WORLD_PER_DISTANCE

class Frontage(NamedTuple):
    subject: str
    side: int
    mailbox: bool = False


# The first eight lots establish each district. The second frontage appears
# across the street on a return visit or a long stretch of open road.
FRONTAGES = (
    Frontage("welcome", -1),
    Frontage("school", -1),
    Frontage("lab", 1),
    Frontage("warm_trailer", -1, mailbox=True),
    Frontage("tower", 1),
    Frontage("ranch", 1, mailbox=True),
    Frontage("trailer", -1),
    Frontage("house", 1, mailbox=True),
    Frontage("tower", 1),
    Frontage("house", 1, mailbox=True),
    Frontage("trailer", -1),
    Frontage("ranch", 1),
    Frontage("house", -1, mailbox=True),
    Frontage("warm_trailer", -1),
    Frontage("ranch", 1, mailbox=True),
    Frontage("trailer", -1),
    Frontage("house", -1, mailbox=True),  # Busy town entrance.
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
    # Grow from a distant road marker, leave time to read the inscription,
    # then accelerate off the left edge. Project both edges independently.
    if progress < 44:
        t = progress/44
        width = round(4 + 43*t)
        radius = round(8 + 13*t)
        cy = HORIZON + round(4*t)
        # Round the roof directly so the center moving down one pixel
        # never pulls the roof down during the approach.
        half = cy - (HORIZON - 1 - round(4*t))
        foot = HORIZON + 3 + round(16*t)
    else:
        remaining = 114-progress-52*max(0,1-progress/78)**1.25
        distance = 1.26*FOCAL/80 + remaining*WORLD_PER_DISTANCE
        radius = 1.26*FOCAL/distance
        width = round(radius*2.9)+7-round(radius)
        foot = round(HORIZON+HEIGHT*FOCAL/distance)
        cy = HORIZON+round(.17*radius)
        half = max(9,8+round((radius-19)*.13))
    right = 79-round(radius)
    if right < 0:
        return []
    left = right-width+1
    mid = (left+right)//2
    top, bottom = cy-half, cy+half
    d = ImageDraw.Draw(image)
    post = width//20 if progress<44 else max(2,round(.09*radius))
    inset = round(width*.17) if progress<44 else round(radius*.37)
    for x in (left+inset,right-inset):
        d.rectangle((x-post,bottom,x+post,foot),24)
        if post:
            d.rectangle((x-post+1,bottom,x+post-1,foot-1),26)
    if width < 10:
        d.rectangle((left,top,right,bottom),25)
        d.line((left,top,right,top),26)
        return []
    crest = round(width*.14) if progress<44 else round(.31*radius)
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


def mailbox(image,side,z):
    # Keep flag, latch and post continuous even at five pixels across.
    u=round(z*1.22)
    if u<32 or u>=80:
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
    if u<33:
        box(stem,y,stem,floor,24)
        box(0,y,width,y+2,24)
        box(1,y+1,width-1,y+1,26)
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
    z=round(FAR+(LAST-FAR)*(.64*t+.36*t*t))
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
    radius=8+z if z<FIRST else round(24+(z-FIRST)*.875)
    x=80+radius if lot.side>0 else 80-radius-w
    image.paste(pose,(x,40),pose.point([0]+[255]*255,"L"))
    if lot.mailbox:
        mailbox(image,lot.side,radius)
    return []

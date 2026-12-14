"""Place each native frontage on a roadside parcel in any district."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageDraw

from build_roadside import BUILDING, BRICK, LOTS, source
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
    # Move the road-facing edge down the verge. Blend into a constant
    # passing speed over 40 units, then let the far edge grow offscreen.
    # Round the near edge only once so width changes cannot shake it.
    approach = min(40, max(0, progress-40))
    right = round(70 - .18*progress - .011*approach**2 - .88*max(0, progress-80))
    width = 4 + round(progress * .90)
    left = right - width + 1
    mid = left + width//2
    if right < 0:
        return []
    cy = HORIZON + round((width-4)*.10 + max(0, progress-52)*.08)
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
    crest = max(3, round(width*.14))
    rise = min(3, width//10)
    for inset,ink in enumerate((24,26,25)):
        l,r,t,b = left+inset,right-inset,top+inset,bottom-inset
        d.rectangle((l,t+1,r,b-1),ink)
        d.rectangle((l+1,t,r-1,b),ink)
        end = mid - (width % 2 == 0)
        d.polygon(((mid-crest-2,t),(mid-crest+2,t-rise),
                   (end+crest-2,t-rise),(end+crest+2,t)),ink)
    if width < 44:
        distant_type(d,mid,cy,width)
        return []
    letters = town_sign()
    l,t = mid-letters.width//2,cy-letters.height//2
    image.paste(letters,(l,t))
    return [(l,t,l+letters.width,t+letters.height)]


@lru_cache(None)
def strip(name):
    sheet = source("streets/" + name)
    if sheet.size != (12*80, 12*48):
        raise ValueError(f"{name}: expected 144 indexed 80×48 elevations")
    ramp = 24 if name=="mailbox" else LOTS[name][3]
    colors = BUILDING if ramp==8 else BRICK
    if sheet.getpalette()[3:15] != [channel for rgb in colors for channel in rgb]:
        raise ValueError(f"{name}: incorrect native frontage palette")
    return sheet.point([0]+list(range(ramp,ramp+4))+[0]*251)


def draw_landmark(image,kind,progress):
    if not kind:
        return draw_welcome(image,progress)
    lot = FRONTAGES[kind]
    row,col = divmod(progress,12)
    box = col*80, row*48, (col+1)*80, (row+1)*48

    def place(name,mirror):
        cel = strip(name).crop(box)
        if mirror:
            cel = cel.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        image.paste(cel, (80 if lot.side>0 else 0, 40), cel.point([0]+[255]*255,"L"))

    place(lot.subject, lot.subject=="house" and lot.side>0)
    if lot.mailbox:
        place("mailbox", lot.side<0)
    return []

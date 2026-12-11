"""Place each native frontage on a single parcel of the district it belongs to."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageDraw
from frontage_art import FIRST, LAST, CELL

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
WELCOME_STEP = 3

@lru_cache(None)
def town_sign():
    # Keep the backing and both inks in one native, unscaled inscription.
    plate = source("type/Small sign type").crop((0,30,38,42))
    return plate.point([25,24,25,26,27]+[0]*251)


def draw_welcome(image, progress):
    remaining = 114-progress-52*max(0,1-progress/78)**1.25
    distance = 1.26*FOCAL/80 + remaining*WORLD_PER_DISTANCE
    radius = 1.26*FOCAL/distance
    right = 79-round(radius)
    if right < 0:
        return []
    # Anchor the post bottoms and lettering independently to the horizon.
    # Rounding a scaled plate, then subtracting its height, made the type
    # bounce as the camera crossed each intermediate pixel boundary.
    left = 80-round(radius*2.9)-7
    mid = (left+right)//2
    foot = round(HORIZON+HEIGHT*FOCAL/distance)
    cy = HORIZON+round(.17*radius)
    half = max(9,8+round((radius-19)*.13))
    top, bottom = cy-half, cy+half
    d = ImageDraw.Draw(image)
    post = max(2,round(.09*radius))
    inset = round(radius*.37)
    for x in (left+inset,right-inset):
        d.rectangle((x-post,bottom,x+post,foot),24)
        d.rectangle((x-post+1,bottom,x+post-1,foot-1),26)
    for inset,ink in enumerate((24,26,25)):
        l,r,t,b = left+inset,right-inset,top+inset,bottom-inset
        d.rectangle((l,t+1,r,b-1),ink)
        d.rectangle((l+1,t,r-1,b),ink)
        crest = round(.31*radius)
        d.polygon(((mid-crest-2,t),(mid-crest+2,t-3),
                   (mid+crest-2,t-3),(mid+crest+2,t)),ink)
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
    # Increasing radius drives the entire drawing. Even the outer edge
    # advances monotonically, without rounding a second camera transform.
    t=progress/(PASS_LENGTH-4)
    z=round(FIRST+(LAST-FIRST)*(.59*t+.41*t*t))
    if z>=LAST:
        return []
    row,col=divmod(z-FIRST,13)
    w,h=CELL
    pose=strip(lot.subject).crop((col*w,row*h,(col+1)*w,(row+1)*h))
    if lot.subject=="house" and lot.side>0:
        pose=pose.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    radius=round(24+(z-FIRST)*.875)
    x=80+radius if lot.side>0 else 80-radius-w
    if progress<10:
        # Clear the distant ridge before the street-level details appear.
        top,base=pose.getbbox()[1::2]
        hidden=round((base-top)*(10-progress)/10)
        pose=pose.crop((0,0,w,base-hidden))
    else:
        hidden=0
    image.paste(pose,(x,40+hidden),pose.point([0]+[255]*255,"L"))
    if lot.mailbox:
        mailbox(image,lot.side,radius)
    return []

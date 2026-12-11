"""Place each native frontage on a single parcel of the district it belongs to."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image

from build_roadside import LOTS, source
from road_geometry import FOCAL, HEIGHT, HORIZON, WORLD_PER_DISTANCE

class Frontage(NamedTuple):
    subject: str
    side: int
    setback: float
    scale: float
    mailbox: bool = False


# The first eight lots establish each district. The second frontage appears
# across the street on a return visit or a long stretch of open road.
FRONTAGES = (
    Frontage("welcome", -1, 1.26, 2.75),
    Frontage("school", -1, 2.41, 3.37),
    Frontage("lab", 1, 2.58, 3.07),
    Frontage("warm_trailer", -1, 2.12, 3.38, mailbox=True),
    Frontage("tower", 1, 2.68, 2.82),
    Frontage("ranch", 1, 2.43, 3.47, mailbox=True),
    Frontage("trailer", -1, 1.98, 3.08),
    Frontage("house", 1, 2.21, 3.23, mailbox=True),
    Frontage("tower", 1, 2.52, 2.82),
    Frontage("house", 1, 2.12, 3.20, mailbox=True),
    Frontage("trailer", -1, 2.14, 3.18),
    Frontage("ranch", 1, 2.50, 3.53),
    Frontage("house", -1, 2.34, 3.25, mailbox=True),
    Frontage("warm_trailer", -1, 2.19, 3.35),
    Frontage("ranch", 1, 2.46, 3.44, mailbox=True),
    Frontage("trailer", -1, 2.07, 3.12),
    Frontage("house", -1, 2.25, 3.22, mailbox=True),  # Busy town entrance.
)
WELCOME_LENGTH = 120
PASS_LENGTH = 144
WELCOME_STEP = 3

# Rectangles are exclusive at right and bottom. Paper and lettering use the
# four indices following transparency in each editable master.
PLATES = {
    "tower": ((11,20,44,27), 1, 4),
    "school": ((28,10,46,17), 1, 4),
    "lab": ((55,34,72,41), 2, 4),
}


@lru_cache(None)
def frontage(name, side):
    file, _, _, ramp = LOTS[name]
    if name == "welcome":
        ramp = 24
    master = source(file)
    approach = source("approach/"+file)
    plate = None
    transform = [0] + list(range(ramp, ramp+4)) + [0]*251
    near, far = master.point(transform), approach.point(transform)
    if name == "welcome":
        # The two nameplates contain the original town lettering under a separate
        # coat of paint. Always position whole native glyphs inside the enamel.
        bounds=(7,13,67,31)
        approach_bounds=(3,7,34,16)
        plate=(bounds,(near.crop(bounds),source("type/Town lettering").point(transform)),ramp+3,name)
        near.paste(ramp+1,bounds)
        far.paste(ramp+1,approach_bounds)
    elif name in PLATES:
        (l,t,r,b), paper, ink = PLATES[name]
        mask = master.crop((l,t,r,b)).point([255 if i == ink else 0 for i in range(256)], "L")
        near.paste(ramp+paper-1,(l,t,r,b))
        # The approach master already has a clear name panel at its own grid.
        if side > 0:
            l,r = master.width-r, master.width-l
        plate = ((l,t,r,b),mask,ramp+ink-1,name)
    # The right return of each native elevation faces a runner on its right.
    if side > 0:
        near = near.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        far = far.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return near,far,plate


@lru_cache(None)
def small_type(name):
    atlas = source("type/Small sign type")
    def word(row):
        strip = atlas.crop((0,6*row,atlas.width,6*row+5))
        mask = strip.point([0]+[255]*255,"L")
        return mask.crop(mask.getbbox())
    if name == "welcome":
        middle=atlas.crop((0,30,38,42)).point([25,24,25,26,27]+[0]*251)
        return middle,
    return (word({"tower":0,"school":2,"lab":3}[name]),)


# Seven native thumbnails on a 20x18 grid. Group the windows at this
# scale so that losing one sample cannot black out an entire facade.
HORIZON_CELS = ("tower","school","lab","house","trailer","ranch","warm_trailer")


@lru_cache(None)
def silhouette(name, side):
    i = HORIZON_CELS.index(name)
    cel = source("approach/Horizon").crop((20*i,0,20*i+20,18))
    cel = cel.crop(cel.getbbox())
    if side>0:
        cel = cel.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    ramp = LOTS[name][3]
    return cel.point([0]+list(range(ramp,ramp+4))+[0]*251)


def lettered_pose(near, far, plate, size):
    # Keep both cels registered to the near master's walls and foundation.
    # The distance drawing groups mullions, braces and porch rails by hand.
    shape = far if size[0] <= (near.width+far.width)//2 else near
    pose = shape.resize(size,Image.Resampling.NEAREST)
    if not plate:
        return pose,None
    (l,t,r,b), mask, ink, name = plate
    sx,sy = size[0]/near.width, size[1]/near.height
    w,h = max(1, round((r-l)*sx)), max(1, round((b-t)*sy))
    if name=="welcome":
        full,approach=mask
        middle,=small_type(name)
        for letters in (full,middle,approach):
            scale=min(w//letters.width,h//letters.height)
            if scale:
                glyphs=letters.resize((letters.width*scale,letters.height*scale),Image.Resampling.NEAREST)
                break
        else:
            raise ValueError("The first pose must fit the complete town lettering")
        x=round((l+r)*sx/2-glyphs.width/2)
        y=round((t+b)*sy/2-glyphs.height/2)
        pose.paste(glyphs,(x,y))
        return pose,(x,y,x+glyphs.width,y+glyphs.height)
    full = mask.crop(mask.getbbox())
    for letters in (full,*small_type(name)):
        scale = min(w//letters.width,h//letters.height)
        if scale:
            glyphs = letters.resize((letters.width*scale,letters.height*scale),Image.Resampling.NEAREST)
            break
    else:
        # Below reading distance keep the letter clusters inside their plate.
        letters = small_type(name)[-1]
        scale = min(w/letters.width,h/letters.height)
        glyphs = letters.resize((max(1,round(letters.width*scale)),max(1,round(letters.height*scale))),
                                Image.Resampling.BOX).point(lambda c: 255 if c>=106 else 0)
    x = round((l+r)*sx/2-glyphs.width/2)
    y = round((t+b)*sy/2-glyphs.height/2)
    bounds = (x,y,x+glyphs.width,y+glyphs.height)
    pose.paste(ink,bounds,glyphs)
    return pose,bounds


@lru_cache(None)
def mailbox_art(far, side):
    cel = source(("approach/" if far else "")+"Rural mailbox", ink_count=5)
    # The arched door is the right end of the master. Its painted rust flag
    # shares the brick ramp; the remaining metal and wood use the cool ramp.
    result = cel.point([0,8,9,10,11,26]+[0]*250)
    return result.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if side>0 else result


def draw_mailbox(image,side,progress):
    setback = 1.58
    depth = setback*FOCAL/80 + (55-progress)*WORLD_PER_DISTANCE
    if progress < 6 or depth <= 0:
        return
    inner = round(80+side*setback*FOCAL/depth)
    if not 0<inner<160:
        return
    scale = 1.95/depth
    w,h = max(1,round(18*scale)),max(1,round(20*scale))
    cel = mailbox_art(h<=15,side).resize((w,h),Image.Resampling.NEAREST)
    x = inner if side>0 else inner-w
    foot = round(HORIZON+HEIGHT*FOCAL/depth)
    image.paste(cel,(x,foot-cel.getbbox()[3]+1),cel.point([0]+[255]*255,"L"))


def draw_landmark(image, kind, progress):
    lot = FRONTAGES[kind]
    side = lot.side
    setback = lot.setback
    # Spend the first third at silhouette sizes. Ease into the original
    # near projection, with a continuous foot and inboard wall throughout.
    if kind == 0:
        # Start with the complete 37x25 approach cel. The old 15x5
        # fallback contained just the graffiti, without the town lettering.
        remaining = 114-progress-52*max(0,1-progress/78)**1.25
    else:
        t = max(0, (PASS_LENGTH-4-progress)/(PASS_LENGTH-4))
        remaining = 75*t + 190*t**5
    distance = setback*FOCAL/80 + remaining*WORLD_PER_DISTANCE
    inner = round(80+side*setback*FOCAL/distance)
    if not 0 < inner < 160:
        return []
    near,far,plate = frontage(lot.subject,side)
    scale = lot.scale/distance
    size = max(1,round(near.width*scale)), max(1,round(near.height*scale))
    if kind and size[0]<=far.width*2//3:
        pose = silhouette(lot.subject,side).resize(size,Image.Resampling.NEAREST)
        bounds = None
    else:
        pose,bounds = lettered_pose(near,far,plate,size)
    if lot.subject == "tower":
        # Preserve the thin steel legs against the shoulder. The lower
        # half of the source shares its shadow ink with the soil.
        legs = pose.crop((0,size[1]*3//5,*size))
        legs = legs.point([10 if i==9 else i for i in range(256)])
        pose.paste(legs,(0,size[1]*3//5))
    x = inner if side>0 else inner-size[0]
    foot = round(HORIZON+HEIGHT*FOCAL/distance)
    # The far roof first appears over the low earth bank. Its base settles
    # onto the projected shoulder before the facade reaches reading distance.
    top,base = pose.getbbox()[1::2]
    hidden = 0 if kind == 0 else round((base-top)*max(0,10-progress)/10)
    y = foot-base+1+hidden
    if hidden:
        pose = pose.crop((0,0,size[0],base-hidden))
    image.paste(pose,(x,y),pose.point([0]+[255]*255,mode="L"))
    if lot.mailbox:
        draw_mailbox(image,side,78-remaining)
    if not bounds:
        return []
    l,t,r,b = bounds
    if t >= pose.height:
        return []
    return [(x+l,y+t,x+r,y+min(b,pose.height))]

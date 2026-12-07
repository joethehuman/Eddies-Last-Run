"""Place the indexed roadside paintings in the road camera; letter their signs at native size."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw
from forest_hills_art import FONT, lettering
from road_geometry import HORIZON, FOCAL, HEIGHT

# Atlas cels face the incoming runner, with the nearest edge of the lot at left.
# Bounds also define the contact point at the base of each painting.
CELS = {
    "tower":   (0, 0, (13, 0, 81, 70)),
    "school":  (1, 0, (0, 8, 96, 70)),
    "lab":     (2, 0, (0, 2, 96, 71)),
    "welcome": (3, 0, (5, 16, 80, 69)),
    "house":   (0, 1, (0, 12, 92, 70)),
    "trailer": (1, 1, (0, 19, 92, 67)),
    "ranch":   (2, 1, (0, 24, 95, 70)),
}
# Sign face, paint, and typesettings from most descriptive to most compact.
# Coordinates are native atlas-cell pixels, before the lot is positioned or flipped.
SIGNS = {
    "tower": ((22, 20, 69, 28), 8, 11, (("HAWKINS",), ("H",))),
    "school": ((7, 27, 55, 44), 25, 27,
               (("HAWKINS", "MIDDLE SCHOOL"), ("HAWKINS", "MIDDLE", "SCHOOL"),
                ("MIDDLE", "SCHOOL"), ("SCHOOL",))),
    "lab": ((4, 51, 50, 64), 8, 11,
            (("HAWKINS LAB",), ("HAWKINS", "LAB"), ("LAB",))),
    "welcome": ((12, 26, 73, 47), 25, 27,
                (("WELCOME TO", "HAWKINS"), ("WELCOME", "TO HAWKINS"),
                 ("WELCOME", "TO", "HAWKINS"), ("HAWKINS",))),
}
# Each street is painted from back to front. Depths are shared with the pavement,
# so the feet of the buildings move towards the screen edges as the runner passes.
LOTS = (
    (("house", -1, 3.7, .95, 3.45), ("tower", 1, 1.42, .45, 3.45),
     ("welcome", -1, 1.24, .00, 4.35)),
    (("ranch", 1, 2.7, .85, 3.30), ("trailer", 1, 1.52, .25, 3.12),
     ("school", -1, 1.13, .00, 4.70)),
    (("trailer", -1, 3.25, .72, 3.0), ("house", -1, 1.48, .20, 3.25),
     ("lab", 1, 1.20, .00, 4.00)),
    (("ranch", -1, 3.80, 1.00, 3.15), ("house", 1, 1.34, .49, 3.65),
     ("trailer", -1, 1.29, .00, 3.95)),
)


@lru_cache(None)
def art(name, opening):
    col, row, (l, t, r, b) = CELS[name]
    with Image.open(Path(__file__).resolve().parents[1] / "art/roadside.png") as atlas:
        if atlas.mode != "P" or atlas.info.get("transparency") != 0 or atlas.size != (384, 144):
            raise ValueError("Export the 384×144 indexed roadside atlas with color zero transparent")
        cel=atlas.crop((96*col+l, 72*row+t, 96*col+r, 72*row+b))
        if opening:
            # The tower street shares its second architecture palette with
            # the town sign. Use the cool masonry ramp for the cottage behind it.
            cel=cel.point([i-8 if 32<=i<36 else i-16 if 24<=i<28 else i for i in range(256)])
        return cel


def letters(line):
    return sum(len(FONT[c][0])+1 for c in line)-1


def sign(image, name, box, side):
    bounds, paper, ink, settings = SIGNS[name]
    cel_left, cel_top, cel_right, cel_bottom = CELS[name][2]
    x, y, width, height = box
    u0, v0, u1, v1 = bounds
    scale_x = width / (cel_right-cel_left)
    scale_y = height / (cel_bottom-cel_top)
    start, end = round((u0-cel_left)*scale_x), round((u1-cel_left)*scale_x)
    left, right = (x+start, x+end) if side>0 else (x+width-end, x+width-start)
    top, bottom = y+round((v0-cel_top)*scale_y), y+round((v1-cel_top)*scale_y)
    if right<=0 or left>=160 or right<=left or bottom<=top:
        return
    inset=1 if right-left<45 else 2
    visible_left,visible_right=max(0,left)+inset,min(160,right)-inset
    available=visible_right-visible_left
    fits=[lines for lines in settings if max(map(letters,lines))<=right-left-2*inset
          and 6*len(lines)-1<=bottom-top]
    d=ImageDraw.Draw(image)
    d.rectangle((left,top,right-1,bottom-1),fill=paper)
    if not fits:
        # Below five pixels of type height, suggest the two lines of enamel
        # lettering without scaling a reversed or incomplete word.
        if right-left>=6 and bottom-top>=2:
            mid=(left+right)//2
            third=max(1,(right-left)//5)
            line_y=(top+bottom)//2
            d.line((mid-third,line_y-1,mid,line_y-1),fill=ink)
            d.line((mid+2,line_y-1,mid+third,line_y-1),fill=ink)
            if bottom-top>3:
                d.line((mid-third+1,line_y+1,mid+third-1,line_y+1),fill=ink)
        return
    # Keep the full name once it resolves. When the sign leaves the viewport
    # its last letters pass the edge along with the sign, instead of blinking off.
    spelled="".join(fits[0]).replace(" ","")
    full=[lines for lines in fits if "".join(lines).replace(" ","")==spelled]
    lines=next((lines for lines in full if max(map(letters,lines))<=available),full[0])
    widest=max(map(letters,lines))
    scale=2 if 2*widest+4<=available and (6*len(lines)-1)*2+2<=bottom-top else 1
    group=widest*scale
    center=(left+right)//2
    # Align toward the roadward end as the opposite end passes the frame.
    if side<0:
        center=min(right-inset-(group+1)//2, max(center,visible_left+group//2))
    else:
        center=max(left+inset+group//2, min(center,visible_right-(group+1)//2))
    sy=top+(bottom-top-(6*len(lines)-1)*scale)//2
    text_top=sy
    for line in lines:
        sx=center-letters(line)*scale//2
        lettering(d,sx,sy,line,ink,scale,spacing=scale)
        sy+=6*scale
    return center-group//2,text_top,center+(group+1)//2,sy-scale


def draw_landmark(image, kind, progress):
    signs=[]
    for name,side,setback,z,native_depth in LOTS[kind]:
        distance=10.6-progress*(10.8/180)+z
        if distance<=.45:
            continue
        inner=round(80+side*setback*FOCAL/distance)
        if inner<0 or inner>=160:
            continue
        source=art(name,kind==0)
        scale=native_depth/distance
        w,h=round(source.width*scale),round(source.height*scale)
        x=inner if side>0 else inner-w
        y=round(HORIZON+HEIGHT*FOCAL/distance)-h
        sprite=source.resize((w,h),Image.Resampling.NEAREST)
        if side<0:
            sprite=sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        image.paste(sprite,(x,y),sprite.point(lambda n: 255 if n else 0, mode="L"))
        if name in SIGNS:
            bounds=sign(image,name,(x,y,w,h),side)
            if bounds:
                signs.append(bounds)
    return signs

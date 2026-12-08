"""Project the approved indexed lot art without re-drawing any building."""
from functools import lru_cache
from pathlib import Path
from PIL import Image
from build_roadside import LOTS, source
from road_geometry import HORIZON, FOCAL, HEIGHT, WORLD_PER_DISTANCE

# These tight source-cell cuts contain only the actual letter pixels and their
# plain backplate. Mirrored buildings keep the authored type left-to-right.
LETTER_BOX={
    "tower":(13,20,43,27), "school":(14,11,32,18),
    "lab":(5,34,22,39), "welcome":(9,13,65,31),
}
# All letterforms come from the upright native plate. The welcome master
# has a double-size second line; recover its underlying single-pixel glyphs.
@lru_cache(None)
def plate_ink(name, opening, side):
    subject, box = art(name, opening, side)
    paper, ink = {"tower":(8,11), "school":(24,27), "lab":(9,11),
                  "welcome":(25,27)}[name]
    mask = subject.crop(box).point([255 if i == ink else 0 for i in range(256)], "L")
    if name == "welcome":
        top = mask.crop((0, 0, mask.width, 5))
        top = top.crop(top.getbbox())
        bottom = mask.crop((0, 8, mask.width, 18))
        bottom = bottom.crop(bottom.getbbox())
        bottom = bottom.resize((bottom.width//2, bottom.height//2), Image.Resampling.NEAREST)
        mask = Image.new("L", (max(top.width,bottom.width), 11))
        mask.paste(top, ((mask.width-top.width)//2, 0))
        mask.paste(bottom, ((mask.width-bottom.width)//2, 6))
    else:
        mask = mask.crop(mask.getbbox())
    return paper, ink, mask


def sign_pose(subject, box, name, size, opening, side):
    paper, ink, letters = plate_ink(name, opening, side)
    base = subject.copy()
    base.paste(paper, box)
    pose = base.resize(size, Image.Resampling.NEAREST)
    l,t,r,b = box
    sx,sy = size[0]/subject.width, size[1]/subject.height
    # Round dimensions once. Subtracting two independently rounded edges
    # used to turn a five-pixel plate back into a four-pixel plate.
    width = max(1,round((r-l)*sx))
    height = max(1,round((b-t)*sy))
    scale = min(width/letters.width, height/letters.height)
    text_size = (max(1,round(letters.width*scale)), max(1,round(letters.height*scale)))
    if scale < 1:
        glyphs = letters.resize(text_size, Image.Resampling.BOX).point(lambda c: 255 if c >= 80 else 0)
    else:
        glyphs = letters.resize(text_size, Image.Resampling.NEAREST)
    left = round((l+r)*sx/2 - text_size[0]/2)
    baseline = round(b*sy)
    bounds = (left, baseline-text_size[1], left+text_size[0], baseline)
    pose.paste(ink, bounds, glyphs)
    return pose, bounds

STREETS=(
    (("house",-1,3.7,.95,3.65),("tower",1,1.26,.45,4.15),
     ("welcome",-1,1.24,.00,4.05)),
    (("ranch",1,2.7,.85,3.7),("trailer",1,1.52,.25,3.55),
     ("school",-1,1.13,.00,4.9)),
    (("trailer",-1,3.25,.72,3.5),("house",-1,1.48,.20,4.2),
     ("lab",1,1.20,.00,4.3)),
    (("ranch",-1,3.80,1.00,3.7),("house",1,1.34,.49,4.4),
     ("warm_trailer",-1,1.29,.00,4.45)),
)

@lru_cache(None)
def art(name, opening, side):
    file,x,y,_=LOTS[name]
    w,h=source(file).size
    with Image.open(Path(__file__).resolve().parents[1]/"art"/"roadside.png") as atlas:
        assert atlas.size==(384,144) and atlas.info.get("transparency")==0 and atlas.mode=="P"
        im=atlas.crop((x,y,x+w,y+h))
    # In the opening, slot 6 is reserved for the welcome sign. Map its own
    # explicit green inks there and use the purple ramp for the distant house.
    if opening:
        im=im.point([i-8 if 32<=i<36 else i-16 if 24<=i<28 else i for i in range(256)])
    box=LETTER_BOX.get(name)
    if side<0:
        before=im
        im=before.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if box:
            a,b,c,d=box
            im.paste(before.crop((a,b,c,d)),(w-c,b))
            box=(w-c,b,w-a,d)
    return im,box

def draw_landmark(image, kind, progress):
    protected=[]
    for name,side,setback,z,scale_at in STREETS[kind]:
        distance=10.6-progress*WORLD_PER_DISTANCE+z
        if distance<=.45:
            continue
        inner=round(80+side*setback*FOCAL/distance)
        if not 0<=inner<160:
            continue
        subject,box=art(name,kind==0,side)
        scale=scale_at/distance
        w,h=max(1,round(subject.width*scale)),max(1,round(subject.height*scale))
        x=inner if side>0 else inner-w
        foot=round(HORIZON+HEIGHT*FOCAL/distance)
        # This is the existing perspective projection, not an art conversion.
        # Every frame samples only whole indexed source pixels.
        if box:
            pose,bounds=sign_pose(subject,box,name,(w,h),kind==0,side)

        else:
            pose=subject.resize((w,h),Image.Resampling.NEAREST)
        y=foot-pose.getbbox()[3]+1
        if box:
            l,t,r,b=bounds
            protected.append((x+l,y+t,x+r,y+b))
        image.paste(pose,(x,y),pose.point([0]+[255]*255,mode="L"))
    return protected

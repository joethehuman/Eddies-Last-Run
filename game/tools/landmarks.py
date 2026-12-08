"""Project the approved indexed lot art without re-drawing any building."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw
from forest_hills_art import FONT, lettering
from build_roadside import LOTS, source
from road_geometry import HORIZON, FOCAL, HEIGHT

# These tight source-cell cuts contain only the actual letter pixels and their
# plain backplate. Mirrored buildings keep the authored type left-to-right.
LETTER_BOX={
    "tower":(13,20,43,27), "school":(14,11,32,18),
    "lab":(5,34,22,39), "welcome":(9,13,65,31),
}
# Keep the lettering legible instead of nearest-neighbor shrinking the small
# bitmap font. Nothing may be inked outside the projected existing plate.
SIGN_TYPE={
    "tower":(8,11,(("HAWKINS",),("H",))),
    "school":(24,27,(("HMS",),)),
    "lab":(9,11,(("LAB",),)),
    "welcome":(25,27,(("WELCOME TO","HAWKINS"),("HAWKINS",))),
}

# The tower's 3×5 capitals are the same narrow shapes used in the master.
# Narrow I saves two whole pixels rather than scaling away consecutive columns.
TOWER_FONT={
    "H":("101","101","111","101","101"), "A":("010","101","111","101","101"),
    "W":("101","101","111","111","101"), "K":("101","101","110","101","101"),
    "I":("1","1","1","1","1"), "N":("101","111","111","111","101"),
    "S":("111","100","111","001","111"),
}

def measure(line, font):
    return sum(len(font[c][0])+1 for c in line)-1

def draw_tower_line(draw, x,y,line,ink):
    for ch in line:
        glyph=TOWER_FONT[ch]
        for j,row in enumerate(glyph):
            for i,mark in enumerate(row):
                if mark=="1":
                    draw.point((x+i,y+j),fill=ink)
        x+=len(glyph[0])+1

def sign_pose(im,box,name,out_size):
    w,h=out_size
    l,t,r,b=box
    paper,ink,options=SIGN_TYPE[name]
    subject=im.copy()
    subject.paste(paper,box)
    shot=subject.resize(out_size,Image.Resampling.NEAREST)
    # Derive the true projected pixel coverage of the plate, including rounded
    # edges from the exact nearest-neighbor operation used by the road camera.
    mark=Image.new("L",im.size)
    mark.paste(255,box)
    bounds=mark.resize(out_size,Image.Resampling.NEAREST).getbbox()
    if not bounds:
        return shot,None
    l,t,r,b=bounds
    width,height=r-l,b-t
    draw=ImageDraw.Draw(shot)
    font=TOWER_FONT if name=="tower" else FONT
    chosen=None
    for lines in options:
        for scales in ([(1,2),(1,1)] if len(lines)==2 else [(2,),(1,)]):
            if name!="welcome" and scales[0]==2:
                continue
            line_gap=1
            used=sum(5*k for k in scales)+line_gap*(len(lines)-1)
            if used<=height and max(measure(line,font)*k for line,k in zip(lines,scales))<=width:
                chosen=(lines,scales,used)
                break
        if chosen:
            break
    if chosen:
        lines,scales,used=chosen
        yy=t+(height-used)//2
        for line,k in zip(lines,scales):
            xx=l+(width-measure(line,font)*k)//2
            if name=="tower":
                draw_tower_line(draw,xx,yy,line,ink)
            else:
                lettering(draw,xx,yy,line,ink,k,spacing=k)
            yy+=5*k+1
    elif width>=6 and height>=2:
        if name=="welcome":
            draw.line((l+width//4,t+height//3,r-width//4-1,t+height//3),fill=ink)
            draw.line((l+1,b-1,r-2,b-1),fill=ink)
        else:
            draw.line((l+width//4,t+height//2,r-width//4-1,t+height//2),fill=ink)
    return shot,bounds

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
        distance=10.6-progress*(10.8/180)+z
        if distance<=.45:
            continue
        inner=round(80+side*setback*FOCAL/distance)
        if not 0<=inner<160:
            continue
        subject,box=art(name,kind==0,side)
        scale=scale_at/distance
        w,h=max(1,round(subject.width*scale)),max(1,round(subject.height*scale))
        x=inner if side>0 else inner-w
        y=round(HORIZON+HEIGHT*FOCAL/distance)-h
        # This is the existing perspective projection, not an art conversion.
        # Every frame samples only whole indexed source pixels.
        if box:
            pose,bounds=sign_pose(subject,box,name,(w,h))
            if bounds:
                l,t,r,b=bounds
                protected.append((x+l,y+t,x+r,y+b))
        else:
            pose=subject.resize((w,h),Image.Resampling.NEAREST)
        image.paste(pose,(x,y),pose.point([0]+[255]*255,mode="L"))
    return protected

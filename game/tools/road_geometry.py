"""Forest Hills road. Bake the view through a real right-angle junction onto CGB tiles."""
from functools import lru_cache
from pathlib import Path
from math import sin, cos, pi, nextafter
from PIL import Image, ImageDraw
from turn_sign_art import INKS, paint_turn_sign
from road_surface import BEND_RADIUS, GROUND, VERGE, paint_surface

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
SKY = ROOT / 'art' / 'skyline.png'
HORIZON, FOCAL, HEIGHT = 53, 78, 1.09
# One repeat is 36 road units. A turn covers the same 33 units at every pace.
ROAD_REPEAT = 36
WORLD_PER_DISTANCE = 2.4 / ROAD_REPEAT
APPROACH_LENGTH = 220
APPROACH_STEP = 2.5
APPROACH_LAST = round(APPROACH_LENGTH / APPROACH_STEP)
TURN_ARC_LENGTH = round(BEND_RADIUS*pi/2 / WORLD_PER_DISTANCE)
TURN_EXIT_PHASE = round(BEND_RADIUS*(pi/2-1) / WORLD_PER_DISTANCE) % ROAD_REPEAT
FOOT_Z = HEIGHT * FOCAL / (128 - HORIZON)


def camera_pose(kind, step):
    if kind == "straight":
        return 0., step*WORLD_PER_DISTANCE, 0.
    if kind == "approach":
        ahead = APPROACH_LENGTH-step*APPROACH_STEP
        return 0., -BEND_RADIUS-ahead*WORLD_PER_DISTANCE, 0.
    if kind != "turn":
        raise ValueError(f"Unknown road pose {kind}")
    angle = step*pi/(2*TURN_ARC_LENGTH)
    return BEND_RADIUS*(cos(angle)-1), BEND_RADIUS*(sin(angle)-1), angle


# The sign uses only face, rim and arrow ink. Its spare color also carries
# the exact shoulder soil when a tile crosses the plaque.
ARROW = (INKS[0], VERGE[1], INKS[2], INKS[3])
PAVEMENT_SIGN = (GROUND[0], GROUND[2], ARROW[2], ARROW[3])

@lru_cache(None)
def plaque_inks(turf, uncovered, counts):
    """Preserve every exposed soil/road ink. Fill extra plaque ink with native OBJ."""
    floor = GROUND if turf == 4 else VERGE
    palettes = ((turf, floor), (6, ARROW), (2, PAVEMENT_SIGN))
    candidates = []
    for slot, colors in palettes:
        if not all(floor[i] in colors for i in uncovered):
            continue
        # Every candidate can draw the face. Prefer the one which draws the
        # most rim and arrow pixels directly in the background as well.
        cost = sum(n for ink, n in enumerate(counts) if ARROW[ink] not in colors)
        back = tuple(colors.index(c) if c in colors else 0 for c in floor)
        board = tuple(colors.index(c) if c in colors else 0 for c in ARROW)
        extra = tuple(0 if c in colors else ink for ink, c in enumerate(ARROW))
        candidates.append((cost, slot, back, board, extra))
    return min(candidates)[1:]


def road_frame(kind, step, accent=None):
    if kind != "straight" and accent is None:
        raise ValueError("Supply the transparent plaque ink layer for a junction")
    cx,cz,angle = camera_pose(kind, step)
    ca,sa=cos(angle),sin(angle)
    near_plane = .12
    def project(x,z,height=0):
        dx,dz=x-cx,z-cz
        d=-dx*sa+dz*ca
        if d<near_plane:return None
        return (round(80+FOCAL*(dx*ca+dz*sa)/d),round(HORIZON+FOCAL*(HEIGHT-height)/d)-56)
    img,zones=paint_surface(kind,cx,cz,ca,sa,HORIZON,FOCAL,HEIGHT)
    px,zp=img.load(),zones.load()
    d=ImageDraw.Draw(img)
    sign = Image.new('1', img.size)
    sign_draw = ImageDraw.Draw(sign)
    def segment(a,b,color,w=1):
        aa,bb=project(*a),project(*b)
        if aa is None or bb is None:return
        d.line((aa,bb),fill=color,width=w)
    def bollard(x,z):
        base=project(x,z)
        tip=project(x,z,.23)
        if not base or not tip or base[0]<-4 or base[0]>164:return
        width=max(1,min(4,(base[1]-tip[1])//4))
        # Test post pixels against the actual projected edge. A one-pixel
        # outline near the horizon must stay on the shoulder as well.
        color=Image.new('L',(width+6,max(1,base[1]-tip[1]+1)),255)
        patch=ImageDraw.Draw(color);mid=color.width//2
        patch.line((mid,0,mid,color.height),fill=0,width=width+2)
        patch.line((mid,0,mid,color.height-1),fill=1,width=width)
        patch.line((mid,1,mid,1+width),fill=3,width=width)
        if width>1:
            patch.line((mid-1,width+2,mid-1,color.height-2),fill=2)
        for dy in range(color.height):
            yy=tip[1]+dy
            if yy<0 or yy>=88:continue
            for dx in range(color.width):
                xx=base[0]-mid+dx
                value=color.getpixel((dx,dy))
                if value!=255 and 0<=xx<160 and zp[xx,yy]==1:
                    px[xx,yy]=value
    def mailbox(x,z):
        # A rounded rural mailbox, its flag and leaning post share a silhouette.
        box=[(x-.085,z,.22),(x-.085,z,.34),(x-.055,z,.39),(x+.11,z,.39),
             (x+.16,z,.34),(x+.16,z,.22)]
        corners=[project(*point) for point in box]
        anchor=project(x,z)
        if None in corners or not anchor or anchor[0]<-22 or anchor[0]>182: return
        segment((x-.014,z,0),(x,z,.26),0,3)
        segment((x,z,0),(x,z,.26),2)
        d.polygon(corners,fill=2,outline=0)
        segment((x-.05,z,.37),(x+.09,z,.37),3)
        segment((x-.055,z,.25),(x-.055,z,.34),0)
        segment((x+.10,z,.29),(x+.10,z,.43),3)
        segment((x+.10,z,.43),(x+.16,z,.43),3)
    if kind=='straight':
        for z in reversed([2.4*i for i in range(-1,16)]):
            bollard(-1.23,z)
            bollard(1.23,z)
    else:
        for z in reversed([2.4*i for i in range(-10,1)]):
            if z < -1.5:
                bollard(-1.23,z)
                bollard(1.23,z)
        for i in range(15,0,-1):
            # Same two reflector rows, rotated onto the outbound road.
            x=-i*2.4
            bollard(x,-1.23)
            bollard(x,1.23)
        mailbox(1.53,-2.90)
        # A rusted post-and-wire barrier visually closes the straight route.
        fence=[(.7*k,1.22) for k in range(-4,3)]
        # Segment short lines so near-plane clipping is stable during the camera swing.
        for (x,z),(x2,z2) in zip(fence[:-1],fence[1:]):
            for height,col in [(.13,1),(.25,2)]:
                segment((x,z,height),(x2,z2,height),col)
            segment((x,z,0),(x,z,.32),0,2)
            segment((x,z,.29),(x,z,.34),3)
        # Same board, fence posts, and camera as the previous chevrons.
        front=1.16
        for x in (-.48,1.15):
            segment((x,front,0),(x,front,.86),0,3)
            segment((x,front,0),(x,front,.79),2)
        bounds=(-.68,.39,1.36,1.03)
        l,b,r,t=bounds
        # As the camera banks left, the right edge crosses the near plane
        # before the left edge has cleared the LCD. Clip the board in world
        # space so the original face and arrow continue past the screen edge.
        clipped_board = sa > 0 and project(l,front) is not None and project(r,front) is None
        if clipped_board:
            plane_x = cx + ((front-cz)*ca - near_plane) / sa
            r = nextafter(plane_x, l)
        corners=[project(x,front,h) for x,h in ((l,b),(r,b),(r,t),(l,t))]
        if all(p is not None for p in corners):
            sign_draw.polygon(corners,fill=1)
            paint_turn_sign(px,sign,corners)
    attrs=[]
    sign_mask=sign.load()
    for y in range(0,88,8):
        for x in range(0,160,8):
            box = (x,y,x+8,y+8)
            turf = 5 if zones.crop(box).histogram()[1] == 64 else 4
            mask = sign.crop(box)
            if not mask.getbbox():
                attrs.append(turf)
                continue
            cell = img.crop(box)
            visible = tuple(sorted({i for i,m in zip(cell.tobytes(),mask.convert("L").tobytes()) if not m}))
            counts = tuple(cell.histogram(mask=mask)[:4])
            slot, back, board, extra = plaque_inks(turf, visible, counts)
            attrs.append(slot)
            for row in range(y,y+8):
                for col in range(x,x+8):
                    ink = px[col,row]
                    if sign_mask[col,row]:
                        px[col,row] = board[ink]
                        if extra[ink]:
                            accent.putpixel((col,row),extra[ink])
                    else:
                        px[col,row] = back[ink]
    return img,attrs

def tile(img,x,y):
    mat=img.load();out=bytearray()
    for j in range(8):
        a=b=0
        for i in range(8):
            n=mat[x+i,y+j]%4
            a=(a<<1)|(n&1);b=(b<<1)|(n>>1)
        out.extend([a,b])
    return bytes(out)

def compile_frame(img):
    unique={};ids=[]
    for y in range(0,img.height,8):
        for x in range(0,img.width,8):
            t=tile(img,x,y)
            if t not in unique: unique[t]=len(unique)
            ids.append(unique[t])
    return list(unique),ids

REVERSED_BITS = bytes(int(f'{n:08b}'[::-1], 2) for n in range(256))

def mirrored_tiles(data):
    rows=[data[i:i+2] for i in range(0,16,2)]
    reverse=REVERSED_BITS
    yield data,0
    yield data.translate(reverse),32
    yield b''.join(reversed(rows)),64
    yield b''.join(reversed(rows)).translate(reverse),96

def bytes_c(data):
    return ',\n'.join(','.join(str(x) for x in data[i:i+24]) for i in range(0,len(data),24))

def pack_rows(values, width=20):
    return b''.join(bytes(values[i:i+width])+bytes(32-width) for i in range(0,len(values),width))

def bank_file(name, data, bank=1):
    (SRC/(name+'.c')).write_text(f'#pragma bank {bank}\n#include <gb/gb.h>\nBANKREF('+name+')\nconst uint8_t '+name+'[] = {\n'+bytes_c(data)+'\n};\n')


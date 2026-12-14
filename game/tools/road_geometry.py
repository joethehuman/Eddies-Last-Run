"""Forest Hills road. Bake the view through a real right-angle junction onto CGB tiles."""
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple
from math import sin, cos, pi, nextafter
from PIL import Image, ImageDraw
from turn_sign_art import INKS, paint_turn_sign
from road_surface import BEND_RADIUS, GROUND, VERGE, REPEAT, ROAD_HALF_WIDTH, paint_surface, road_coordinates

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
SKY = ROOT / 'art' / 'storm' / 'Horizon.png'
HORIZON, FOCAL, HEIGHT = 53, 78, 1.09
# One repeat is 36 road units. A turn covers the same 33 units at every pace.
ROAD_REPEAT = 36
WORLD_PER_DISTANCE = REPEAT / ROAD_REPEAT
APPROACH_LENGTH = 220
APPROACH_STEP = 2.5
APPROACH_LAST = round(APPROACH_LENGTH / APPROACH_STEP)
TURN_ARC_LENGTH = round(BEND_RADIUS*pi/2 / WORLD_PER_DISTANCE)
TURN_EXIT_PHASE = round(BEND_RADIUS*(pi/2-1) / WORLD_PER_DISTANCE) % ROAD_REPEAT
FOOT_Z = HEIGHT * FOCAL / (128 - HORIZON)


# Each reflector stands 0.23 world units beyond the edge of the road.
POST_OFFSET = ROAD_HALF_WIDTH + .23


def bend_point(angle, across=0.):
    """Point on the quarter circle at a signed offset from its centerline."""
    ca, sa = cos(angle), sin(angle)
    return BEND_RADIUS*(ca-1) + across*ca, BEND_RADIUS*(sa-1) + across*sa


@lru_cache(maxsize=1)
def junction_posts():
    """Fixed ground anchors for the reflector rows and the outer fence."""
    posts = []
    # Match the repeat on both straight sections, including the ground phase
    # that the renderer selects when Eddie exits the bend.
    exit_x = -BEND_RADIUS + TURN_EXIT_PHASE*WORLD_PER_DISTANCE
    for across in (-POST_OFFSET,POST_OFFSET):
        posts.extend((across,i*REPEAT) for i in range(-10,0))
        posts.extend((exit_x-i*REPEAT,across) for i in range(1,16))
    # There is room for a single marker on the tight inside apex. Space the
    # outer fence evenly along its own, much longer arc.
    posts.append(bend_point(pi/4,-POST_OFFSET))
    outer = tuple(bend_point(i*pi/8,POST_OFFSET) for i in range(5))
    return (*posts,*outer), outer


class ProjectedPost(NamedTuple):
    x: int
    foot_y: int
    top_y: int
    wire_y: int


def verge_pixel(x, y, side, zones):
    """Place a projected foot on its own shoulder at native resolution."""
    col,row=round(x),round(y)
    if not (0<=col<zones.width and 0<=row<zones.height) or zones.getpixel((col,row))==side:
        return col,row
    # On the far side of a bend a fraction of a pixel in screen Y can cross
    # the entire pavement. Only use a neighboring sample on this same verge.
    nearby=((u,v) for v in range(max(0,row-1),min(zones.height,row+2))
            for u in range(max(0,col-1),min(zones.width,col+2))
            if zones.getpixel((u,v))==side)
    return min(nearby,key=lambda p:(p[0]+.5-x)**2+(p[1]+.5-y)**2,default=None)


def camera_pose(kind, step):
    if kind == "straight":
        return 0., step*WORLD_PER_DISTANCE, 0.
    if kind == "approach":
        ahead = APPROACH_LENGTH-step*APPROACH_STEP
        return 0., -BEND_RADIUS-ahead*WORLD_PER_DISTANCE, 0.
    if kind != "turn":
        raise ValueError(f"Unknown road pose {kind}")
    angle = step*pi/(2*TURN_ARC_LENGTH)
    x,z = bend_point(angle)
    return x,z,angle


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
    def depth(point):
        x,z=point
        return -(x-cx)*sa+(z-cz)*ca
    def projected(x,z,height=0):
        distance=depth((x,z))
        if distance<near_plane:return None
        side=(x-cx)*ca+(z-cz)*sa
        return 80+FOCAL*side/distance, HORIZON+FOCAL*(HEIGHT-height)/distance-56
    def project(x,z,height=0):
        point=projected(x,z,height)
        return (round(point[0]),round(point[1])) if point is not None else None
    img,zones=paint_surface(kind,cx,cz,ca,sa,HORIZON,FOCAL,HEIGHT)
    px,zp=img.load(),zones.load()
    d=ImageDraw.Draw(img)
    sign = Image.new('1', img.size)
    sign_draw = ImageDraw.Draw(sign)
    def segment(a,b,color,w=1):
        aa,bb=project(*a),project(*b)
        if aa is None or bb is None:return
        d.line((aa,bb),fill=color,width=w)
    def post_view(x,z):
        base=projected(x,z)
        if base is None:return None
        foot=tuple(map(round,base))
        if kind!='straight':
            side=1 if road_coordinates(x,z,False)[0]<0 else 2
            foot=verge_pixel(*base,side,zones)
            if foot is None:return None
        shift=foot[1]-round(base[1])
        return ProjectedPost(foot[0],foot[1],project(x,z,.23)[1]+shift,project(x,z,.13)[1]+shift)

    def bollard(view):
        if view is None or not -4<=view.x<=164:return
        col,bottom,top=view.x,view.foot_y,view.top_y
        width=max(1,min(4,(bottom-top)//4))
        # The straight uses its original verge mask. On the inside of a bend
        # an upright can legitimately silhouette against the pavement beyond it.
        color=Image.new('L',(width+6,max(1,bottom-top+1)),255)
        patch=ImageDraw.Draw(color);mid=color.width//2
        patch.line((mid,0,mid,color.height),fill=0,width=width+2)
        patch.line((mid,0,mid,color.height-1),fill=1,width=width)
        patch.line((mid,1,mid,1+width),fill=3,width=width)
        if width>1:
            patch.line((mid-1,width+2,mid-1,color.height-2),fill=2)
        for dy in range(color.height):
            yy=top+dy
            if yy<0 or yy>=88:continue
            for dx in range(color.width):
                xx=col-mid+dx
                value=color.getpixel((dx,dy))
                # A distant reflector has a one-pixel crown. Its flared
                # base starts on the next scanline, inside the shoulder.
                if kind=="straight" and top<8 and not dy and dx!=mid:
                    continue
                if value!=255 and 0<=xx<160 and (kind!="straight" or zp[xx,yy]):
                    px[xx,yy]=value
    if kind=='straight':
        for i in range(15,-2,-1):
            bollard(post_view(-POST_OFFSET,i*REPEAT))
            bollard(post_view(POST_OFFSET,i*REPEAT))
    else:
        posts,outer = junction_posts()
        views={p:post_view(*p) for p in posts}
        for a,b in zip(outer,outer[1:]):
            va,vb=views[a],views[b]
            if va is not None and vb is not None:
                d.line(((va.x,va.wire_y),(vb.x,vb.wire_y)),fill=2)
        for point in sorted(posts,key=depth,reverse=True):
            bollard(views[point])

        # Keep the front-facing arrow at its established size and position.
        front=1.16
        bounds=(-.68,.39,1.36,1.03)
        l,b,r,t=bounds
        # As the camera banks left, the right edge crosses the near plane
        # before the left edge has cleared the LCD. Clip the board in world
        # space so the original face and arrow continue past the screen edge.
        clipped_board = sa > 0 and project(l,front) is not None and project(r,front) is None
        if clipped_board:
            r = cx + ((front-cz)*ca - near_plane) / sa
            # Reprojection can round the clipped edge behind the near plane.
            # A single nextafter still drops the entire sign at turn step 16.
            while depth((r, front)) < near_plane:
                r = nextafter(r, l)
        corners=[project(x,front,h) for x,h in ((l,b),(r,b),(r,t),(l,t))]
        if all(p is not None for p in corners):
            sign_draw.polygon(corners,fill=1)
            if sign.getbbox():
                # A single mast belongs to the sign. The curb reflectors below
                # it keep their own spacing as the arrow passes out of view.
                mast=(bounds[0]+bounds[2])/2
                segment((mast,front,0),(mast,front,.86),0,3)
                segment((mast,front,0),(mast,front,.79),2)
                # Project both ends of the glyph before rounding the face.
                # Recomputing an inset from the integer width of a growing
                # board occasionally pulled the arrow tip back one pixel.
                span = None
                if kind == 'approach':
                    u = projected(l,front)[0]
                    v = projected(r,front)[0]
                    inset = max(1, min(10, (v-u+1)*.11))
                    span = round(u+inset), round(v-inset)
                paint_turn_sign(px,sign,corners,span)
    attrs=[]
    sign_mask=sign.load()
    for y in range(0,88,8):
        for x in range(0,160,8):
            box = (x,y,x+8,y+8)
            turf = 5 if zones.crop(box).getextrema()[0] else 4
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


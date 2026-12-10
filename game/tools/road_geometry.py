"""Forest Hills road. Bake the view through a real right-angle junction onto CGB tiles."""
from pathlib import Path
from math import sin, cos, pi, hypot, nextafter
from bisect import bisect_left
from functools import lru_cache
from PIL import Image, ImageDraw
from turn_sign_art import INKS, paint_turn_sign

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
SKY = ROOT / 'art' / 'skyline.png'
HORIZON, FOCAL, HEIGHT = 53, 78, 1.09
# A straight advances 2.4 world units in 36 distance units. Each approach
# sample covers five distance units at that same scale.
WORLD_PER_DISTANCE = 2.4 / 36
APPROACH_Z = [-15.5 + i * 5 * WORLD_PER_DISTANCE for i in range(45)]
FOOT_Z = HEIGHT * FOCAL / (128 - HORIZON)

@lru_cache(None)
def bank_path(entry):
    # Every valid visible entry joins the middle of the outgoing street.
    # Sample the quarter ellipse by arc length so a stride covers the same
    # ground around the bend as it did on the incoming straight.
    start_z = APPROACH_Z[entry]
    def position(angle):
        return 1.85 * (cos(angle) - 1), start_z * (1 - sin(angle))
    lengths = [0.]
    previous = position(0)
    for i in range(1, 257):
        current = position(pi * i / 512)
        lengths.append(lengths[-1] + hypot(current[0]-previous[0], current[1]-previous[1]))
        previous = current
    poses = [position(0)]
    for i in range(1,17):
        distance = lengths[-1] * i / 16
        k = bisect_left(lengths, distance)
        t = (distance-lengths[k-1]) / (lengths[k]-lengths[k-1])
        poses.append(position(pi * (k-1+t) / 512))
    return poses, round(lengths[-1] / WORLD_PER_DISTANCE)
# The common dark and midtones keep mixed verge/road tiles coherent.
GROUND = [(18,21,33),(43,52,67),(61,70,85),(154,165,158)]
VERGE  = [GROUND[0],(41,33,49),(99,50,69),(157,80,90)]
ARROW = INKS
PAVEMENT_SIGN = (GROUND[0], GROUND[2], ARROW[2], ARROW[3])

def road_frame(kind, step, entry=None):
    angle = 0
    cx, cz = 0., 0.
    phase = step/12
    if kind == 'straight':
        cz = phase * 2.4
    elif kind == 'approach':
        cz = APPROACH_Z[step]
    else:
        t=step/16
        angle = t*pi/2
        cx,cz = bank_path(entry)[0][step]
    ca,sa=cos(angle),sin(angle)
    near_plane = .12
    def project(x,z,height=0):
        dx,dz=x-cx,z-cz
        d=-dx*sa+dz*ca
        if d<near_plane:return None
        return (round(80+FOCAL*(dx*ca+dz*sa)/d),round(HORIZON+FOCAL*(HEIGHT-height)/d)-56)
    def inside(x,z):
        if kind=='straight': return abs(x)<=1
        if (abs(x)<=1 and z<=1) or (x<=1 and abs(z)<=1): return True
        # The inside curb has a small bevel at the mouth of the actual street.
        # It starts widening sooner than the fully passable transverse band.
        return -1.50<x<-1 and -1.50<z<-1 and x+z>=-2.50
    img=Image.new('P',(160,88));px=img.load()
    zones=Image.new('L',(160,88))
    zp=zones.load()
    for yy in range(88):
        v=yy+56-HORIZON+.5
        depth=FOCAL*HEIGHT/v
        for xx in range(160):
            side=(xx-79.5)*depth/FOCAL
            wx,wz=cx+side*ca-depth*sa,cz+side*sa+depth*ca
            ingress=inside(wx,wz)
            if ingress:
                # Signed distance to the outside of the L-shaped pavement, including its inner elbow.
                if kind=='straight':
                    edge=1-abs(wx); a,b=wx,wz
                else:
                    outer=min(1-wx,1-wz)
                    inner=max(wx+1,wz+1)
                    if -1.50<wx<-.70 and -1.50<wz<-.70:
                        inner=max(inner,(wx+wz+2.50)*.707)
                    edge=min(outer,inner)
                    if wz < -1 or (wx>=-1 and abs(wx)<abs(wz)):
                        a,b=wx,wz
                    else:
                        a,b=wz,-wx
                val=2
                if edge < .044: val=3
                elif edge < .093: val=0
                elif edge < .15: val=1
                if edge<.11 and b%1.2<.035:val=1
                # Shallow pools in the wheel tracks. The tapered ends and broken
                # reflections travel with the pavement, including around a turn.
                wet = b % 2.4
                for center, start, span, width in ((-.55,.33,.52,.14),(.52,1.38,.66,.10)):
                    u = (wet-start)/span
                    if 0 < u < 1:
                        across = (a-center-.055*u)/width + .13*sin(7*u)
                        taper = (.60+.22*u)*sin(pi*u)
                        if -.81*taper<across<taper and not (.28<u<.32 or .64<u<.66):
                            val=1
                        if .36<u<.64 and -.16<across<.11:
                            val=2
                if .64<abs(a)<.79 and .54<b%2.4<.88:
                    crack=abs(a)-(.65+(b%2.4-.54)*.32)
                    if abs(crack)<.012:val=1
                # Worn center seam, disappearing through junction.
                clear=kind=='straight' or wx< -1.2 or wz< -1.2
                if clear and abs(abs(a)-.24)<.018 and b%2.4<1.04:
                    val=2 if .72<b%2.4<.83 and abs(a)<.242 else 3
                if clear and .017<abs(abs(a)-.24)<.027 and b%2.4<.99: val=1
                if kind!='straight':
                    # Follow the painted center of the correct street all the
                    # way through the elbow. Its transverse segment reaches the
                    # left edge of the display before its near curb reaches Eddie.
                    radius=.72
                    if wz < -radius: stripe=abs(wx)
                    elif wx < -radius: stripe=abs(wz)
                    else: stripe=abs(((wx+radius)**2+(wz+radius)**2)**.5-radius)
                    if wz>-3.65 and wx>-2.6 and stripe<.042:val=3
                # Edge drain covers passing the camera.
                if .16<edge<.27 and b%2.4<.22:
                    val=1 if int((b%2.4)*30)%2==0 else 2
                # A handful of diagonal island cracks travel with the ground.
                pattern=b%2.4
                if .10<pattern<.42 and abs(a+.48+(pattern-.1)*.23)<.011: val=1
                if 1.31<pattern<1.56 and abs(a-.50+(pattern-1.31)*.50)<.009: val=1
                if 1.27<pattern<1.63:
                    seam = -.77 + .36*(pattern-1.27) + .033*sin(29*(pattern-1.27))
                    if abs(a-seam)<.014:val=1
                    if pattern>1.47 and abs(a-seam+.40*(pattern-1.47))<.009:val=1
                px[xx,yy]=val
            else:
                zp[xx,yy]=1
                # Root mats: bands break as they cross the foreground.
                if kind=='straight': a,b=abs(wx),wz
                elif wx< -1 and wz> -1:a,b=abs(wz),-wx
                else:a,b=abs(wx),wz
                world_phase=(b%2.4)/2.4
                val=1 if a<2.60+.64*sin(2*pi*world_phase)+.24*sin(b*7) else 0
                if 1.28<a<3.9:
                    phase_root=(world_phase+(.2 if wx<0 else .49))%1
                    t=(a-1.28)/2.62
                    strand=(.13+.44*t+.037*sin(t*21)+.048*sin(t*9))
                    edge_root=abs(phase_root-strand)
                    if edge_root<(.046-.021*t):
                        val=0 if edge_root>(.026-.013*t) else 2
                    if t>.26 and abs(phase_root-strand-(t-.26)*.55)<.014:
                        val=2
                    if t>.12 and abs(phase_root-strand+(t-.12)*.44)<.015:
                        val=2
                # Short growths start from separate root balls in the verge.
                # Keep opposite sides out of phase and leave long clean gaps.
                side=wz if kind!='straight' and wx < -1 and wz > -1 else wx
                if side<0:
                    growth=(world_phase+.27)%1.0
                    if .10<growth<.44:
                        u=(growth-.10)/.34
                        stem=1.34+.44*u+.045*sin(u*9)
                        fork=stem+.80*(growth-.24)
                        if abs(a-stem)<.032 or (growth>.24 and abs(a-fork)<.022):val=2
                        if .17<growth<.22 and abs(a-stem)<.016:val=3
                    if .71<growth<.84 and abs(a-1.96+.75*(growth-.71))<.027:val=2
                else:
                    growth=(world_phase+.62)%1.0
                    if .33<growth<.75:
                        u=(growth-.33)/.42
                        stem=1.94-.49*u+.07*sin(u*7)
                        fork=stem-.94*(growth-.47)
                        if abs(a-stem)<.038 or (.47<growth<.62 and abs(a-fork)<.024):val=2
                        if .54<growth<.59 and abs(a-stem)<.019:val=3
                px[xx,yy]=val
    d=ImageDraw.Draw(img)
    sign = Image.new('1', img.size)
    sign_draw = ImageDraw.Draw(sign)
    def segment(a,b,color,w=1,material=None):
        aa,bb=project(*a),project(*b)
        if aa is None or bb is None:return
        d.line((aa,bb),fill=color,width=w)
        if material is not None:zdraw.line((aa,bb),fill=material,width=w)
    # Thick rhizomes twist out of the ditch. Composite against the verge mask
    # so their projections cannot create a false obstacle on the turning road.
    growth = Image.new("L",img.size,255)
    brush = ImageDraw.Draw(growth)
    def thicket(hand, z, across=False):
        def world(out, along, high):
            return (-z-along, hand*out, high) if across else (hand*out, z+along, high)
        anchor=world(1.7,0,0)
        depth=-(anchor[0]-cx)*sa+(anchor[1]-cz)*ca
        origin=project(*anchor)
        if depth < .75 or depth > 17 or not origin or not -105<origin[0]<265:
            return
        near=[(1.12,.00,.01),(1.25,.13,.045),(1.42,.20,.09),
              (1.59,.15,.14),(1.75,.10,.10),(1.92,-.07,.055),
              (2.16,-.28,.055),(2.42,-.33,.095),(2.76,-.20,.08),(3.12,-.10,.035)]
        twin=[(1.32,.18,.02),(1.51,.02,.05),(1.64,-.04,.10),
              (1.77,.02,.15),(1.88,.11,.12),(2.06,.18,.05),(2.29,.20,.025)]
        hook=[(1.60,.13,.09),(1.61,.18,.20),(1.67,.24,.28),
              (1.79,.22,.34),(1.84,.15,.41),(1.82,.12,.46)]
        for path,width in ((near,.126),(twin,.077),(hook,.065)):
            points=[project(*world(*p)) for p in path]
            if None in points:continue
            w=max(1,round(FOCAL*width/depth))
            brush.line(points,fill=0,width=w+2)
            brush.line(points,fill=1,width=w)
            # Only the lit crest comes forward. Leave gaps between the root
            # clusters so a shoulder cannot read as another crossing hazard.
            brush.line(points[1:5],fill=2,width=max(1,w//2))
            if depth<8:
                ridge=[(x,y-1) for x,y in points[2:4]]
                brush.line(ridge,fill=2,width=max(1,w//4))
        for branch in [[(2.1,-.24,.07),(2.21,-.40,.13),(2.36,-.47,.21)],
                       [(1.44,.18,.07),(1.46,.35,.11),(1.38,.46,.16)]]:
            pts=[project(*world(*p)) for p in branch]
            if None not in pts:brush.line(pts,fill=2,width=max(1,round(2/depth)))
        # Dry switchgrass breaks up the horizontal roots. Keep each clump on
        # its own bank and alternate the silhouette across the two shoulders.
        reeds = ((1.48,.37,.23,-.09),(1.51,.35,.34,.04),(1.55,.36,.20,.13))
        if hand>0:
            reeds=((1.91,-.24,.21,-.14),(1.94,-.23,.37,-.06),(1.98,-.24,.28,.13))
        for out,along,high,lean in reeds:
            blade=[project(*world(out-.035,along,0)),
                   project(*world(out+lean,along+.06,high)),
                   project(*world(out+.045,along+.03,0))]
            if None not in blade:
                brush.polygon(blade,fill=0)
                brush.line(blade[1:],fill=2 if high>.30 else 1)
    for i in range(8,-8,-1):
        z=i*2.4
        for hand in (-1,1):
            shift=.84 if hand<0 else .12
            if kind=='straight' or z+shift < -1.7: thicket(hand,z+shift)
            if kind!='straight' and z+shift > 1.7: thicket(hand,z+shift,True)
    clipped=Image.eval(growth,lambda c:255 if c!=255 else 0)
    from PIL import ImageChops
    clipped=ImageChops.multiply(clipped,zones.point(lambda z:255 if z==1 else 0))
    img.paste(growth,(0,0),clipped)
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
    clipped_board = False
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
    neutral_inks = {
        family: [min(range(2), key=lambda k: sum((a-b)**2 for a,b in zip(source, ARROW[k])))
                 for source in palette]
        for family,palette in ((4,GROUND),(5,VERGE))
    }
    for y in range(0,88,8):
        for x in range(0,160,8):
            box=(x,y,x+8,y+8)
            turf=5 if zones.crop(box).histogram()[1]==64 else 4
            if not sign.crop(box).getbbox():
                attrs.append(turf)
                continue
            if turf == 4 and any(
                    not sign_mask[col,row] and zp[col,row] == 0
                    for row in range(y,y+8) for col in range(x,x+8)):
                # The sign face shares the road's darkest ink. A distant
                # sliver with no visible glyph can keep every pavement shade.
                face = img.crop(box).histogram(mask=sign.crop(box))
                if not face[2] and not face[3]:
                    attrs.append(4)
                    continue
                # Slot 2 keeps asphalt, the plaque rim and the arrow distinct.
                # Preserve the sign's indices and map only the background.
                attrs.append(2)
                pavement_inks = (0,1,1,2)
                for row in range(y,y+8):
                    for col in range(x,x+8):
                        if not sign_mask[col,row]:
                            px[col,row] = pavement_inks[px[col,row]]
                continue
            if clipped_board and turf == 5 and any(
                    not sign_mask[col,row] and px[col,row] >= 2
                    for row in range(y,y+8) for col in range(x,x+8)):
                # At the near-plane exit two edge tiles share bright verge
                # texture. Keep the original turf inks outside the board and
                # pick up their brightest highlight along the board's rim.
                attrs.append(turf)
                for row in range(y,y+8):
                    for col in range(x,x+8):
                        if sign_mask[col,row] and px[col,row] == 2:
                            px[col,row] = 3
                continue
            attrs.append(6)
            # CGB palettes are shared by all 64 pixels in a tile. Amber
            # and gray are reserved for the plaque. Share the two darkest
            # colors with the verge so neither can leak outside the mask.
            neutral=neutral_inks[turf]
            for py in range(y, y+8):
                for px_ in range(x, x+8):
                    if not sign_mask[px_,py]:
                        px[px_,py]=neutral[px[px_,py]]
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


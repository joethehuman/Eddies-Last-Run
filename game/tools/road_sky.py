"""Eight connected views of Forest Hills. The quarter-turn pans never flip lettering."""
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw

# Subject index and native top-left position for each of the eight horizons.
STRUCTURE_CROPS=((0,0,16,23),(20,0,31,33),(40,0,72,11),(40,20,79,32))
ROOF_PAIR=((2,4,45),(3,120,44))
SKYLINE_LOTS=(ROOF_PAIR, ((0,103,28),), ((1,42,18),), ROOF_PAIR,
              ((1,117,18),), ((0,29,28),), (), ROOF_PAIR)


def skyline_cels():
    with Image.open(Path(__file__).resolve().parents[1] / 'art/distant-roadside.png') as source:
        assert source.mode=='P' and source.size==(96,40) and source.info.get('transparency')==0
        return [source.crop(box) for box in STRUCTURE_CROPS]



def road_vistas(sky):
    """Distant scenery only. Structures on individual lots are projected in 3-D."""
    import random
    from math import sin
    vistas=[]
    structures=skyline_cels()
    def place(out, which, x, y):
        native=structures[which]
        mask=native.point([0]+[255]*255,mode='L')
        inks=native.point([0,0,1,2,3]+[0]*251)
        out.paste(inks,(x,y),mask)
    for scene in range(8):
        rng=random.Random(1691+scene*491)
        out=Image.new('P',(160,56),1)
        out.putpalette(sky.getpalette())
        d=ImageDraw.Draw(out)
        # A low bank of reflected storm light behind the trees, with layered
        # horizontal cloud masses and wind-torn filaments.
        d.rectangle((0,0,159,42),fill=0)
        cloud_base=(19,23,17,25,19,16,23,21)[scene]
        for level in range(3):
            base=cloud_base+level*6
            line=[(x,round(base+3*sin(x*.055+scene*.9)+2*sin(x*.14+level)+rng.choice((-1,0,0,1))))
                  for x in range(-8,169,4)]
            d.polygon(line+[(168,48),(-8,48)],fill=(1,2,1)[level])
            if level==1:
                for start in range(3,36,7):
                    d.line(line[start:start+rng.randint(2,5)],fill=3)
        if scene in (0,3,7):
            mx=(106,0,0,39,0,0,0,121)[scene];my=13
            d.ellipse((mx-8,my-8,mx+8,my+8),fill=2)
            d.line([(mx-7,my-2),(mx-5,my-5),(mx-1,my-7)],fill=3)
            d.line([(mx-6,my),(mx-2,my-1),(mx+3,my-1)],fill=1)
            d.polygon([(mx-12,my+2),(mx-5,my+1),(mx+5,my+2),(mx+12,my),
                       (mx+9,my+3),(mx-4,my+4)],fill=1)
        # A fork within the storm shelf reads most clearly in the bright phase
        # of sky palette 0. Below row 39 the skyline uses a separate palette.
        bx=(40,120,32,108,48,116,36,104)[scene]
        bolt=[(bx+7,16),(bx+2,20),(bx+4,21),(bx-3,25),
              (bx,25),(bx-7,32),(bx-6,32),(bx-12,38)]
        d.line(bolt,fill=3)
        d.line([(bx-2,25),(bx-8,25),(bx-11,29),(bx-15,30)],fill=3)
        if scene in (2,6):
            x=116 if scene==2 else 28
            d.line([(x,4),(x-5,13),(x,12),(x-9,22),(x-7,22),(x-16,32)],fill=2)
            d.line([(x-4,15),(x+4,19),(x+5,22)],fill=2)
        # Several ranks of evergreens; the treeline clears a gap ahead of Eddie.
        for layer in (0,1):
            for _ in range(22 if layer==0 else 13):
                x=rng.randrange(-8,168)
                h=rng.randrange(10,23) if layer==0 else rng.randrange(13,32)
                if 61<x<98:h//=2
                base=52 if layer==0 else 56
                ink=1 if layer==0 else 0
                d.rectangle((x-1,base-h+3,x,base),fill=ink)
                for j in (2,4,6):
                    w=max(2,h*j//24)
                    top=base-h+h*(j-2)//12;bot=base-h+h*j//8
                    d.polygon([(x,top),(x-w,bot),(x-w//2,bot-1),(x-1,bot+1),
                               (x+1,bot-1),(x+w,bot),(x+w-2,bot-3)],fill=ink)
        # Keep the skyline contact line low. There is no stationary house row.
        ridge=[(x,50+round(2*sin(x*.033+scene))) for x in range(-4,166,5)]
        d.polygon(ridge+[(163,56),(-4,56)],fill=0)
        for which,x,y in SKYLINE_LOTS[scene]:
            if which<2:
                place(out,which,x,y)
        # Silhouetted tendrils frame the distant roofs and utility structures.
        for side in (0, 1):
            nudge = 7*scene + 11*side
            x = (nudge % 19) + (5 if side == 0 else 128)
            d.line([(x,55),(x+3,49),(x+1,43),(x+4,38),(x+3,33)],fill=0,width=2)
            d.line([(x+2,47),(x+9,42),(x+11,35),(x+16,31)],fill=0,width=1)
            d.line([(x+1,43),(x-6,40),(x-8,35)],fill=0,width=1)
        for which,x,y in SKYLINE_LOTS[scene]:
            if which>=2:
                place(out,which,x,y)
        # The lower sky tile row and verge share almost-black ground tones.
        for y in range(56):
            for x in range(160):
                group=1 if y>=40 else 0
                # The treeline owns the two shared dark tones. Highlights
                # in the same palette belong exclusively to approaching lots.
                value = out.getpixel((x,y))
                out.putpixel((x,y),4+min(1,value) if group else value)
        vistas.append(out)
    return vistas


def build_sky_assets(sky, tile, mirrored_tiles, pack_rows, bank_file):
    vistas=road_vistas(sky)
    # Prioritize frequently reused patterns. Preserve the rest until the native
    # skyline tile budget is full, then match small one-off sky details.
    samples=Counter(tile(v,x,y) for v in vistas for y in range(0,56,8) for x in range(0,160,8))
    resident=[]; refs={}
    # Favor common textures then distinctive landmark silhouettes. Very close
    # distant-sky variants can safely reuse the nearest resident pattern.
    landmarks=[]
    # Preserve every tile touched by an actual silhouette, including the
    # holes between tower legs and the chimneys at the edge of a tile.
    structures=skyline_cels()
    for scene,lots in enumerate(SKYLINE_LOTS):
        for which,l,t in lots:
            cel=structures[which]
            for y in range(t//8*8,min(56,t+cel.height),8):
                for x in range(l//8*8,min(160,l+cel.width),8):
                    if cel.crop((x-l,y-t,x-l+8,y-t+8)).getbbox():
                        landmarks.append(tile(vistas[scene],x,y))
    for image,left,right,top in [(vistas[1],96,128,24),(vistas[2],32,64,16),(vistas[0],96,120,0)]:
        landmarks.extend(tile(image,x,y) for y in range(top,48,8) for x in range(left,right,8))
    for scene,bx in enumerate((40,120,32,108,48,116,36,104)):
        for y in (16,24,32):
            for x in range((bx-16)//8*8,bx+8,8):
                landmarks.append(tile(vistas[scene],x,y))
    for scene,structures_x in ((1,(96,120)),(5,(24,48)),(2,(32,56)),(4,(112,136)),
                                (0,(0,40,112,160)),(3,(0,40,112,160)),(7,(0,40,112,160))):
        top=8 if scene in (2,4) else 24 if scene in (1,5) else 40
        for left,right in zip(structures_x[::2],structures_x[1::2]):
            landmarks.extend(tile(vistas[scene],x,y) for y in range(top,56,8) for x in range(left,right,8))
    for t in landmarks+[t for t,_ in samples.most_common()]:
        if t in refs:continue
        if len(resident)>=150:break  # Bank 1 tiles 110..127 hold obstacle overflow.
        ident=len(resident);resident.append(t)
        for pattern,flip in mirrored_tiles(t):refs[pattern]=(ident,flip)
    exact={t:int.from_bytes(t,'big') for t in refs}
    shadow = [t for t in exact if not any(t[1::2])]
    for t in samples:
        if t in refs:continue
        bits=int.from_bytes(t,'big')
        best=min(exact if any(t[1::2]) else shadow,key=lambda old:(bits^exact[old]).bit_count())
        refs[t]=refs[best]
    bank_file('fh_panorama',b''.join(resident+[bytes(16)]*(168-len(resident))))
    cells=[]
    shipped=[]
    for v in vistas:
        view=v.copy()
        cell=[]
        for y in range(0,56,8):
            for x in range(0,160,8):
                n,flags=refs[tile(v,x,y)]
                pal=v.getpixel((x,y))//4
                cell.append(((128+144+(n if n<56 else n-56))%256,flags+pal+(8 if n>=56 else 0)))
                raw=next(pattern for pattern,flip in mirrored_tiles(resident[n]) if flip==flags)
                if pal==1 and any(raw[1::2]):
                    raise ValueError("Skyline overlaps frontage highlights")
                for yy in range(8):
                    lo,hi=raw[2*yy:2*yy+2]
                    for xx in range(8):
                        view.putpixel((x+xx,y+yy),4*pal+((lo>>(7-xx))&1)+2*((hi>>(7-xx))&1))
        cells.append(cell)
        shipped.append(view)
    # A transition occupies two 40x7 strips in ROM (ids and attributes).
    # The cartridge crops 20 columns per row for the requested camera angle.
    # This stores each panorama arrangement once instead of 21 rotated maps.
    result=bytearray()
    for leg in range(len(vistas)):
        for right in (False,True):
            next_leg = (leg + (1 if right else -1)) % len(vistas)
            ids=[]; attrs=[]
            for y in range(7):
                old=cells[leg][y*20:y*20+20]
                new=cells[next_leg][y*20:y*20+20]
                for n,attr in (old+new if right else new+old):
                    ids.append(n);attrs.append(attr)
            result.extend(ids);result.extend(attrs)
    bank_file('fh_sky_routes',result)
    return resident,shipped

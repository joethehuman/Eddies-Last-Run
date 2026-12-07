"""Original Forest Hills pixel art and native tile packing reused by Endless."""
from PIL import Image, ImageDraw

OBJ = [
    ["#000000","#171725","#683e3c","#bd7d5a"],
    ["#000000","#192333","#476979","#c1d9d1"],
    ["#000000","#171c2a","#354556","#d2c9ba"],
]
def rgb(s):
    return tuple(bytes.fromhex(s[1:]))
def tile_color(image, palettes):
    """Choose one legal four-ink palette per hardware tile in linear RGB approximation."""
    palettes = [[rgb(c) for c in p] for p in palettes]
    cache={}
    indexed=Image.new("P",image.size)
    indexed.putpalette([v for p in palettes for c in p for v in c])
    inp=image.load(); out=indexed.load()
    for ty in range(0,image.height,8):
        for tx in range(0,image.width,8):
            colors=[inp[tx+x,ty+y] for y in range(8) for x in range(8)]
            for c in set(colors):
                if c not in cache:
                    ranks=[]
                    for p in palettes:
                        ds=[sum(w*(a-b)**2 for a,b,w in zip(c,k,(2,3,1))) for k in p]
                        ranks.append((min(ds), ds.index(min(ds))))
                    cache[c]=ranks
            p=min(range(len(palettes)),key=lambda n:sum(cache[c][n][0] for c in colors))
            for j,c in enumerate(colors):out[tx+j%8,ty+j//8]=4*p+cache[c][p][1]
    return indexed

FONT={
'A':("010","101","111","101","101"),'B':("110","101","110","101","110"),
'C':("011","100","100","100","011"),'D':("110","101","101","101","110"),
'E':("111","100","110","100","111"),'F':("111","100","110","100","100"),
'G':("011","100","101","101","011"),'H':("101","101","111","101","101"),
'I':("111","010","010","010","111"),'J':("001","001","001","101","010"),
'K':("101","101","110","101","101"),'L':("100","100","100","100","111"),
'M':("10001","11011","10101","10001","10001"),'N':("1001","1101","1011","1001","1001"),
'O':("010","101","101","101","010"),'P':("110","101","110","100","100"),
'Q':("0110","1001","1001","1011","0111"),'R':("110","101","110","101","101"),
'S':("011","100","010","001","110"),'T':("111","010","010","010","010"),
'U':("101","101","101","101","111"),'V':("101","101","101","101","010"),
'W':("10101","10101","10101","10101","01010"),'X':("101","101","010","101","101"),
'Y':("101","101","010","010","010"),'Z':("111","001","010","100","111"),
'1':("010","110","010","010","111"),'9':("111","101","111","001","110"),
'8':("111","101","111","101","111"),'6':("011","100","111","101","111"),
' ':("00",)*5, '/':("001","001","010","100","100"),'.':("0","0","0","0","1")}
def lettering(d,x,y,s,ink,scale=1,spacing=1):
    for char in s:
        g=FONT[char]
        for j,row in enumerate(g):
            for i,v in enumerate(row):
                if v=="1":d.rectangle((x+i*scale,y+j*scale,x+(i+1)*scale-1,y+(j+1)*scale-1),fill=ink)
        x+=len(g[0])*scale+spacing
    return x

def ink(rows,width=24,height=16):
    """1=contour, 2=local color, 3=moonlit accent, .=transparent."""
    im=Image.new("P",(width,height)); px=im.load()
    for y,row in enumerate(rows.strip().split()):
        assert len(row)<=width and y<height,(width,height,row)
        for x,c in enumerate(row):px[x,y]=int(c) if c!="." else 0
    return im
HAIR=ink("""
.........11111
.......112332211
......123322222211
.....12332211323321
.....123221222332221
....1222212332212321
....12321233221123211
....12321122212232121
...122321132212322121
...122211232112321221
..12221123211221122321
..1231.123211221.12221
.1221..122112221..12231
..121..121..1221..11221
...11..11....121....121
.............11.....11
""")
HAIR=HAIR.point(lambda p:2 if p==3 else p)
for curl in [[(6,7),(7,4),(10,2),(12,2)],[(13,4),(15,3),(17,4),(17,6),(15,8)],
             [(8,9),(7,11),(5,12)],[(18,9),(19,11),(20,12)]]:
    ImageDraw.Draw(HAIR).line(curl,fill=3)
VEST=ink("""
......1111....1111
....1133221111223311
...133322222222223321
...122331111111133221
..11122233333333222111
..12122211111111222121
..12122213311331222121
..12122211333311222121
.1221222111331112221121
.1211222113131112221121
1121.122111311112211121
1211.122111111112211121
121...1222222222321.121
.11...112322222321..11
.......13322222331
.......11111111111
""")
# Sleeves and forearms change angles in opposition to the leading foot.
def vest_frame(phase):
    im=VEST.copy();d=ImageDraw.Draw(im)
    d.rectangle((0,5,4,15),fill=0);d.rectangle((19,5,23,15),fill=0)
    def arm(points,light):
        d.line(points,fill=1,width=4);d.line(points[:2],fill=2,width=1)
        x,y=points[-1];d.line((x,y,x,y+1),fill=light)
    swings = (
        ([(4,5),(2,8),(0,9)], [(19,5),(21,9),(18,13)]),
        ([(4,5),(3,7),(5,7)], [(19,5),(21,9),(21,13)]),
        ([(4,5),(2,9),(5,13)], [(19,5),(21,8),(23,9)]),
        ([(4,5),(2,9),(2,13)], [(19,5),(20,7),(18,7)]),
    )
    left,right = swings[phase]
    arm(left,3 if phase>=2 else 2)
    arm(right,3 if phase<2 else 2)
    # A curved shoulder yoke frames the dark patch, with a skull in negative space.
    d.line([(5,3),(8,4),(15,4),(18,3)],fill=3)
    d.point((6,5),fill=3);d.point((17,5),fill=3)
    d.rectangle((7,5,16,12),fill=1)
    for y,row in enumerate(("#......#","##....##",".######.","..####..","...##...")):
        for x,pixel in enumerate(row):
            if pixel=="#": d.point((8+x,6+y),fill=3)
    d.line((7,13,16,13),fill=2);d.point((8,13),fill=3)
    return im
LEG_A=ink("""
......111111111111
......122222122221
......122221222221
......122211122221
.......1222112221
.......12221.1221
.......1221..12221
......12221...1221
......1221....13331
.....12221....13331
.....1221......111
.....1221
....11221
...113331
...133331
....11111
""")
LEG_B=ink("""
......111111111111
......122222122221
......122221222221
.......12221122211
.......12221.12221
........1221..1221
........1221...1221
........1221...1331
........1221..13331
........1221...1111
........1221
........1221
.......11221
.......13331
......133331
.......11111
""")
TUCKET=ink("""
......111111111111
.....12222212222221
....1222222112222221
...12222111..11222221
..122221.......1222221
..12221.........133331
..113331........133331
..133331.........11111
...11111
""")
SLIDE_HAIR=ink("""
.....1111111
...1123322211
..122322233221
.12332122233211
1233212321123321
122123322122222211
11212221122211222111
.12212122212212332221
..121112211221122211111
...11.121...111.12222211
......11.........111.11
""")
SLIDE_VEST=ink("""
........111111
....1111223232111
..11222222222222211
.1221122111113222211
1231.1221333112222321
111..1221313112222211
.....112213112233211
.......1122222211
.........1111111
""")
SLIDE_LEGS=ink("""
...........1111111
......11111222222111
....112222222221222111
...122222222211.1122221
..12222221111....133331
.11222311.........13331
1333311............1111
133311
.1111
""")

def bank_parts(phase):
    passing = phase&1
    legs = LEG_B if passing else LEG_A
    if phase>=2:
        legs = legs.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    hair = HAIR.copy()
    draw = ImageDraw.Draw(hair)
    draw.line([(7,10),(4,11),(2,10 if passing else 12),(0,11)],fill=1,width=2)
    draw.line([(6,10),(4,11),(2,11)],fill=2)
    coat = vest_frame(phase)
    draw = ImageDraw.Draw(coat)
    draw.rectangle((19,5,23,15),fill=0)
    outside = [(18,5),(21,7 if passing else 9),(23,9 if passing else 11)]
    draw.line(outside,fill=1,width=3)
    draw.line(outside[:2],fill=2,width=1)
    draw.point(outside[-1],fill=3)
    return [(2,-15,legs,2),(-3,-28-passing,coat,1),(-6-passing,-38-passing,hair,0)]

def pose_parts(pose):
    """Parts use offsets relative to the midpoint between shoes."""
    if pose<4:
        phase=pose; passing=phase%2
        legs=(LEG_B if passing else LEG_A)
        if phase in (2,3):legs=legs.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        sway=(0,1,0,-1)[phase]
        hair=HAIR.copy()
        if passing:
            # The ends lag the shoulder on the two passing frames of each stride.
            brush=ImageDraw.Draw(hair)
            if phase==1:
                brush.line([(5,10),(3,12),(1,12),(0,11)],fill=1)
                brush.line([(4,11),(3,12),(2,12)],fill=2)
            else:
                brush.line([(19,9),(21,11),(22,10),(23,10)],fill=1)
                brush.line((20,10,21,11),fill=2)
        return [(0,-15,legs,2),(sway,-28-passing,vest_frame(phase),1),(sway,-39-passing,hair,0)]
    if pose==4:
        return bank_parts(0)
    if pose==5:
        # The lower jump frame folds at the knees near takeoff and touchdown.
        return [(0,-11,TUCKET,2),(0,-25,vest_frame(1),1),(0,-37,HAIR,0)]
    if pose==6:
        # The trailing heel folds higher at the apex. The lower takeoff/landing
        # pose keeps its broader two-boot silhouette.
        legs=ink("""
......111111111111
.....12222212222221
....1222221112222221
...1222211...11222221
..122221......1133321
..12221.......133331
..113331.......1111
..133331
...11111
""")
        coat=vest_frame(0);d=ImageDraw.Draw(coat)
        for x in (0,19):d.rectangle((x,5,x+4,15),fill=0)
        for pts in [[(4,6),(2,8),(0,5)],[(19,5),(22,7),(23,3)]]:
            d.line(pts,fill=1,width=4);d.line(pts[:2],fill=2,width=1)
            x,y=pts[-1];d.point((x,y),fill=3)
        hair=HAIR.copy();d=ImageDraw.Draw(hair)
        d.line([(4,8),(2,9),(0,8)],fill=1,width=2);d.line((1,8,3,9),fill=3)
        d.line([(19,8),(21,9),(23,7)],fill=1,width=2);d.line((21,9,23,7),fill=2)
        return [(0,-9,legs,2),(0,-24,coat,1),(0,-34,hair,0)]
    if pose==7:
        # Tuck the chin low, keep the back horizontal, and brace on one heel.
        return [(1,-8,SLIDE_LEGS,2),(2,-14,SLIDE_VEST,1),(-2,-20,SLIDE_HAIR,0)]
    # Eddie throws out a hand while the right foot skids behind the other.
    coat=vest_frame(0);d=ImageDraw.Draw(coat)
    d.rectangle((19,5,23,15),fill=0)
    d.line([(18,7),(21,5),(23,5),(23,3)],fill=1,width=3)
    d.line([(18,7),(21,5),(23,5),(23,3)],fill=2,width=1);d.point((23,3),fill=3)
    legs=Image.new("P",(24,16));d=ImageDraw.Draw(legs)
    d.polygon([(4,0),(16,0),(18,5),(22,7),(21,10),(17,9),(14,7),(11,4),(10,8),(9,12),(5,12),(6,8)],fill=2,outline=1)
    d.line([(7,9),(6,12),(3,13)],fill=1,width=4)
    d.line((3,13,7,13),fill=3);d.line((3,14,7,14),fill=3)
    d.line((18,7,21,8),fill=3);d.line((18,8,21,9),fill=3);d.line((8,3,6,8),fill=2)
    hair=HAIR.copy()
    d=ImageDraw.Draw(hair)
    d.line([(6,9),(4,8),(2,8),(0,7)],fill=1,width=2)
    d.line((2,8,5,9),fill=3)
    return [(3,-14,legs,2),(-2,-25,coat,1),(-6,-35,hair,0)]

def pairs(img):
    for y in range(0,img.height,16):
        for x in range(0,img.width,8):
            tile=img.crop((x,y,x+8,y+16))
            if tile.getbbox():yield x,y,tile

def pack(img):
    raw=[]
    for y in range(img.height):
        for bit in (0,1):
            b=0
            for x in range(8):b=(b<<1)|((img.getpixel((x,y))>>bit)&1)
            raw.append(b)
    return tuple(raw)
def carray(f,typ,name,seq,n=20):
    f.write(f"const {typ} {name}[] = {{\n")
    for i in range(0,len(seq),n):f.write("    "+",".join(map(str,seq[i:i+n]))+",\n")
    f.write("};\n")
def packed_eddie(pose, bank_step=0):
    """Slice the assembled running figure into touching 16px bands.

    Each occupied screen row then uses only three Eddie objects. Preserving large
    areas of one palette per band leaves capacity on that row for a broad hazard.
    """
    parts = bank_parts(bank_step) if bank_step else pose_parts(pose)
    straight = pose in (0,1,2,3)
    # Put the lower half of the sliding vest in the same tile band as
    # the boots, where it can keep its denim colors below the hair.
    base=-29 if pose==7 else parts[-1][1]-(0 if pose==8 else 1)
    pixels={}
    for dx,dy,im,pal in parts:
        for y in range(im.height):
            for x in range(im.width):
                val=im.getpixel((x,y))
                if val:pixels[(dx+x,dy+y)]=(pal,val)
    result=[]
    for y0 in range(base,max(y for x,y in pixels)+1,16):
        # The spread arms and skidding shoe shift between bands. Fit the
        # hardware objects to the ink so no pose exceeds four per scanline.
        xs=[x for x,y in pixels if y0<=y<y0+16]
        left,right=(0,24) if straight else (min(xs),max(xs)+1)
        for x0 in range(left,right,8):
            region=[pixels.get((x,y)) for y in range(y0,y0+16) for x in range(x0,x0+8)]
            if not any(region):continue
            pal=max((0,1,2),key=lambda p:sum(1 for v in region if v and v[0]==p))
            tile=Image.new("P",(8,16))
            data=[]
            for value in region:
                if value is None:data.append(0);continue
                orig,v=value
                if orig==pal or v==1:data.append(v);continue
                c=rgb(OBJ[orig][v])
                k=min(range(1,4),key=lambda k:sum((a-b)**2 for a,b in zip(c,rgb(OBJ[pal][k]))))
                data.append(k)
            tile.putdata(data)
            result.append((x0-12,y0,tile,pal))
    return result

def color_img(img,p,palettes=OBJ):
    im=Image.new("RGBA",img.size)
    for y in range(img.height):
        for x in range(img.width):
            idx=img.getpixel((x,y))
            if idx:im.putpixel((x,y),(*rgb(palettes[p][idx]),255))
    return im
def palette555(pal):
    return [(round(rgb(c)[0]*31/255)|round(rgb(c)[1]*31/255)<<5|round(rgb(c)[2]*31/255)<<10) for p in pal for c in p]

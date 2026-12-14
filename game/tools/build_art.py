"""Pack the gameplay sprites, HUD type and cold-boot dedication."""

from pathlib import Path
from PIL import Image, ImageDraw

from forest_hills_art import carray, color_img, lettering, pack, pairs, rgb
from obstacle_art import cel as obstacle_cel, sheet as obstacle_sheet
from runner_art import runner_art

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ART = ROOT / "art"
GLYPHS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-:!<>+./@"
FONT = {
    " ": "00000 00000 00000 00000 00000 00000 00000",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 10000 11110 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 00100 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00010 01100",
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111",
    "D": "11100 10010 10001 10001 10001 10010 11100",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 11001 10101 10011 10011 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 01010 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "-": "00000 00000 00000 11111 00000 00000 00000",
    ":": "00000 00000 00100 00000 00100 00000 00000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    "<": "00010 00110 01100 11000 01100 00110 00010",
    ">": "01000 01100 00110 00011 00110 01100 01000",
    "+": "00000 00100 00100 11111 00100 00100 00000",
    ".": "00000 00000 00000 00000 00000 00000 00100",
    "/": "00001 00001 00010 00100 01000 10000 10000",
    # The HUD's last slot is the miniature cassette for a completed line.
    "@": "0000000 1111111 1000001 1010101 1111111 1100011 0111110",
}


def font_tiles():
    tiles = []
    for c in GLYPHS:
        im = Image.new("P", (8, 8))
        for y, row in enumerate(FONT[c].split()):
            for x, pixel in enumerate(row):
                if pixel == "1":
                    im.putpixel((x+(c!='@'),y+1),3)
        tiles.extend(pack(im))
    with (SRC / "font_data.h").open("w") as out:
        carray(out,"uint8_t","font_tiles",tiles)
    with (SRC / "font_glyphs.h").open("w") as out:
        out.write(f'static const char glyphs[] = "{GLYPHS}";\n')
        out.write(f"#define FONT_COUNT {len(GLYPHS)}u\n")


def small_art(runner_palettes):
    source = Image.open(ART/"storm"/"Pickups.png")
    if source.mode != "P" or source.size != (128,32) or source.info.get("transparency") != 0:
        raise ValueError("Export the 128x32 indexed Aseprite source with color zero transparent")
    colors = source.getpalette()
    slots = {5:10, 7:7}
    palettes = [*runner_palettes, None, ["#000000"]*4, None, None, None]
    for slot, initial in slots.items():
        palettes[slot] = ["#000000"] + [
            "#"+"".join(f"{channel:02x}" for channel in colors[i*3:i*3+3])
            for i in range(initial,initial+3)
        ]
    bat_inks = obstacle_sheet("bat")[1]
    if obstacle_sheet("glide")[1] != bat_inks:
        raise ValueError("Use the same bat inks for all three wing drawings")
    for slot, inks in ((6, bat_inks[:3]), (3, bat_inks[3:])):
        palettes[slot] = ["#000000", *("#%02x%02x%02x" % ink for ink in inks)]

    def get(column,row,palette):
        if palette == 3:
            cell = obstacle_cel("glide", 5+column//2) if row else obstacle_cel("bat", 10+column)
            initial = 4
        elif palette == 6:
            cell = obstacle_cel("glide", column) if row == 3 else obstacle_cel("bat", 2*column+row-1)
            initial = 1
        else:
            cell = source.crop((32*column,16*row,32*column+32,16*row+16))
            initial = slots[palette]
        box=cell.getbbox()
        if not box:
            raise ValueError(f"Missing sprite at sheet column {column+1}, row {row+1}")
        cell=cell.crop(box)
        lookup=[0]*256
        for n in range(3):
            lookup[initial+n]=n+1
        if any(value and not lookup[value] for _,value in cell.getcolors()):
            raise ValueError(f"Wrong object colors in sheet column {column+1}, row {row+1}")
        cell=cell.point(lookup)
        if cell.width>24 or cell.height>16:
            raise ValueError("Keep small objects within three 8x16 hardware sprites")
        return cell, box

    return get,palettes


def sprite_studies(panels,palettes):
    # Show the same ink and centering used by the live game, including the
    # hardware-mirrored bank-right poses and every perspective size.
    columns,width,height=5,112,119
    sheet=Image.new("RGB",(columns*width,((len(panels)+columns-1)//columns)*height),"#141b2a")
    pen=ImageDraw.Draw(sheet)
    for index,(label,parts,mirror) in enumerate(panels):
        left=(index%columns)*width
        top=(index//columns)*height
        pen.rectangle((left+3,top+3,left+width-4,top+height-4),fill="#31364a")
        pen.line((left+8,top+95,left+width-9,top+95),fill="#495066")
        pen.text((left+8,top+101),label,fill="#e8dfcc")
        for x,y,im,palette in parts:
            part=color_img(im,palette,palettes)
            if mirror:
                x=-x-im.width
                part=part.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            part=part.resize((part.width*2,part.height*2),Image.Resampling.NEAREST)
            sheet.paste(part,(left+width//2+x*2,top+93+y*2),part)
    sheet.save(ART/"sprite-studies.png")


# The wave is still on the LCD after its one collision sample. Keep its
# projection independent from the road's near clip plane. The tails fan
# out smoothly, including when a fast stride skips over the contact point.
WAVE_EXIT = 16
# Road units ahead, lane offset, and the three shoulder heights on the LCD.
FLIGHT_KEYS = (
    (150,  9,  56,  49,  52),
    ( 98, 12,  61,  54,  57),
    ( 46, 16,  70,  62,  63),
    ( 17, 22,  87,  71,  69),
    (  5, 33,  97,  81,  79),
    # Cross each lane before fanning out. Separate the three 16px
    # object rows as they enter Eddie's silhouette, even in pursuit.
    (  0, 35, 106,  90,  80),
    ( -4, 37, 124, 108,  92),
    ( -8, 40, 142, 126, 110),
    (-12, 51, 160, 144, 128),
    (-16,104, 180, 164, 148),
)


def flight(ahead):
    for (far,*start), (near,*end) in zip(FLIGHT_KEYS,FLIGHT_KEYS[1:]):
        if near <= ahead <= far:
            span=far-near
            pose=[a+((b-a)*(far-ahead)+span//2)//span for a,b in zip(start,end)]
            size=sum(ahead<=n for n in (97,46,17,5))
            return (*pose,size)
    raise ValueError(f"Bat projection outside the authored range: {ahead}")


def check_flight(entries, groups, starts):
    """Check every projected distance against the packed 8×16 object boxes."""
    def rows(cel, anchor):
        first, count = groups[cel]
        load = [0]*144
        for _, dy, _, _ in entries[first:first+count]:
            for y in range(max(0,anchor+dy),min(144,anchor+dy+16)):
                load[y]+=1
        return load

    # Every wing angle must retain its footprint, even the empty rows.
    for family, count in (("SWOOP",5),("CHASE",2)):
        for size in range(count):
            start=starts[family]+3*size
            assert rows(start,64)==rows(start+1,64)==rows(start+2,64)

    # Conservatively combine the tallest Eddie row with the busiest
    # pursuer row. Tapes and other encounters are checked in the emulator.
    runner=[rows(i,128) for i in range(starts["CHASE"])]
    runner.extend(rows(i,128-h) for i in (5,6) for h in range(1,31))
    eddie=list(map(max,zip(*runner)))
    close=starts["CHASE"]+3
    chase=[rows(close,y) for y in (*range(108,113),*range(130,135))]
    hunters=list(map(max,zip(*chase)))
    previous=(0,0,0,0,0)
    for ahead in range(150,-WAVE_EXIT-1,-1):
        sample=flight(ahead)
        assert all(a>=b for a,b in zip(sample,previous)), (ahead, sample, previous)
        previous=sample
        dx, left, center, right, size = sample
        wings=[rows(starts["SWOOP"]+size*3,y) for y in (left,center,right)]
        for y, counts in enumerate(zip(*wings)):
            shadow = int(size<4 and y>=127)
            assert sum(counts)+eddie[y]+hunters[y]+shadow<=10, (ahead,y)
    assert dx>=92 and center-7>=144 and left-7>=144


def sprites():
    entries, groups, graphics, dictionary = [], [], [], {}
    def add(parts):
        start = len(entries)
        for dx,dy,image,palette in parts:
            padded = Image.new("P", ((image.width+7)//8*8,(image.height+15)//16*16))
            padded.paste(image)
            for x,y,tile in pairs(padded):
                key = pack(tile)
                if key not in dictionary:
                    number = len(graphics)
                    graphics.append(key)
                    for flags, variant in [
                        (0,tile), (32,tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)),
                        (64,tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)),
                        (96,tile.transpose(Image.Transpose.ROTATE_180)),
                    ]:
                        dictionary.setdefault(pack(variant),(number,flags))
                idx,flags = dictionary[key]
                entries.append((dx+x,dy+y,idx,flags|palette))
        groups.append((start,len(entries)-start))

    runner_palettes, runner_frames = runner_art()
    get,palettes = small_art(runner_palettes)
    panels,banks = [],[]
    labels = ("Run left plant", "Run left pass", "Run right plant", "Run right pass",
              "Left bank plant", "Jump rise / land", "Jump tuck", "Duck slide", "Stumble")
    for pose,label in enumerate(labels):
        parts=runner_frames[pose]
        add(parts)
        if pose==4:
            banks.append(parts)
        panels.append((label,parts,False))
    for step in range(1,4):
        parts=runner_frames[8+step]
        add(parts)
        banks.append(parts)
        panels.append((f"Left bank {step+1}",parts,False))
    for phase,parts in enumerate(banks,1):
        panels.append((f"Right bank {phase}",parts,True))
    for pose,label in ((12,"Slide extension"),(13,"Stumble recovery")):
        parts=runner_frames[pose]
        add(parts)
        panels.append((label,parts,False))
    assert all(count<=9 for _,count in groups)
    starts={}
    def add_small(family,column,row,palette,dy,label):
        starts.setdefault(family,len(groups))
        im,box=get(column,row,palette)
        # Wing joints share a flight line in the editable 32×16 cell.
        # A moving wingtip must never move the body when the packer trims it.
        dx=box[0]-16
        top=box[1]-8 if family in ("CHASE","SWOOP") else dy(im)
        packed=im
        if family in ("SWOOP","CHASE"):
            # A wing passes through a flatter silhouette between beats.
            # Preserve even its transparent rows to keep OAM occupancy
            # constant. At the near exit a single extra row can clip Eddie.
            first = (-14,-13,-4,-5,-7)[column] if family=="SWOOP" else (-5,-7)[column//2]
            assert 0 <= top-first <= 16-im.height
            packed=Image.new("P",(im.width,16))
            packed.paste(im,(0,top-first))
            top=first
        elif family == "CASSETTE":
            # Empty rows sit above grounded tapes.
            # Rows below them would compete with the welcome sign or vine arch.
            padding=16-im.height
            packed=Image.new("P",(im.width,16))
            packed.paste(im,(0,padding))
            top-=padding
        add([(dx,top,packed,palette)])
        # Objects use different pivots in play, so center all small frame
        # samples near the middle of the source-proof cell.
        panels.append((label,[(-(im.width//2),-30-im.height//2,im,palette)],False))

    strokes = ("up", "glide", "down")
    for size in range(2):
        for flap, label in enumerate(strokes):
            add_small("CHASE",size*2+(flap==2),int(flap==1),3,None,
                      f"Rear {('far','near')[size]} {label}")
    for size in range(2):
        add_small("SHADOW",size,1,5,lambda im:-1,f"Shadow {('air','ground')[size]}")
    for size in range(4):
        add_small("CASSETTE",size,0,7,lambda im:-im.height,f"Cassette {size+1}")
    resident = len(graphics)
    for size in range(5):
        for row, label in zip((1,3,2), strokes):
            add_small("SWOOP",size,row,6,None,f"Front {size+1} {label}")
    # The fall borrows the end of the incoming wing strip after a committed loss.
    # No other object, including either size of pursuer, may use that space.
    assert resident <= 92, "Permanent actors overlap fall patterns"
    assert 64 < len(graphics) <= 102 and len(entries) < 256, "Sprite tiles overlap the HUD or exceed the piece table"
    with (SRC/"sprite_data.h").open("w") as out:
        carray(out,"uint8_t","obj_tiles",[b for g in graphics for b in g])
        # All actor swatches are authored on the native RGB555 grid.
        colors = [rgb(ink) for palette in palettes for ink in palette]
        if any(channel % 8 for color in colors for channel in color):
            raise ValueError("Sprite palette colors must use native eight-step channels")
        carray(out,"uint16_t","obj_palettes",[(r>>3) | ((g>>3)<<5) | ((b>>3)<<10) for r,g,b in colors])
        # Store both facings in hardware order, including screen bias, tile
        # number and bank. Drawing only adds the actor origin to Y and X.
        for name,mirror in (("obj_pieces",False),("obj_mirrored",True)):
            out.write(f"static const struct art_piece {name}[] = {{\n")
            for x,y,idx,attrs in entries:
                dx=-x if mirror else x+8
                flags=(attrs ^ (32 if mirror else 0)) | (8 if idx>=64 else 0)
                out.write(f"    {{{y+16},{dx},{(idx%64)*2},{flags}}},\n")
            out.write("};\n")
        out.write("static const struct art_cel obj_cels[] = {\n")
        for i,n in groups:
            out.write(f"    {{{i},{n}}},\n")
        out.write(f"}};\n#define OBJ_PAIRS {len(graphics)}u\n")
        out.write(f"#define RESIDENT_PAIRS {resident}u\n")
        for family,index in starts.items():
            out.write(f"#define CEL_{family} {index}u\n")
        # Perspective divisions are constant for a given distance. Resolve
        # the screen position and artwork once, including signed truncation.
        out.write("static const struct pickup_pose pickup_poses[] = {\n")
        # Quantizing the horizon correction separately pulled a tape
        # backwards near 59, 58 and 47. Hold the last visible depth until
        # the nearer projection catches up. Contact remains at the boots.
        depths = [0]*149
        deepest = 0
        for ahead in reversed(range(149)):
            deepest = max(deepest,1260//(ahead+17)+min(5,ahead//12))
            depths[ahead] = deepest
        assert depths[0]==74 and depths[-1]==12
        for depth in depths:
            y=54+depth
            size=sum(y>=n for n in (73,88,108))
            out.write(f"    {{{(depth*34+37)//74},{y-2},{size}}},\n")
        out.write("};\nstatic const struct flight_pose flight_poses[] = {\n")
        out.write(f"#define WAVE_LAST {WAVE_EXIT}\n")
        check_flight(entries,groups,starts)
        for ahead in range(-WAVE_EXIT,151):
            dx, left, center, right, size = flight(ahead)
            out.write(f"    {{{dx},{left},{center},{right},{size}}},\n")
        out.write("};\n")
    sprite_studies(panels,palettes)
    print(f"{len(graphics)} of 102 available sprite tile pairs, {resident} resident")


def fall_tiles():
    # The loss animation masks a column at a time with the foreground lip.
    # Keep unflipped patterns and native palette numbers for the masked copies.
    source = Image.open(ART / "storm" / "Fall.png")
    runner = Image.open(ART / "storm" / "Runner.png")
    if (source.mode != "P" or source.size != (32, 48) or source.info.get("transparency") != 0
            or source.getextrema()[1] > 9 or source.getpalette()[:30] != runner.getpalette()[:30]):
        raise ValueError("The fall pose must use the runner's native cell and palette")
    pieces, patterns, columns = [], [], []
    for y in range(0, source.height, 16):
        band = source.crop((0, y, 32, y + 16))
        for palette in range(3):
            first = palette * 3 + 1
            local = band.point(lambda v: v - first + 1 if first <= v < first + 3 else 0)
            while (box := local.getbbox()):
                x = min(box[0], 24)
                if x not in columns:
                    columns.append(x)
                pieces.append((columns.index(x), y, palette))
                patterns.extend(pack(local.crop((x, 0, x + 8, 16))))
                local.paste(0, (x, 0, x + 8, 16))
    with (SRC / "fall_data.h").open("w") as out:
        out.write("/* Packed from the native rift loss pose by tools/build_art.py. */\n")
        carray(out, "static uint8_t", "fall_columns", columns)
        out.write("static const struct FallPiece fall_pieces[] = {\n")
        for column, y, palette in pieces:
            out.write(f"    {{{column},{y},{palette}}},\n")
        out.write(f"}};\n#define FALL_COUNT {len(pieces)}u\n")
        carray(out, "static uint8_t", "fall_source", patterns)


def dedication():
    with Image.open(ART / "dedication.png") as image:
        if image.mode != "P" or image.size != (160, 144) or image.getextrema()[1] > 3:
            raise ValueError("Dedication must be a 160 by 144 indexed PNG using colors 0–3")
        palette = image.getpalette()[:12]
        # The player displays this same card while the emulator powers up.
        player_art = ART.parents[1] / "preview/player"
        if player_art.is_dir():
            opening_card = image.copy()
            opening_card.putpalette([channel & 0xf8 for channel in palette])
            opening_card.save(player_art / "dedication.png", bits=2, optimize=True)
        tiles, pieces = {}, []
        for y in range(0, 144, 8):
            row_count = 0
            for x in range(0, 160, 8):
                tile = pack(image.crop((x, y, x + 8, y + 8)))
                if any(tile):
                    pieces.extend((x + 8, y + 16, tiles.setdefault(tile, len(tiles))))
                    row_count += 1
            if row_count > 10:
                raise ValueError("Dedication exceeds the ten-sprite scanline limit")
        if len(pieces) // 3 > 40 or len(tiles) > 64:
            raise ValueError("Dedication exceeds its OAM or reserved tile space")

    with (SRC / "dedication_data.h").open("w") as out:
        out.write("/* Generated by tools/build_art.py from art/dedication.png. */\n")
        carray(out, "uint8_t", "dedication_tiles", [byte for tile in tiles for byte in tile])
        carray(out, "uint8_t", "dedication_objects", pieces)
        colors = []
        for i in range(0, 12, 3):
            r, g, b = palette[i:i + 3]
            colors.append(f"RGB8({r}, {g}, {b})")
        carray(out, "palette_color_t", "dedication_colors", colors)


if __name__ == "__main__":
    font_tiles()
    sprites()
    fall_tiles()
    dedication()

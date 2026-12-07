"""Build the original Eddie art and native demobat, cassette and menu tiles."""

from pathlib import Path
from PIL import Image, ImageDraw

from cover import illustration, score_digits
from forest_hills_art import OBJ, carray, color_img, lettering, pack, packed_eddie, palette555, pairs

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ART = ROOT / "art"
GLYPHS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-:!<>+./'"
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
    "'": "00100 00100 01000 00000 00000 00000 00000",
}


def font_tiles():
    tiles = []
    for c in GLYPHS:
        im = Image.new("P", (8, 8))
        for y, row in enumerate(FONT[c].split()):
            for x, pixel in enumerate(row):
                if pixel == "1":
                    im.putpixel((x+1,y+1),3)
        tiles.extend(pack(im))
    with (SRC / "font_data.h").open("w") as out:
        carray(out,"uint8_t","font_tiles",tiles)
        out.write(f'static const char glyphs[] = "{GLYPHS}";\n')
        out.write(f"#define FONT_COUNT {len(GLYPHS)}u\n")


def small_art():
    source = Image.open(ART/"small-sprites.png")
    if source.mode != "P" or source.size != (160,80) or source.info.get("transparency") != 0:
        raise ValueError("Export the 160x80 indexed Aseprite source with color zero transparent")
    colors = source.getpalette()
    slots = {3:1, 5:10, 6:4, 7:7}
    palettes = [*OBJ, None, ["#000000"]*4, None, None, None]
    for slot, initial in slots.items():
        palettes[slot] = ["#000000"] + [
            "#"+"".join(f"{channel:02x}" for channel in colors[i*3:i*3+3])
            for i in range(initial,initial+3)
        ]

    def get(column,row,palette):
        cell=source.crop((32*column,16*row,32*column+32,16*row+16))
        box=cell.getbbox()
        if not box:
            raise ValueError(f"Missing sprite at sheet column {column+1}, row {row+1}")
        cell=cell.crop(box)
        initial=slots[palette]
        lookup=[0]*256
        for n in range(3):
            lookup[initial+n]=n+1
        if any(value and not lookup[value] for _,value in cell.getcolors()):
            raise ValueError(f"Wrong object colors in sheet column {column+1}, row {row+1}")
        cell=cell.point(lookup)
        if cell.width>24 or cell.height>16:
            raise ValueError("Keep small objects within three 8x16 hardware sprites")
        return cell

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

    get,palettes = small_art()
    panels,banks = [],[]
    labels = ("Run left plant", "Run left pass", "Run right plant", "Run right pass",
              "Left bank plant", "Jump rise / land", "Jump tuck", "Duck slide", "Stumble")
    for pose,label in enumerate(labels):
        parts=packed_eddie(pose)
        add(parts)
        if pose==4:
            banks.append(parts)
        panels.append((label,parts,False))
    for step in range(1,4):
        parts=packed_eddie(4,step)
        add(parts)
        banks.append(parts)
        panels.append((f"Left bank {step+1}",parts,False))
    for phase,parts in enumerate(banks,1):
        panels.append((f"Right bank {phase}",parts,True))
    assert all(count<=9 for _,count in groups)
    starts={}
    def add_small(family,column,row,palette,dy,label):
        starts.setdefault(family,len(groups))
        im=get(column,row,palette)
        parts=[(-(im.width//2),dy(im),im,palette)]
        add(parts)
        # Objects use different pivots in play, so center all small frame
        # samples near the middle of the source-proof cell.
        panels.append((label,[(-(im.width//2),-30-im.height//2,im,palette)],False))

    for size in range(2):
        for flap in range(2):
            add_small("CHASE",size*2+flap,0,3,lambda im:-7,
                      f"Rear {('far','near')[size]} {('up','down')[flap]}")
    for size in range(2):
        add_small("SHADOW",size,4,5,lambda im:-1,f"Shadow {('air','ground')[size]}")
    for size in range(4):
        add_small("CASSETTE",size,3,7,lambda im:-im.height,f"Cassette {size+1}")
    for size in range(5):
        for flap in range(2):
            add_small("SWOOP",size,1+flap,6,lambda im:-(im.height//2),
                      f"Front {size+1} {('up','down')[flap]}")
    assert 64<len(graphics)<=128 and len(entries)<256, "Sprite tile or piece budget exceeded"
    with (SRC/"sprite_data.h").open("w") as out:
        carray(out,"uint8_t","obj_tiles",[b for g in graphics for b in g])
        carray(out,"uint16_t","obj_palettes",palette555(palettes))
        out.write("static const struct art_piece obj_pieces[] = {\n")
        for x,y,idx,attrs in entries:
            out.write(f"    {{{x},{y},{idx},{attrs}}},\n")
        out.write("};\nstatic const struct art_cel obj_cels[] = {\n")
        for i,n in groups:
            out.write(f"    {{{i},{n}}},\n")
        out.write(f"}};\n#define OBJ_PAIRS {len(graphics)}u\n")
        for family,index in starts.items():
            out.write(f"#define CEL_{family} {index}u\n")
    sprite_studies(panels,palettes)
    print(f"{len(graphics)} of 128 sprite tile pairs")


def dedication():
    with Image.open(ART / "dedication.png") as image:
        if image.mode != "P" or image.size != (160, 144) or image.getextrema()[1] > 3:
            raise ValueError("Dedication must be a 160 by 144 indexed PNG using colors 0–3")
        palette = image.getpalette()[:12]
        tiles, tilemap = {}, []
        for y in range(0, 144, 8):
            for x in range(0, 160, 8):
                tile = pack(image.crop((x, y, x + 8, y + 8)))
                tilemap.append(tiles.setdefault(tile, len(tiles)))
        if len(tiles) > 255:
            raise ValueError("Dedication exceeds the background tile limit")

    with (SRC / "dedication_data.h").open("w") as out:
        out.write("/* Generated by tools/build_art.py from art/dedication.png. */\n")
        carray(out, "uint8_t", "dedication_tiles", [byte for tile in tiles for byte in tile])
        carray(out, "uint8_t", "dedication_map", tilemap)
        colors = []
        for i in range(0, 12, 3):
            r, g, b = palette[i:i + 3]
            colors.append(f"RGB8({r}, {g}, {b})")
        carray(out, "palette_color_t", "dedication_colors", colors)


def title_overlays():
    with Image.open(ART / "title-overlays.png") as sprite:
        if sprite.mode != "P" or sprite.size != (160, 120):
            raise ValueError("Title overlays must be a 160 by 120 indexed PNG")
        if sprite.getextrema()[1] > 6:
            raise ValueError("Title overlays use transparent zero and two groups of three colors")
        palette = sprite.getpalette()[:21]

        tiles, pieces = {}, []
        for y in range(0, sprite.height, 8):
            row = []
            for x in range(0, sprite.width, 8):
                tile = sprite.crop((x, y, x + 8, y + 8))
                start, end = tile.getextrema()
                for group, first in enumerate((1, 4)):
                    if end < first or start >= first + 3:
                        continue
                    pixels = tile.point(lambda ink: ink - first + 1 if first <= ink < first + 3 else 0)
                    if not pixels.getbbox():
                        continue
                    tile_id = tiles.setdefault(pack(pixels), len(tiles))
                    row.append((x + 8, y + 16, tile_id, group))
            if len(row) > 10:
                raise ValueError(f"Title overlays exceed ten sprites on row {y}")
            pieces.extend(row)

    if len(pieces) > 40 or len(tiles) > 64:
        raise ValueError("Title overlays exceed the sprite or reserved tile budget")

    inks = ["#{:02x}{:02x}{:02x}".format(*palette[i:i + 3]) for i in range(0, 21, 3)]
    palettes = [[inks[0], *inks[1:4]], [inks[0], *inks[4:7]]]
    return tiles, pieces, palettes


def title():
    image, palettes = illustration(ART / "title-scene.png", FONT)
    image.save(ART / "title.png")

    # Keep the ten runtime score glyphs first, so their map IDs are 0–9 in bank 0.
    dictionary = {pack(tile): digit for digit, tile in enumerate(score_digits(FONT))}
    assert len(dictionary) == 10
    bank_capacity = 192
    ids, attrs = [], []
    for y in range(0, 144, 8):
        for x in range(0, 160, 8):
            tile = image.crop((x, y, x + 8, y + 8))
            palette_indices = {index // 4 for index in tile.getdata()}
            if len(palette_indices) != 1:
                raise ValueError(f"More than one title palette in tile at {x}, {y}")

            bits = pack(tile.point(lambda index: index % 4))
            tile_id = dictionary.setdefault(bits, len(dictionary))
            ids.append(tile_id % bank_capacity)
            attrs.append(palette_indices.pop() | (8 if tile_id >= bank_capacity else 0))

    assert bank_capacity < len(dictionary) <= 2 * bank_capacity
    bank0 = list(dictionary)[:bank_capacity]
    bank1 = list(dictionary)[bank_capacity:]
    overlay_tiles, overlay_pieces, overlay_palettes = title_overlays()
    with (SRC / "title_data.h").open("w") as out:
        out.write("/* Generated by tools/build_art.py. */\n")
        carray(out, "uint8_t", "title_tiles_bank0", [byte for tile in bank0 for byte in tile])
        carray(out, "uint8_t", "title_tiles_bank1", [byte for tile in bank1 for byte in tile])
        carray(out, "uint8_t", "title_map", ids)
        carray(out, "uint8_t", "title_attrs", attrs)
        carray(out, "uint16_t", "title_colors", palette555(palettes))
        carray(out, "uint8_t", "title_obj_tiles", [byte for tile in overlay_tiles for byte in tile])
        carray(out, "uint8_t", "title_obj_positions", [value for piece in overlay_pieces for value in piece])
        carray(out, "uint16_t", "title_obj_colors", palette555(overlay_palettes))
        out.write(f"#define TITLE_BANK0_TILES {len(bank0)}u\n")
        out.write(f"#define TITLE_BANK1_TILES {len(bank1)}u\n")
        out.write(f"#define TITLE_OBJ_FIRST_TILE {bank_capacity}u\n")
        out.write(f"#define TITLE_OBJ_TILE_COUNT {len(overlay_tiles)}u\n")
        out.write(f"#define TITLE_OBJ_COUNT {len(overlay_pieces)}u\n")


if __name__ == "__main__":
    font_tiles()
    sprites()
    dedication()
    title()

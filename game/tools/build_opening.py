"""Pack the four opening shots into unsigned CGB patterns and overlay sprites."""

from io import StringIO

from PIL import Image

from forest_hills_art import carray, pack
from title_hardware import ART, DARK, hardware_color, load_layout, write_map

# A start frees both title poses. Use 0..159 in each VRAM bank for the
# background. Bank 0 carries detail at 160..219 and wings at 220..255.
CARDS = (("gate", 120), ("answer", 121), ("hush", 122), ("choice", 123))
FIRST = 160
FLOCK = 220
WING_INKS = [DARK, (72, 8, 40), (248, 88, 72)]
NOTICE = "/* Generated from art/storm/Opening and Flock by tools/build_panels.py. */\n"


def flock_tiles():
    sheet = Image.open(ART / "Flock.png").convert("RGBA")
    assert sheet.size == (192, 16)
    data = []
    for pose in range(6):
        width = 16 if pose < 3 else 32
        for left in range(0, 32, 8):
            piece = sheet.crop((pose*32+left, 0, pose*32+left+8, 16))
            if width == 16 and left in (0, 24):
                assert not piece.getbbox()
                continue
            tile = Image.new("L", (8, 16))
            for x in range(8):
                for y in range(16):
                    *rgb, a = piece.getpixel((x, y))
                    assert a in (0, 255)
                    if a:
                        tile.putpixel((x, y), 1+WING_INKS.index(tuple(rgb)))
            data.extend(pack(tile))
    assert FLOCK + len(data)//16 == 256
    return data


def shade(ink, step):
    if step > 4:
        # The bolt on the last card briefly lifts the cloud shelf, not the
        # letterbox, the caption or the contrast of the jacket silhouette.
        return {(72,8,40): (112,16,48), (136,0,48): (192,32,64),
                (232,16,56): (248,64,72), (248,88,72): (248,136,112),
                (248,136,112): (248,184,136)}.get(ink, ink)
    return tuple(8*((a*(4-step)+b*step+16)//32) for a, b in zip(DARK, ink))


def card(out, label, bank, image, index):
    layout = bg, obj, boxes = load_layout("Opening", index)
    assert obj[7] == WING_INKS and all(p < 7 for _, _, p in boxes)
    assert len(boxes) + 8 <= 40
    # Reserve the entire travel band of each group in ui_opening.c.
    for y in range(144):
        active = sum(top <= y < top+16 for _, top, _ in boxes)
        moving = 4 if label == "answer" and 24 <= y < 50 else 0
        if label == "choice" and 20 <= y < 47:
            moving = 8
        if active + moving > 10:
            raise ValueError(f"{label}: too many sprites on scanline {y}")
    buf = StringIO()
    buf.write(f"#pragma bank {bank}\n{NOTICE}#include \"ui.h\"\n#include \"ui_panels.h\"\n")
    tiles = {bytes(16): 0}
    pieces = [Image.new("L", (8, 16)) for _ in boxes]
    write_map(buf, label, image, layout, tiles, FIRST, pieces)
    if not FIRST < len(tiles) <= FIRST*2 or FIRST+len(boxes)*2 > FLOCK:
        raise ValueError(f"{label}: {len(tiles)} tiles, {len(boxes)} objects")
    carray(buf, "uint8_t", label+"_tiles", b"".join(tiles))
    carray(buf, "uint8_t", label+"_details", [v for piece in pieces for v in pack(piece)])
    buf.write(f"""
void load_{label}(volatile uint8_t *keys) BANKED {{
    VBK_REG=0;
    ui_upload_tiles(0u,{FIRST}u,{label}_tiles);
    if (*keys & (J_A|J_START)) return;
    VBK_REG=1;
    ui_upload_tiles(0u,{len(tiles)-FIRST}u,{label}_tiles+{FIRST*16});
    VBK_REG=0;
    if (*keys & (J_A|J_START)) return;
    ui_upload_tiles({FIRST}u,{2*len(boxes)}u,{label}_details);
    for (uint8_t row=0;row<18u;row+=6u) {{
        if (*keys & (J_A|J_START)) return;
        uint16_t offset=(uint16_t)row*20u;
        panel_rows(row,6,{label}_map+offset,{label}_attrs+offset,(uint8_t *)0x9c00u);
    }}
}}
""")
    inks = [ink for palette in bg for ink in palette] + [v for p in obj for v in [DARK, *p]]
    carray(out, "uint16_t", label+"_light", [
        hardware_color(shade(ink, step)) for step in range(6 if label == "choice" else 5) for ink in inks])
    carray(out, "uint8_t", label+"_pieces", [
        v for i, (x, y, p) in enumerate(boxes) for v in (y+16, x+8, FIRST+2*i, p)])
    out.write(f"void load_{label}(volatile uint8_t *keys) BANKED;\n")
    return buf.getvalue()


def build_opening(src):
    sheet = Image.open(ART / "Opening.png").convert("RGBA")
    if sheet.size != (160*len(CARDS), 144) or sheet.getchannel("A").getextrema() != (255, 255):
        raise ValueError("Export the four opaque opening cels in one row")
    out = StringIO()
    out.write(NOTICE)
    files = {}
    for i, (label, bank) in enumerate(CARDS):
        frame = sheet.crop((i*160, 0, (i+1)*160, 144)).convert("RGB")
        files[f"opening_{label}.c"] = card(out, label, bank, frame, i)
    out.write(f"#define FLOCK_FIRST {FLOCK}u\n")
    carray(out, "uint8_t", "flock_tiles", flock_tiles())
    files["opening_data.h"] = out.getvalue()
    for name, contents in files.items():
        (src / name).write_text(contents)

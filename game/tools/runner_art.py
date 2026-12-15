"""Pack the indexed Eddie sprite sheet without scaling, re-coloring or compositing."""
from pathlib import Path

from PIL import Image

SOURCE = Path(__file__).resolve().parents[1] / "art" / "storm" / "Runner.png"
# Atlas rows: straight run, bank left, then rise/land, tuck, slide, stumble.
# Right banks use the GBC horizontal tile flip on the left-bank cels.
POSE_CELLS = (0, 1, 2, 3, 4, 8, 9, 10, 11, 5, 6, 7)
ANCHOR = (16, 41)


def runner_art():
    source = Image.open(SOURCE)
    if source.mode != "P" or source.size != (128, 144) or source.info.get("transparency") != 0:
        raise ValueError("Export a 128×144 indexed Eddie atlas with entry zero transparent")
    colors = source.getpalette()
    palettes = [["#000000"] + [
        "#" + bytes(colors[3*i:3*i+3]).hex() for i in range(1+3*slot, 4+3*slot)
    ] for slot in range(3)]
    frames = []
    follow = Image.open(SOURCE.with_name("Motion.png"))
    if (follow.mode != "P" or follow.size != (64, 48) or follow.info.get("transparency") != 0
            or follow.getpalette()[:30] != colors[:30]):
        raise ValueError("Slide and stumble follow-through must match Runner.png")
    for cell in (*POSE_CELLS, 12, 13):
        atlas = source if cell < 12 else follow
        ax, ay = cell%4*32, cell//4*48 if cell < 12 else 0
        frame = []
        for y in range(0, 48, 16):
            used = 0
            band = atlas.crop((ax, ay+y, ax+32, ay+y+16))
            box = band.getbbox()
            if not box:
                continue
            left, _, right, _ = box
            n = (right-left+7)//8
            # Match the origin of repeated hair and banked shoulders, and
            # center both strides on the same two mirrored trouser tiles.
            origin = 4
            if y == 0 and cell in (11, 13):
                origin = 6
            elif y == 16 and 4 <= cell <= 7:
                origin = 3
            elif y == 32 and cell < 8:
                origin = 8 + (cell >= 4)
            start = min(left, max(origin, right-8*n))
            for x in range(start, right, 8):
                tile = band.crop((x, 0, x+8, 16))
                inks = set(tile.getdata()) - {0}
                if not inks:
                    continue
                if max(inks) > 9 or len({(c-1)//3 for c in inks}) != 1:
                    raise ValueError(f"Mixed 8×16 object colors in Eddie cel {cell+1}, tile {x},{y}")
                pal = (min(inks)-1)//3
                local = Image.new("P", (8, 16))
                local.putdata([p-3*pal if p else 0 for p in tile.getdata()])
                # The passing foot clears the asphalt by a pixel. Lift
                # the whole pose, preserving each palette boundary.
                lift = int(cell in (1, 3, 5, 7))
                if cell in (10, 12) and y == 32 and x == 27:
                    # Place the slide's outer boot two rows lower in OAM.
                    # Only its transparent margin moves. Lines 119 and
                    # 120 can then carry a tape, the flock and a long cut.
                    assert not local.crop((0, 0, 8, 2)).getbbox()
                    local = local.crop((0, 2, 8, 18))
                    lift -= 2
                frame.append((x-ANCHOR[0], y-ANCHOR[1]-lift, local, pal))
                used += 1
            if used > 4:
                raise ValueError(f"Eddie cel {cell+1} uses too many objects on one scanline")
        if not 0 < len(frame) <= 9:
            raise ValueError(f"Eddie cel {cell+1} needs {len(frame)} objects; limit is nine")
        frames.append(frame)
    return palettes, frames

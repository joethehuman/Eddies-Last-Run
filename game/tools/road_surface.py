"""Project the editable asphalt and shoulder strips onto the native road plane."""
from collections import Counter
from functools import lru_cache
from math import atan2, hypot, pi
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

SOURCE = Path(__file__).resolve().parents[1] / "art/road-surface.png"
STRIP = 128
REPEAT = 2.4
BEND_RADIUS = 1.40
ROAD_HALF_WIDTH = 1.0
LANE_DIVIDER = .247
# Height of the distant earth bank at sixteen bearings around the horizon,
# in native screen rows below the vanishing point.
DISTANT_BANK = (8, 9, 7, 8, 10, 9, 7, 8, 8, 10, 8, 7, 9, 8, 7, 8)


def bank_profile(x, yaw, focal):
    bearing = atan2(x-79.5, focal) - yaw
    offset = (bearing / (2*pi) * len(DISTANT_BANK)) % len(DISTANT_BANK)
    i = int(offset)
    a, b = DISTANT_BANK[i], DISTANT_BANK[(i+1) % len(DISTANT_BANK)]
    return a + (b-a)*(offset-i)


with Image.open(SOURCE) as master:
    if master.mode != "P" or master.size != (3 * STRIP, 144) or "transparency" in master.info:
        raise ValueError("Export three opaque 128×144 indexed ground strips")
    rgb = master.getpalette()
    COLORS = [tuple(rgb[i:i+3]) for i in range(0, 18, 3)]
GROUND = COLORS[:4]
VERGE = [COLORS[i] for i in (0, 1, 4, 5)]


@lru_cache(None)
def material_mip(across, along):
    """Reduce texel footprints by area so distant one-pixel details fade out."""
    with Image.open(SOURCE) as atlas:
        strips = []
        for n in range(3):
            panel = atlas.crop((n*STRIP, 0, (n+1)*STRIP, atlas.height))
            allowed = (0, 1, 2, 3) if n == 0 else (0, 1, 4, 5)
            if any(i not in allowed for _, i in panel.getcolors()):
                raise ValueError(f"Unexpected material ink on road strip {n+1}")
            panel = panel.point([allowed.index(i) if i in allowed else 0 for i in range(256)])
            paper = 2 if n == 0 else 1
            pixels = bytearray()
            for y in range(0, panel.height, along):
                for x in range(0, STRIP, across):
                    cell = panel.crop((x, y, x+across, y+along)).tobytes()
                    counts = Counter(cell)
                    pixels.append(max(counts, key=lambda ink: (counts[ink], ink == paper)))
            strips.append(pixels)
    return strips, STRIP//across, 144//along


def road_coordinates(x, z, straight):
    """Signed cross-road distance, continuous travel and outward unit normal."""
    if straight:
        return x, z, 1., 0.
    u, v = x+BEND_RADIUS, z+BEND_RADIUS
    if v <= 0 and (u >= 0 or x >= z):
        return x, z, 1., 0.
    exit_station = BEND_RADIUS*(pi/2-1)
    if u <= 0:
        return z, exit_station-u, 0., 1.
    radius = hypot(u, v)
    return radius-BEND_RADIUS, BEND_RADIUS*(atan2(v,u)-1), u/radius, v/radius


def paint_surface(kind, cx, cz, ca, sa, horizon, focal, height):
    ground = Image.new("P", (160, 88))
    zones = Image.new("L", ground.size)
    pixels, outside = ground.load(), zones.load()
    straight = kind == "straight"
    skyline = [bank_profile(x, atan2(sa,ca), focal) for x in range(160)]
    for y in range(ground.height):
        v = 56+y+.5-horizon
        depth = focal*height/v
        pixel = depth/focal
        if v >= 54:
            mip = (1, 1)
        elif v >= 37:
            mip = (2, 2)
        elif v >= 23:
            mip = (2, 4)
        else:
            mip = (4, 8)
        strips, width, length = material_mip(*mip)
        for x in range(ground.width):
            side = (x-79.5)*pixel
            dx, dz = side*ca-depth*sa, side*sa+depth*ca
            across, travel, nx, nz = road_coordinates(cx+dx, cz+dz, straight)
            edge = ROAD_HALF_WIDTH-abs(across)
            row = int((travel % REPEAT)*(length/REPEAT))
            if edge < 0:
                outside[x,y] = 1 if across < 0 else 2
                # Outside the authored verge use its soil tone. Both sides
                # have their own artwork and meet the same continuous lip.
                column = int((-edge)*width/2)
                ink = strips[1 if across<0 else 2][row*width+column] if column<width else 1
                # The graded verge immediately beside the asphalt has only
                # gravel and soil. Low roots grow farther out on the bank.
                # A shallow bank meets the trees. Its profile pans with the
                # camera and fades into the independently painted shoulders.
                if v < 13 and -edge > 5:
                    rise = min(1., (-edge-5)*.5)
                    if v < skyline[x]*rise:
                        ink = 0
                    elif v < (skyline[x]+1.8)*rise:
                        ink = 2
                # The distant lots sit beyond the graded shoulder. Keep
                # this patch of soil continuous under their transparent
                # corners, in the same two inks used by the passing roofs.
                lot_edge = 1.70 if v < 11 else 1.90 if v < 27 else 2.03
                if straight and v < 35 and abs(across) > lot_edge:
                    ink = int(v >= skyline[x]*min(1., max(0., (-edge-5)*.5)))
                if -edge < .66 and ink >= 2:
                    ink = 1
                pixels[x,y] = ink
                continue
            # One screen pixel along the curb normal, including the turning
            # camera. The distant lip remains connected at native resolution.
            footprint = hypot(pixel*(nx*ca+nz*sa), (nx*dx+nz*dz)/v)
            lip = max(.032, footprint*.81)
            if edge < lip:
                ink = 3 if v>=9 else 1
            elif edge < lip+.042:
                ink = 1
            elif (v>=10 and abs(abs(across)-LANE_DIVIDER) < max(.016, footprint*.39)
                  and travel % REPEAT < .93):
                ink = 3
            else:
                column = min(width-1, int((across+1)*width/2))
                ink = strips[0][row*width+column]
            pixels[x,y] = ink

    # A CGB tile can select one four-color palette. Both surface palettes
    # share their soil and shadow exactly. Keep warm roots outside a smooth
    # seven-pixel margin, the farthest a verge pixel can share an 8×8 cell
    # with the pavement in either axis. This margin follows the actual road.
    verge = zones.point([0,1,1] + [0]*253)
    colored_verge = verge.filter(ImageFilter.MinFilter(15))
    muted = ground.point([0, 1, 1, 0] + [0]*252)
    shoulder = ImageChops.subtract(verge, colored_verge).point([0,255]+[0]*254)
    ground.paste(muted, mask=shoulder)
    return ground, zones

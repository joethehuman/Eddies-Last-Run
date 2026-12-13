"""Pack the eight hand-pixeled districts, including both directions of travel."""
from PIL import Image


def road_vistas(sky):
    """Horizon.aseprite is a vertical strip of 160×40 indexed cels below the HUD."""
    if sky.size != (160, 320) or sky.mode != "P" or sky.info.get("transparency") != 0:
        raise ValueError("Export eight indexed district cels with transparency at zero")
    vistas = []
    for i in range(8):
        cel = sky.crop((0, i*40, 160, i*40+40))
        for y, height, colors in ((0, 24, {1,2,3,4}), (24, 16, {5,6})):
            if any(ink not in colors for _, ink in cel.crop((0,y,160,y+height)).getcolors()):
                raise ValueError(f"District {i+1} uses the wrong ink group at row {y}")
        out = Image.new("P", (160, 56))
        out.putpalette(sky.getpalette()[3:])
        out.paste(cel.point([0]+list(range(6))+[0]*249), (0,16))
        vistas.append(out)
    return vistas


def build_sky_assets(sky, tile, mirrored_tiles, bank_file):
    vistas = road_vistas(sky)
    # Bank 0 tiles 16..71, bank 1 tiles 16..109. Bank 1 tiles 110..127
    # remain free for obstacle overflow. Only lossless flips may share art.
    resident = []
    refs = {}
    for view in vistas:
        for y in range(0,56,8):
            for x in range(0,160,8):
                pattern = tile(view,x,y)
                if pattern in refs:
                    continue
                for variant, flip in mirrored_tiles(pattern):
                    refs.setdefault(variant, (len(resident), flip))
                resident.append(pattern)
    if len(resident)>150:
        raise ValueError(f"Horizon needs {len(resident)} of 150 unique patterns")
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
                cell.append((16+(n if n<56 else n-56),flags+pal+(8 if n>=56 else 0)))
                raw=next(pattern for pattern,flip in mirrored_tiles(resident[n]) if flip==flags)
                if pal==1 and any(raw[1::2]):
                    raise ValueError("Skyline overlaps frontage highlights")
                for yy in range(8):
                    lo,hi=raw[2*yy:2*yy+2]
                    for xx in range(8):
                        view.putpixel((x+xx,y+yy),4*pal+((lo>>(7-xx))&1)+2*((hi>>(7-xx))&1))
        cells.append(cell)
        if view.tobytes() != v.tobytes():
            raise ValueError("Sky lost pixels during 2bpp packing")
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

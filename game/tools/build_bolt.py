"""Pack the native lightning strokes, including the short fork above a passing roof."""

from pathlib import Path

from PIL import Image

from forest_hills_art import carray, pack

ROOT = Path(__file__).resolve().parents[1]


def build():
    with Image.open(ROOT / "art/storm/Bolt.png") as image:
        if (image.mode != "P" or image.size != (24, 16)
                or image.info.get("transparency") != 0 or image.getextrema()[1] > 3):
            raise ValueError("Export the 24×16 indexed lightning strip with transparent pen zero")
        trunk, tip, short = (image.crop((x, 0, x+8, 16)) for x in (0, 8, 16))
        # Both turns of the fork and the two end pieces have to meet at the core.
        if any(trunk.getpixel(point) != 3 for point in ((5, 7), (3, 11), (0, 15))):
            raise ValueError("Keep the lightning joints on the bright spine")
        if any(im.getpixel((7, 0)) != 3 for im in (tip, short)) or short.getbbox()[3] > 7:
            raise ValueError("Keep the short tip clear of the first roof at LCD row 40")
        colors = image.getpalette()[3:12]
        if any(c % 8 for c in colors):
            raise ValueError("Use native RGB555 colors")
        full = [0] + [(r>>3) | ((g>>3)<<5) | ((b>>3)<<10) for r,g,b in zip(colors[::3],colors[1::3],colors[2::3])]
        with (ROOT / "src/storm_bolt.h").open("w") as out:
            carray(out, "static uint8_t", "bolt_tiles", pack(trunk) + pack(tip))
            carray(out, "static uint8_t", "short_tip", pack(short))
            carray(out, "static uint16_t", "bolt_flash", full)


if __name__ == "__main__":
    build()

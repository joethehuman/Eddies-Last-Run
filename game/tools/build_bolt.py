"""Pack the editable lightning trunk and tip with a shorter tip for the town sign and roofs."""

from pathlib import Path

from PIL import Image

from forest_hills_art import carray, pack

ROOT = Path(__file__).resolve().parents[1]


def build():
    with Image.open(ROOT / "art/storm-bolt.png") as image:
        if (image.mode != "P" or image.size != (16, 16)
                or image.info.get("transparency") != 0 or image.getextrema()[1] > 3):
            raise ValueError("Export the indexed 16×16 lightning master with transparent ink zero")
        trunk = image.crop((0, 0, 8, 16))
        tip = image.crop((8, 0, 16, 16))
        # Tip starts at LCD row 32..35. Stop before the first possible
        # rooftop pixel on row 40 when the foreground is occupied.
        short = Image.new("P", (8,16))
        short.paste(tip.crop((0,0,8,5)))
        with (ROOT / "src/storm_bolt.h").open("w") as out:
            carray(out, "static uint8_t", "bolt_tiles", pack(trunk) + pack(tip))
            carray(out, "static uint8_t", "short_tip", pack(short))


if __name__ == "__main__":
    build()

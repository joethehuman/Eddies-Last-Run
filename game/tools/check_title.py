"""Compare both rooftop poses and the live title record to the cold-booted LCD."""
import argparse
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw
from pyboy import PyBoy

from build_panels import ART, glyphs


def check(rom):
    colors = json.loads((ART / "panel-palettes.json").read_text())["title"][7]
    palette = [v for color in colors for v in bytes.fromhex(color)]
    zero = glyphs()[1].copy()
    zero.putpalette(palette)
    frames = []
    for name in ("title", "title-strum"):
        image = Image.open(ART / (name + ".png")).convert("RGB")
        for x in range(72, 136, 8):
            image.paste(zero.convert("RGB"), (x, 136))
        frames.append(image)
    # Treat moving bats as objects. The shoulder, guitar and moving forearm
    # in the playfield remain part of the exact background comparison.
    mask = Image.new("1", frames[0].size, 1)
    ImageDraw.Draw(mask).rectangle((106, 37, 159, 72), fill=0)
    emulator = PyBoy(BytesIO(rom.read_bytes()), window="null", cgb=True, sound_emulated=False)
    try:
        emulator.set_emulation_speed(0)
        emulator.tick(100, True)
        emulator.button("start", 2)
        emulator.tick(22, True)
        used = [0, 0]
        for _ in range(96):
            actual = emulator.screen.image.convert("RGB")
            for i, expected in enumerate(frames):
                diff = ImageChops.difference(actual, expected)
                if not Image.composite(diff, Image.new("RGB", diff.size), mask).getbbox():
                    used[i] += 1
                    break
            else:
                raise ValueError(f"Unexpected rooftop pixels on refresh {emulator.frame_count}")
            emulator.tick(1, True)
        if not all(used):
            raise ValueError("Both strumming poses must appear")
        print(f"Observed both native rooftop poses across {sum(used)} refreshes.")
    finally:
        emulator.stop(save=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom)

"""Compare the title in an actual cold-booted ROM to the artist's flat PNG export."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import ImageChops
from pyboy import PyBoy

from build_art import ART, FONT
from cover import MENU_INK, illustration, score_digits


def check(rom):
    preview, _ = illustration(ART / "title-scene.png", FONT)
    zero = next(score_digits(FONT)).point(lambda ink: MENU_INK + ink)
    for digit in range(8):
        preview.paste(zero, (64 + digit * 8, 136))
    expected = preview.convert("RGB").point(lambda channel: round(channel * 31 / 255) << 3)
    # In-memory cartridge and save keep the player's record out of the test.
    emulator = PyBoy(BytesIO(rom.read_bytes()), window="null", cgb=True, sound_emulated=False)
    try:
        emulator.set_emulation_speed(0)
        emulator.tick(300, True)
        for _ in range(32):
            actual = emulator.screen.image.convert("RGB")
            bounds = ImageChops.difference(expected, actual).getbbox()
            if bounds:
                raise SystemExit(f"Title differs in {bounds} at frame {emulator.frame_count}")
            emulator.tick(1, True)
    finally:
        emulator.stop(save=False)
    print("All 23,040 pixels match for 32 consecutive title frames.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom)

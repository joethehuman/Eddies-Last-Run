"""Check the cartridge LCD against the native title master through its entire opening."""
import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pyboy import PyBoy

from build_panels import ART, glyphs, guide
from title_hardware import UI


def title_poses(score):
    poses = [Image.open(ART / name).convert("RGB") for name in ("title.png", "title-strum.png")]
    digits = glyphs()[1:11]
    colors = [channel for ink in UI[7] for channel in bytes.fromhex(ink)]
    for i, char in enumerate(f"{score:08d}"):
        digit = digits[int(char)].copy()
        digit.putpalette(colors)
        for pose in poses:
            pose.paste(digit.convert("RGB"), (72 + i * 8, 136))
    return [np.array(pose) for pose in poses]


def expected_frame(poses, wings, tick):
    stroke = 1 <= tick < 120 and (tick - 1) % 8 < 3
    frame = poses[int(stroke)].copy()
    # The map flips this refresh. OAM for the two bats arrives on the next VBlank.
    if tick < 2:
        return frame
    age = min(tick - 2, 119)
    inks = np.array([(0,0,0), (24,8,24), (160,56,80), (248,160,136)], np.uint8)
    for bat in range(2):
        t = age - bat * 10
        pose = 0 if t < 24 else 1 if t < 36 else 2 + (t // 8 % 2)
        x = 131 + 9 * bat + (int(t / 4) if t < 24 else 6 - (t - 24) // 3)
        y = 40 + 10 * bat + max(0, (t - 32) // 10)
        sprite = wings[:, pose * 16:pose * 16 + 16]
        dy, dx = np.nonzero(sprite)
        visible = x + dx < 160
        dx, dy = dx[visible], dy[visible]
        frame[y + dy, x + dx] = inks[sprite[dy, dx]]
    return frame


def lcd(emulator):
    return np.array(emulator.screen.image.convert("RGB"))


def advance_to(emulator, image, limit):
    for i in range(1, limit + 1):
        emulator.tick(1, True)
        if np.array_equal(lcd(emulator), image):
            return i
    raise ValueError(f"Expected screen did not appear in {limit} refreshes")


def check(rom, captures=None):
    data = rom.read_bytes()
    dedication = np.array(Image.open(ART.parent / "dedication.png").convert("RGB")) & 0xf8
    guide_frame = np.array(guide())
    wings = np.array(Image.open(ART / "title-bats.png"))
    pause_top = np.array(Image.open(ART / "pause.png").convert("RGB"))[:55]
    for skip, score in ((None, 0), ("a", 12345678), ("start", 0)):
        ram = bytearray(8192)
        if score:
            checksum = (score ^ ((score >> 16) * 109) ^ 0x4d5e) & 0xffff
            ram[:7] = b"\xe7" + score.to_bytes(4, "little") + checksum.to_bytes(2, "little")
        emulator = PyBoy(BytesIO(data), ram_file=BytesIO(ram), window="null", cgb=True, sound_emulated=False)
        emulator.set_emulation_speed(0)
        try:
            poses = title_poses(score)
            advance_to(emulator, dedication, 120)
            if skip:
                emulator.tick(15, True)
                emulator.button(skip, 2)
            # The dedication stays intact, including while the title tiles load.
            for dwell in range(165):
                emulator.tick(1, True)
                actual = lcd(emulator)
                if np.array_equal(actual, poses[0]):
                    break
                if not np.array_equal(actual, dedication):
                    raise ValueError(f"Incomplete opening transfer on frame {emulator.frame_count}")
            else:
                raise ValueError("Title did not appear")
            if (skip and dwell >= 80) or (not skip and not 145 <= dwell <= 155):
                raise ValueError(f"Unexpected dedication duration ({dwell + 1} refreshes)")
            for tick in range(145 if skip is None else 12):
                if tick:
                    emulator.tick(1, True)
                if not np.array_equal(lcd(emulator), expected_frame(poses, wings, tick)):
                    raise ValueError(f"Title LCD mismatch on refresh {tick} with record {score:08d}")
                if captures and skip is None and tick in (0, 18):
                    captures.mkdir(parents=True, exist_ok=True)
                    emulator.screen.image.convert("RGB").save(captures / ("title.png" if tick == 0 else "strum.png"))
            emulator.button("select" if skip else "b", 2)
            advance_to(emulator, guide_frame, 50)
            emulator.button("b", 2)
            advance_to(emulator, poses[0], 75)
            emulator.button("a" if skip is None else "start", 2)
            emulator.tick(48, True)
            first = lcd(emulator)
            emulator.tick(18, True)
            if np.array_equal(first, lcd(emulator)):
                raise ValueError("The run did not advance")
            emulator.button("start", 2)
            emulator.tick(30, True)
            if not np.array_equal(lcd(emulator)[:55], pause_top):
                raise ValueError("Start did not pause the run")
            emulator.button("start", 2)
            emulator.tick(35, True)
            if np.array_equal(lcd(emulator)[:55], pause_top):
                raise ValueError("Start did not resume the run")
        finally:
            emulator.stop(save=False)
    print("145 full LCD frames match the native title, strum and flying bats.")
    print("Cold boot, both dedication skips, saved digits 12345678, guide, start, pause and resume passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    check(args.rom, args.captures)

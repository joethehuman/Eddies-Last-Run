"""Check the cartridge LCD against the native title master through its entire opening."""
import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pyboy import PyBoy

from build_panels import ART, guide, harmonize
from title_hardware import RED, REASONS, illustration, number, strip


def title_poses(score):
    poses = [illustration(name) for name in ("Title", "Strum")]
    for pose in poses:
        pose.paste(number(score), (64, 136))
    return [np.array(pose) for pose in poses]


def expected_frame(poses, tick):
    return poses[int(2 <= tick < 120 and tick % 8 in (2, 3, 4))]


def results(score, best, record, reason):
    frame = illustration("Results")
    frame.paste(number(score, 1), (8, 96))
    frame.paste(number(best, 1), (88, 96))
    frame.paste(strip(REASONS[reason], RED, True), (0, 112))
    if record:
        frame.paste(strip("NEW RECORD!"), (80, 88))
    return np.asarray(frame)


def read_score(frame):
    glyphs = {number(i, 1).crop((56, 0, 64, 8)).tobytes(): str(i) for i in range(10)}
    return int("".join(glyphs[frame[96:104, x:x+8].tobytes()] for x in range(8, 72, 8)))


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
    pause_top = np.array(harmonize(Image.open(ART / "pause.png").convert("RGB")))[:55]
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
                if not np.array_equal(lcd(emulator), expected_frame(poses, tick)):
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
            emulator.tick(40, True)
            emulator.button("start", 2)
            emulator.tick(30, True)
            emulator.button("select", 2)
            emulator.tick(40, True)
            actual = lcd(emulator)
            run = read_score(actual)
            if not run or not np.array_equal(actual, results(run, max(run, score), run > score, 3)):
                raise ValueError(f"Incorrect memorial after {run}, previous best {score}")
            if captures and not skip:
                emulator.screen.image.convert("RGB").save(captures / "results.png")
            emulator.button("b", 2)
            advance_to(emulator, title_poses(max(run, score))[0], 75)
        finally:
            emulator.stop(save=False)
    print("145 full LCD frames match the native title and strum.")
    print("Cold boot, both dedication skips, saved digits 12345678, guide, start, pause, resume, record, memorial and title return passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    check(args.rom, args.captures)

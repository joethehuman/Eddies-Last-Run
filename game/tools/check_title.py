"""Check the cartridge LCD against the native title master through its entire opening."""
import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pyboy import PyBoy

from build_opening import ART as STORM, DARK, shade
from build_panels import guide
from title_hardware import RED, REASONS, WINE, illustration, number, strip


def title_poses(score):
    poses = [illustration(name) for name in ("Title", "Strum")]
    for pose in poses:
        pose.paste(number(score), (64, 136))
    return [np.array(pose) for pose in poses]


def story_frame(shot, frame, light, cards, flock):
    # The frame's palette is live. The wing positions came from the previous VBlank.
    t = frame-1
    if shot == 0:
        actors = [(148-t//4, 45+t//32, 0, 16), (165-t//4, 38+t//16, 13, 16)]
    elif shot == 1:
        travel = t//4 if t < 96 else 24+(t-96)//2
        actors = [(57-travel, 42-t//32, 16, 16), (80-travel, 39-t//32, 4, 16)]
    else:
        actors = [(63, 19+t//32, 0, 32), (43+t//32, 22+t//32, 15, 16),
                  (105-t//32, 25+t//64, 8, 16)]
    art = cards[shot].copy()
    for x, y, phase, width in actors:
        pose = (0, 1, 2, 1)[((t+phase)//8) % 4]
        left = pose*32 + (96 if width == 32 else 8)
        wing = flock.crop((left, 0, left+width, 16))
        art.paste(wing, (x, y), wing.getchannel("A"))
    pixels = np.array(art)
    if light < 4:
        return 8*((pixels.astype(int)*light + np.array(DARK)*(4-light)+16)//32)
    if light > 4:
        # Apply the highlight to each source ink once, even when a lighter
        # output happens to equal another source color.
        source = pixels.copy()
        for rgb in {tuple(row) for row in source.reshape((-1, 3))}:
            pixels[(source == rgb).all(axis=-1)] = shade(tuple(map(int, rgb)), light)
    return pixels


def check_story(cart, first, title, captures):
    sheet = Image.open(STORM / "Opening.png").convert("RGB")
    cards = [sheet.crop((x, 0, x+160, 144)) for x in (0, 160, 320)]
    flock = Image.open(STORM / "Flock.png").convert("RGBA")
    levels = [shade(WINE, i) for i in range(6)]
    shot = -1
    previous = 0
    for n in range(620):
        if n:
            cart.tick(1, True)
        actual = lcd(cart) if n else first
        if np.array_equal(actual, title):
            if shot != 2 or not 560 <= n <= 590 or previous:
                raise ValueError(f"Unexpected title transition after {n} frames")
            return n
        light = levels.index(tuple(actual[15, 0]))
        if not light:
            if not (actual == DARK).all():
                raise ValueError("Partial frame during a cut")
        else:
            if not previous:
                shot += 1
                start = n-2
            tick = n-start
            expected = story_frame(shot, tick, light, cards, flock)
            if not np.array_equal(actual, expected):
                count = (actual != expected).any(axis=2).sum()
                raise ValueError(f"Shot {shot+1} frame {tick} differs at {count} pixels")
            if captures and tick == 72:
                captures.mkdir(parents=True, exist_ok=True)
                Image.fromarray(actual).save(captures / f"opening-{shot+1}.png")
        previous = light
    raise ValueError("Opening did not reach the title")


def check_skips(data, button):
    cart = PyBoy(BytesIO(data), ram_file=BytesIO(bytes(8192)), window="null", cgb=True, sound_emulated=False)
    cart.set_emulation_speed(0)
    title = title_poses(0)
    try:
        # Snapshot only a normal cold boot. Never change the input state in RAM.
        last = 0
        for at in (264, 405, 424, 594, 638, 758):
            cart.tick(at-last, True)
            last = at
            state = BytesIO()
            cart.save_state(state)
            cart.button_press(button)
            advance_to(cart, title[0], 5)
            for _ in range(22):
                cart.tick(1, True)
                if not any(np.array_equal(lcd(cart), pose) for pose in title):
                    raise ValueError(f"Held {button} started the run at {at}")
            cart.button_release(button)
            cart.tick(3, True)
            cart.button(button, 2)
            cart.tick(30, True)
            if any(np.array_equal(lcd(cart), pose) for pose in title):
                raise ValueError(f"Fresh {button} did not start the run")
            state.seek(0)
            cart.load_state(state)
    finally:
        cart.stop(save=False)


def results(score, best, record, reason):
    frame = illustration("Results")
    frame.paste(number(score, 1), (8, 96))
    frame.paste(number(best, 1), (88, 96))
    frame.paste(strip(REASONS[reason], RED, True), (0, 112))
    if record:
        frame.paste(strip("NEW RECORD!"), (80, 88))
    return np.asarray(frame)


def read_score(frame, x0=8, y0=96, top=1):
    glyphs = {number(i, top).crop((56, 0, 64, 8)).tobytes(): str(i) for i in range(10)}
    return int("".join(glyphs[frame[y0:y0+8, x:x+8].tobytes()] for x in range(x0, x0+64, 8)))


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
    dedication = np.array(Image.open(STORM.parent / "dedication.png").convert("RGB")) & 0xf8
    guide_frame = np.array(guide())
    pause = np.array(illustration("Pause"))
    for button in ("a", "start"):
        check_skips(data, button)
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
                if skip and np.array_equal(actual, poses[0]):
                    break
                if not np.array_equal(actual, dedication):
                    if skip:
                        raise ValueError(f"Incomplete opening transfer on frame {emulator.frame_count}")
                    length = check_story(emulator, actual, poses[0], captures)
                    print(f"All {length} opening frames match the three masters, lighting and moving flock.")
                    break
            else:
                raise ValueError("Title did not appear")
            if (skip and dwell >= 80) or (not skip and not 145 <= dwell <= 155):
                raise ValueError(f"Unexpected dedication duration ({dwell + 1} refreshes)")
            first_stroke = None
            for tick in range(145 if skip is None else 12):
                if tick:
                    emulator.tick(1, True)
                if first_stroke is None and np.array_equal(lcd(emulator), poses[1]):
                    first_stroke = tick
                offset = tick - first_stroke if first_stroke is not None else -1
                pose = int(0 <= offset < 120 and offset % 8 < 3)
                if not np.array_equal(lcd(emulator), poses[pose]):
                    raise ValueError(f"Title LCD mismatch on refresh {tick} with record {score:08d}")
                if captures and skip is None and tick in (0, first_stroke):
                    captures.mkdir(parents=True, exist_ok=True)
                    emulator.screen.image.convert("RGB").save(captures / ("title.png" if tick == 0 else "strum.png"))
            if first_stroke not in range(2, 7):
                raise ValueError("Expected the first strum after the title was loaded")
            emulator.button("select" if skip else "b", 2)
            advance_to(emulator, guide_frame, 50)
            if captures and not skip:
                Image.fromarray(lcd(emulator)).save(captures / "guide.png")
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
            paused = lcd(emulator)
            expected = pause.copy()
            value = read_score(paused, 88, 72, 0)
            expected[72:80, 88:152] = number(value)
            if not np.array_equal(paused, expected):
                raise ValueError("Pause artwork or score mismatch")
            if captures and not skip:
                Image.fromarray(paused).save(captures / "pause.png")
            emulator.button("start", 2)
            emulator.tick(35, True)
            if np.array_equal(lcd(emulator)[:55], pause[:55]):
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
    print("Cold boot, dedication and shot skips, release, saved digits 12345678, guide, start, pause, resume, record, memorial and title return passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    check(args.rom, args.captures)

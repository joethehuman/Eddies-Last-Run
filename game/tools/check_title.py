"""Check the cartridge LCD against the native title master through its entire opening."""
import argparse
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from pyboy import PyBoy

from build_opening import ART as STORM, DARK, shade
from build_panels import guide
from check_compiled_routes import HUD, text
from title_hardware import GOLD, REASONS, caption, detail_row, illustration, number, record_glints, record_header


# Use the same attacks as the tracker, independent of the linked C tables.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"music"))
from score import TITLE

STROKES = [bool(bar[n] & 128) for bar in TITLE for n in range(0, len(bar), 36)]
TITLE_FRAMES = len(STROKES) * 6


def title_poses(score):
    poses = [illustration(name) for name in ("Title", "Strum")]
    for pose in poses:
        pose.paste(number(score), (64, 136))
    return [np.array(pose) for pose in poses]


def story_frame(shot, frame, light, cards, flock):
    # The frame's palette is live. The wing positions came from the previous VBlank.
    t = frame-1
    actors = []
    if shot == 1:
        actors = [(99+t//8, 28+t//32, 0, 16), (130+t//16, 24+t//32, 13, 16)]
    elif shot == 3:
        actors = [(64, 23+t//32, 0, 32), (47-t//32, 20+t//32, 15, 16),
                  (99+t//32, 20+t//32, 8, 16)]
    art = cards[shot].copy()
    for x, y, phase, width in actors:
        pose = (0, 1, 2, 1)[((t+phase)//8) % 4]
        left = pose*32 + (96 if width == 32 else 8)
        wing = flock.crop((left, 0, left+width, 16))
        # Check the path across the painted sky before the LCD fade. A dark
        # silhouette must not disappear into scenery or cross the bright bolt.
        sky = np.asarray(art)[y:y+16, x:x+width]
        under = sky[np.asarray(wing)[:, :, 3] != 0]
        if (under == DARK).all(axis=1).any() or (under == GOLD).all(axis=1).any():
            raise ValueError(f"Bat touches a silhouette or bolt on shot {shot+1} frame {frame}")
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


def check_story(cart, poses, captures):
    sheet = Image.open(STORM / "Opening.png").convert("RGB")
    cards = [sheet.crop((x, 0, x+160, 144)) for x in range(0, 640, 160)]
    flock = Image.open(STORM / "Flock.png").convert("RGBA")
    shot = -1
    visible = False
    fade_end = (237, 222, 180, 272)
    for n in range(980):
        cart.tick(1, True)
        actual = lcd(cart)
        if n < 4 and any(np.array_equal(actual, pose) for pose in poses):
            continue
        if not actual.any() or (actual == DARK).all():
            if visible:
                # The first and last two frames of each fade are fully dark.
                if n-start != fade_end[shot]-2:
                    raise ValueError(f"Wrong duration on shot {shot+1} at {n}")
                cut = n
            visible = False
            continue
        if HUD.fullmatch(text(cart)[0]):
            if shot != 3 or visible or not 936 <= n <= 971:
                raise ValueError(f"Unexpected gameplay after {n} frames")
            return n
        if not visible:
            shot += 1
            if shot >= len(cards):
                raise ValueError(f"Unexpected extra shot at {n}")
            if shot == 3 and not 24 <= n-cut <= 32:
                raise ValueError("Missing pause after Eddie's reply")
            start = n-2
            visible = True
        tick = n-start
        end = fade_end[shot]
        light = min(tick//2, (end-1-tick)//2, 4)
        if shot == 3 and (15 <= tick < 17 or 22 <= tick < 26 or 222 <= tick < 225):
            light = 5
        expected = story_frame(shot, tick, light, cards, flock)
        if not np.array_equal(actual, expected):
            count = (actual != expected).any(axis=2).sum()
            raise ValueError(f"Shot {shot+1} frame {tick} differs at {count} pixels")
        if captures and tick == 72:
            captures.mkdir(parents=True, exist_ok=True)
            Image.fromarray(actual).save(captures / f"opening-{shot+1}.png")
    raise ValueError("Opening did not hand control to the player")


def check_skips(data, button):
    cart = PyBoy(BytesIO(data), ram_file=BytesIO(bytes(8192)), window="null", cgb=True, sound_emulated=False)
    cart.set_emulation_speed(0)
    title = title_poses(0)
    gate = np.array(Image.open(STORM / "Opening.png").convert("RGB"))[:, :160]
    try:
        cart.tick(100, True)
        cart.button_press(button)
        advance_to(cart, title[0], 25)
        cart.tick(24, True)
        if not any(np.array_equal(lcd(cart), pose) for pose in title):
            raise ValueError(f"Held {button} left the title")
        cart.button_release(button)
        cart.tick(3, True)
        cart.button("b", 2)
        advance_to(cart, np.array(guide()), 50)
        cart.button_press(button)
        advance_to(cart, gate, 25)
        cart.tick(12, True)
        if not np.array_equal(lcd(cart), gate):
            raise ValueError(f"Held {button} skipped the opening from the guide")
        cart.button_release(button)
        cart.tick(3, True)
        # Branch only from a normal LCD state. Include the cuts and the silent hold.
        last = 0
        for at in (1, 208, 265, 430, 527, 633, 665, 760, 875, 911, 919):
            cart.tick(at-last, True)
            last = at
            state = BytesIO()
            cart.save_state(state)
            cart.button_press(button)
            cart.tick(16, True)
            before = text(cart)[0]
            cart.tick(24, True)
            after = text(cart)[0]
            if not HUD.fullmatch(before) or not HUD.fullmatch(after) or before == after:
                raise ValueError(f"{button} skip failed at {at} ({before}, {after})")
            cart.button_release(button)
            cart.tick(1, True)
            state.seek(0)
            cart.load_state(state)
    finally:
        cart.stop(save=False)


def results(score, prior, reason, clock):
    frame = illustration("Results")
    frame.paste(number(score, 1), (8, 96))
    frame.paste(number(prior, 1), (88, 96))
    details, x = detail_row(REASONS[reason], len(clock)==6)
    digits = caption(clock.replace("0", "O"))
    x += int(clock[0]=="1")
    details.paste(GOLD, (x, 1, x+digits.width, 8), digits)
    frame.paste(details, (0, 112))
    if score > prior:
        frame.paste(record_header(), (0, 88))
    return np.asarray(frame)


def check_record(cart, still, captures):
    # Begin between the first and second accents. Only the two margins
    # of the winning digits may move. The following two swells last 20 frames each.
    phases = [still]
    glints = np.array(record_glints())
    for stage in (1, 2, 3):
        image = still.copy()
        pair = glints[8*stage:8*stage+8]
        image[96:104, :8] = pair[:, :8]
        image[96:104, 72:80] = pair[:, 8:]
        phases.append(image)
    seen = []
    for _ in range(140):
        cart.tick(1, True)
        frame = lcd(cart)
        match = next((i for i, p in enumerate(phases) if np.array_equal(frame, p)), None)
        if match is None:
            raise ValueError("Unexpected change to the record screen")
        if match:
            seen.append(match)
            if captures and match == 3:
                Image.fromarray(frame).save(captures / "record.png")
    if seen != [n for n in (1, 2, 3, 2, 1)*2 for _ in range(4)]:
        raise ValueError(f"Record accent timing differs: {seen}")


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
                if np.array_equal(actual, poses[0]):
                    break
                if not np.array_equal(actual, dedication):
                    raise ValueError(f"Incomplete title transfer on frame {emulator.frame_count}")
            else:
                raise ValueError("Title did not appear")
            if (skip and dwell >= 80) or (not skip and not 145 <= dwell <= 155):
                raise ValueError(f"Unexpected dedication duration ({dwell + 1} refreshes)")
            first_stroke = None
            for tick in range(TITLE_FRAMES+12 if skip is None else 12):
                if tick:
                    emulator.tick(1, True)
                if first_stroke is None and np.array_equal(lcd(emulator), poses[1]):
                    first_stroke = tick
                offset = tick - first_stroke if first_stroke is not None else -1
                pose = int(offset >= 0 and offset % 6 < 2 and STROKES[(offset//6) % len(STROKES)])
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
            if skip:
                emulator.tick(34, True)
                emulator.button(skip, 2)
            else:
                length = check_story(emulator, poses, captures)
                print(f"All {length} opening frames match the four masters, lighting and moving flock.")
            emulator.tick(48, True)
            first = lcd(emulator)
            emulator.tick(18, True)
            if np.array_equal(first, lcd(emulator)):
                raise ValueError("The run did not advance")
            emulator.button("start", 2)
            emulator.tick(30, True)
            paused = lcd(emulator)
            expected = pause.copy()
            value = read_score(paused, 8, 104, 0)
            expected[104:112, 8:72] = number(value)
            expected[104:112, 120:128] = np.array(number(1))[:,56:]
            if not np.array_equal(paused, expected):
                raise ValueError("Pause artwork, score or multiplier mismatch")
            if captures and not skip:
                Image.fromarray(paused).save(captures / "pause.png")
            emulator.button("start", 2)
            emulator.tick(35, True)
            if np.array_equal(lcd(emulator)[:55], pause[:55]):
                raise ValueError("Start did not resume the run")
            emulator.tick(40, True)
            clock = text(emulator)[0][:6].strip()
            emulator.button("start", 2)
            emulator.tick(30, True)
            emulator.button("select", 2)
            emulator.tick(40, True)
            actual = lcd(emulator)
            run = read_score(actual)
            if not run or not np.array_equal(actual, results(run, score, 3, clock)):
                raise ValueError(f"Incorrect memorial after {run}, previous best {score}")
            if captures and not skip:
                emulator.screen.image.convert("RGB").save(captures / "results.png")
            if not skip:
                check_record(emulator, actual, captures)
            emulator.button("b", 2)
            advance_to(emulator, title_poses(max(run, score))[0], 75)
        finally:
            emulator.stop(save=False)
    print(f"{TITLE_FRAMES+12} LCD frames match both title poses, including the loop.")
    print("Cold boot, dedication and shot skips, release, saved digits 12345678, guide, start, pause, resume, record, memorial and title return passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    check(args.rom, args.captures)

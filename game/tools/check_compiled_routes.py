"""Check the compiled cartridge’s shuffle by playing from the title in PyBoy.
Only read the displayed text rows. The host route test alone cannot catch compiler errors.
"""
import argparse
from io import BytesIO
from pathlib import Path
import re

from pyboy import PyBoy

from build_art import GLYPHS

UI_HEADER = Path(__file__).resolve().parents[1] / "src/ui.h"
FONT_FIRST = int(re.search(r"#define FONT_FIRST (\d+)", UI_HEADER.read_text()).group(1))
COMMANDS = {
    "A/UP JUMP THE RIFT": "a",
    "A/UP JUMP LOW VINES": "a",
    "B/DOWN DUCK VINES": "b",
    "B/DOWN DUCK DEMOBATS": "b",
}


def text(cart):
    base = 0x9c00 if cart.memory[0xff40] & 8 else 0x9800

    def row(address):
        return "".join(
            GLYPHS[t - FONT_FIRST] if FONT_FIRST <= t < FONT_FIRST + len(GLYPHS) else "?"
            for t in cart.memory[0, address:address + 20]
        ).strip()

    return row(base), row(base + 32)


def play(data, start):
    cart = PyBoy(BytesIO(data), ram_file=BytesIO(bytes(8192)), window="null", cgb=True, sound_emulated=False)
    cart.set_emulation_speed(0)
    order = []
    turns = crossings = lane = next_steer = 0
    previous = ""
    early_hold = None
    try:
        cart.tick(112, True, False)
        cart.button("start", 2)  # Leave the pick for the title.
        cart.tick(start-112-28, True, False)
        cart.button("a", 2)  # Enter the opening, then skip with a fresh press.
        cart.tick(28, True, False)
        cart.button("a", 2)
        # Continue for a minute beyond the final pace step. Treat an
        # immediate tap on the first readable command as valid throughout.
        for f in range(16200):
            cart.tick(1, True, False)
            score, cue = text(cart)
            if f < 30 and not score.startswith("SCORE "):
                continue
            if early_hold is not None:
                if cue == "MISSED THE TURN":
                    break
                if f - early_hold > 60:
                    raise AssertionError((start, f, "Early hold bypassed an expert turn", cue))
                continue
            if not score.startswith("SCORE ") or cue in ("CAUGHT", "MISSED THE TURN", "FELL INTO THE RIFT"):
                raise AssertionError((start, f, score, cue))
            # End at a high-speed corner. Neither carrying a direction
            # nor reaching the end of its grace period may skip the turn.
            if f >= 15600 and "TURN AHEAD" in cue:
                early_hold = f
                cart.button_press("left" if "LEFT" in cue else "right")
                continue
            # Return to center after each long gap. Every short obstacle
            # then requires an action, even when a shoulder is open.
            if "LONG RIFT" in cue:
                target = -1 if "LEFT" in cue else 1
            elif "RIFT" in cue and "TAPES" in cue:
                target = 1
            else:
                target = 0
            # Successive long rifts can need two presses in one direction.
            # Let go between taps and count each lane actually traversed.
            if lane != target and f >= next_steer:
                cart.button("left" if target < lane else "right", 2)
                next_steer = f + 4
                lane += -1 if target < lane else 1
                crossings += int(lane != 0)
            if cue == previous:
                continue
            previous = cue
            if cue in COMMANDS:
                cart.button(COMMANDS[cue], 2)
                order.append(cue)
            elif "TAP LEFT" in cue or "TAP RIGHT" in cue:
                cart.button("left" if "LEFT" in cue else "right", 2)
                turns += 1
        else:
            raise AssertionError((start, "No expert corner loss after holding early"))
    finally:
        cart.stop(save=False)

    for i in range(0, len(order), 4):
        group = order[i:i + 4]
        if len(set(group)) != len(group) or (i and group[0] == order[i - 1]):
            raise AssertionError(f"Start {start}, bad shuffle at {i}: {order[max(i - 1, 0):i + 4]}")
    if len(order) < 100 or turns < 32 or crossings < 10:
        raise AssertionError(f"Short run at {start} ({len(order)} hazards, {turns} turns, {crossings} crossings)")
    return order


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    data = parser.parse_args().rom.read_bytes()
    first = set()
    commands = 0
    # Build changes can change the title clock and therefore the seed.
    for i, start in enumerate((350, 413, 372, 457), 1):
        order = play(data, start)
        commands += len(order)
        first.update(order[4::4])
        if i >= 2 and first == set(COMMANDS):
            break
    if first != set(COMMANDS):
        raise AssertionError(("Missing after a refill", set(COMMANDS) - first))
    print(commands, "regular commands, all four kinds led a refill, no immediate repeats, early expert holds rejected")


if __name__ == "__main__":
    main()

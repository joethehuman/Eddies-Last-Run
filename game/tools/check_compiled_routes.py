"""Play the linked route queue in PyBoy using normal button edges and a private save."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from pyboy import PyBoy

from build_art import GLYPHS

GAME = Path(__file__).resolve().parents[1]
TAPES, TEAR, ROOT, TURN, SWOOP, CREEPER, SPLIT = range(1, 8)
ACTIONS = {TEAR: "a", CREEPER: "a", ROOT: "b", SWOOP: "b"}

UI_HEADER = Path(__file__).resolve().parents[1] / "src/ui.h"
FONT_FIRST = int(re.search(r"#define FONT_FIRST (\d+)", UI_HEADER.read_text()).group(1))
HUD = re.compile(r"(?:\d\d:[0-5]\d |[1-9]\d\d:[0-5]\d)\d{8} (?:   |@  |@@ |@@@)X[1-5]")
LISTINGS = ("game", "route", "sound", "sound_clock", "road", "road_copy")


def text(cart):
    base = 0x9c00 if cart.memory[0xff40] & 8 else 0x9800

    def row(address):
        return "".join(
            GLYPHS[t - FONT_FIRST] if FONT_FIRST <= t < FONT_FIRST + len(GLYPHS) else "?"
            for t in cart.memory[0, address:address + 20]
        ).strip()

    return row(base), row(base + 32)


def addresses(data, listings):
    """Read private symbols only from a byte-identical GBDK link."""
    if (listings / "release.gbc").read_bytes() != data:
        raise ValueError("The listings belong to a different ROM")
    symbols = {}
    for name in LISTINGS:
        listing = (listings / (name + ".rst")).read_text()
        for address, label in re.findall(r"^\s*([0-9A-F]{8})\s+\d+ _(\w+):", listing, re.M):
            symbols.setdefault(label, int(address, 16))
            symbols[f"{name}.{label}"] = int(address, 16)
    return symbols


def link(data):
    # ModRetro's ordinary release build discards compiler listings. Request
    # them in a temporary directory without touching the supplied cartridge.
    compiler = shutil.which("lcc")
    home = os.environ.get("GBDK_HOME")
    if not home and not compiler:
        raise RuntimeError("Set GBDK_HOME to the GBDK 4.5.0 directory or put lcc on PATH")
    sdk = Path(home).resolve() if home else Path(compiler).resolve().parents[1]
    config = json.loads((GAME / "build.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        (stage / "gbdk").symlink_to(sdk, target_is_directory=True)
        (stage / "game").symlink_to(GAME, target_is_directory=True)
        env = dict(os.environ, GBDKDIR=str(stage / "gbdk") + os.sep)
        files = sorted(Path("game/src") / p.name for p in (GAME / "src").iterdir()
                       if p.suffix in (".c", ".s"))

        def compile_unit(source):
            obj = source.with_suffix(".o").name
            listing = ["-Wa-l"] if source.stem in LISTINGS else []
            subprocess.run(["gbdk/bin/lcc", "-msm83:gb", "-Igame/include", "-Igame/src",
                            *listing, "-c", "-o", obj, source], check=True, cwd=stage, env=env)
            return obj

        with ThreadPoolExecutor(max_workers=4) as pool:
            objects = list(pool.map(compile_unit, files))
        subprocess.run([
            "gbdk/bin/lcc", "-msm83:gb", "-Wl-u", "-Wm-yC", "-Wm-yn" + config["title"],
            "-Wm-yt" + str(config["mapper"]), "-Wm-yo" + str(config["romBanks"]),
            "-Wm-ya" + str(config["ramBanks"]), "-o", "release.gbc", *objects,
        ], check=True, cwd=stage, env=env)
        return addresses(data, stage)


def next_event(memory, symbols, distance):
    # route.h: a circular queue of twelve nine-byte Events. Avoid decisions
    # based on a finished encounter that still has art on the road.
    for i in range(memory[symbols["route_count"]]):
        slot = (memory[symbols["route_head"]] + i) % 12
        pos = symbols["route"] + 9 * slot
        lo, hi, kind, tape, flags, lanes, depth, direction, _ = memory[pos:pos+9]
        if not flags & 8:
            at = hi * 256 + lo
            ahead = (at - distance + 32768) % 65536 - 32768
            return at, ahead, kind, tape, lanes, depth, direction
    return None


def check_corner(cart, symbols, button):
    """Branch from a neutral approach. Every trial uses only the D-pad."""
    snapshot = BytesIO()
    cart.save_state(snapshot)
    opposite = "left" if button == "right" else "right"
    mem = cart.memory
    lane = mem[symbols["lane"]]

    def trial(presses):
        snapshot.seek(0)
        cart.load_state(snapshot)
        for tick in range(50):
            if tick in presses:
                cart.button(presses[tick], 1)
            cart.tick(1, True, False)
            if mem[symbols["turning"]]:
                assert mem[symbols["lane"]] == lane
                return True
            if mem[symbols["death_timer"]]:
                assert mem[symbols["fail_reason"]] == 1
                return False
        raise AssertionError("Junction did not resolve")

    # The checkpoint is 27 to 33 ticks from the junction. Sweep the window
    # independently of the sign, including taps before and after it.
    assert not trial({})
    accepted = [t for t in range(40) if trial({t: button})]
    assert len(accepted) == 20, accepted
    first = accepted[0]
    assert accepted == list(range(first, first + 20)), accepted
    assert not trial({first + 2: button, first + 7: opposite})
    assert trial({first + 2: button, first + 7: opposite, first + 12: button})

    # Follow a successful tap through the camera pan. PyBoy displays RGB555
    # with the low three bits clear. The board and sprite accents share yellow.
    snapshot.seek(0)
    cart.load_state(snapshot)
    turn_start = None
    yellow_ticks = []
    for tick in range(80):
        if tick == first + 9:
            cart.button(button, 1)
        cart.tick(1, True, False)
        road = cart.screen.ndarray[56:100, :, :3]
        assert not (road == (88, 248, 144)).all(axis=2).any(), (button, tick, "green arrow")
        if (road == (248, 200, 104)).all(axis=2).any():
            yellow_ticks.append(tick)
        if mem[symbols["turning"]]:
            if turn_start is None:
                turn_start = tick
        elif turn_start is not None:
            break
    else:
        raise AssertionError("Turn did not finish")
    assert yellow_ticks and yellow_ticks[0] < turn_start <= yellow_ticks[-1], (button, "missing arrow")
    assert len(yellow_ticks) == yellow_ticks[-1] - yellow_ticks[0] + 1, (button, "arrow blink", yellow_ticks)
    snapshot.seek(0)
    cart.load_state(snapshot)


def play(data, symbols, start):
    cart = PyBoy(BytesIO(data), ram_file=BytesIO(bytes(8192)), window="null",
                 cgb=True, sound_emulated=False)
    cart.set_emulation_speed(0)
    mem = cart.memory

    def word(name):
        address = symbols[name]
        return mem[address] + 256 * mem[address+1]

    # VBlank can land between the two byte stores of distance += stride.
    # Sample at the next steering decision, after both bytes and the pace
    # for this simulation tick have been published. Ignore the extra
    # decisions in our rewindable corner trials.
    distance = ticks = part = 0
    probing = False
    step = bar = None
    reached = {}

    def read_position(_):
        nonlocal distance, ticks, part, step, bar
        if probing:
            return
        distance = word("distance")
        ticks += 1
        level = mem[symbols["level"]]
        reached.setdefault(level+1, ticks)
        seconds, phase = divmod(ticks*4389, 262144)
        address = symbols["clock_phase"]
        assert int.from_bytes(mem[address:address+4], "little") == phase, ticks
        address = symbols["run_time"]
        assert bytes(mem[address:address+6]) == f"{seconds//60:03d}:{seconds%60:02d}".encode(), ticks
        # The song may prepare another sixteenth or hold its position.
        # Never skip a step or restart the final 96 bars as speed rises.
        current = mem[symbols["sound.step"]]
        assert step is None or current in (step, (step+1)%16), (ticks, step, current)
        section = mem[symbols["sound.part"]]
        if section != part:
            assert section == part+1 and level >= (9, 21, 34)[part]
            assert bar%4 == 0 and step == 0 and current == 1
            part = section
        step, bar = current, mem[symbols["sound.bar"]]

    cart.hook_register(0, symbols["steer"], read_position, None)
    order = []
    turns = crossings = next_steer = 0
    acted = early_hold = None
    tested = set()
    try:
        cart.tick(112, True, False)
        cart.button("start", 2)
        cart.tick(start-140, True, False)
        cart.button("a", 2)
        cart.tick(28, True, False)
        cart.button("a", 2)
        wrapped = False
        previous = 0
        for f in range(22600):
            cart.tick(1, True, False)
            if f < 35 and mem[symbols["screen"]] != 2:
                continue
            if early_hold is not None:
                if mem[symbols["death_timer"]] and mem[symbols["fail_reason"]] == 1:
                    break
                if f - early_hold > 60:
                    raise AssertionError((start, f, "Early hold bypassed an expert turn"))
                continue
            if mem[symbols["screen"]] != 2 or mem[symbols["death_timer"]] or mem[symbols["hit"]]:
                raise AssertionError((start, f, "Failed encounter", acted))
            if distance < previous:
                assert previous > 65519 and distance < 16, (start, f, previous, distance)
                wrapped = True
            previous = distance
            if wrapped:
                assert word("pace") == 1096 and mem[symbols["level"]] == 49
            if f % 60 == 0:
                score, second = text(cart)
                assert HUD.fullmatch(score) and not second, (f, score, second)
            if mem[symbols["turning"]]:
                continue
            event = next_event(mem, symbols, distance)
            if event is None:
                continue
            at, ahead, kind, tape, lanes, depth, direction = event
            pace = word("pace") / 256
            if kind == TURN:
                button = "right" if direction == 1 else "left"
                band = "opening" if turns == 0 else "max" if mem[symbols["level"]] == 49 else None
                if band and band not in tested and 27 * pace < ahead <= 33 * pace:
                    probing = True
                    check_corner(cart, symbols, button)
                    probing = False
                    tested.add(band)
                if f >= 22000 and 24 * pace < ahead <= 32 * pace:
                    assert wrapped and mem[symbols["level"]] == 49
                    early_hold = f
                    cart.button_press(button)
                elif acted != at and ahead <= 12 * pace:
                    cart.button(button, 2)
                    acted = at
                    turns += 1
                continue
            # Center for every short obstacle. Long cuts mark solid ground
            # with a tape line, which may require two distinct lane taps.
            lane = (mem[symbols["lane"]] + 128) % 256 - 128
            target = tape - 1 if kind == SPLIT else 0
            if kind == SPLIT:
                assert tape < 3 and not lanes & (1 << tape)
            if lane != target and f >= next_steer:
                cart.button("left" if target < lane else "right", 2)
                next_steer = f + 5
                crossings += int(kind == SPLIT)
            lead = pace * (15 if kind in (TEAR, CREEPER) else 11)
            if kind == TEAR:
                lead += 4 * depth
            if kind in ACTIONS and acted != at and ahead <= lead:
                cart.button(ACTIONS[kind], 2)
                acted = at
                order.append(kind)
        else:
            raise AssertionError((start, "No expert corner loss after holding early"))
    finally:
        cart.stop(save=False)

    assert tested == {"opening", "max"}
    assert len(reached) == 50 and reached[35] == 11820 and reached[50] == 17918, reached
    assert part == 3
    for i in range(0, len(order), 4):
        group = order[i:i + 4]
        if len(set(group)) != len(group) or (i and group[0] == order[i - 1]):
            raise AssertionError(f"Start {start}, bad shuffle at {i}: {order[max(i - 1, 0):i + 4]}")
    if len(order) < 100 or turns < 32 or crossings < 10:
        raise AssertionError(f"Short run at {start} ({len(order)} hazards, {turns} turns, {crossings} crossings)")
    print(f"Start {start}: {len(order)} hazards, {turns} turns, {crossings} crossing taps")
    return order


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--listings", type=Path, help="Directory with release.gbc and matching .rst files")
    args = parser.parse_args()
    data = args.rom.read_bytes()
    symbols = addresses(data, args.listings) if args.listings else link(data)
    first = set()
    # The first two starts open on opposite corners. Start 351 also shows
    # the clipped edge of the plaque at turn step 16.
    for i, start in enumerate((350, 351, 413, 372, 457), 1):
        order = play(data, symbols, start)
        first.update(order[4::4])
        if i >= 2 and first == set(ACTIONS):
            break
    if first != set(ACTIONS):
        raise AssertionError(("Missing after a refill", set(ACTIONS) - first))
    print("All four kinds led a refill, no immediate repeats, early expert holds rejected. "
          "Verified the run clock, all 50 tiers and all four music sections.")


if __name__ == "__main__":
    main()

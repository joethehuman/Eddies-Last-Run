"""Probe individual decisions in an exact GBC with private, repeatable PyBoy fixtures.

The route playthrough in check_compiled_routes.py uses only button inputs.
Here we also stage specific WRAM values at the entrance to a simulation
tick, so cap scores, long clocks and simultaneous awards are easy to reach.
"""
import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
from pyboy import PyBoy

from build_art import FONT, GLYPHS
from check_compiled_routes import (CREEPER, ROOT, SPLIT, SWOOP, TAPES, TEAR, TURN,
                                   HUD, addresses, link, text)
from check_title import lcd, results, title_poses

MAX = 99_999_999
STARTS = [570*i for i in range(25)] + [13680+1560*i for i in range(1, 11)] + [
    29280+1637*i for i in range(1, 16)]
SPEEDS = [296+20*i for i in range(35)] + [976+8*i for i in range(1, 16)]
RATES = [4]*9 + [5]*12 + [6]*13 + [8]*8 + [9]*7 + [10]
WIDTH = {**dict.fromkeys(("distance", "pace", "next_speed", "next_at", "turn_range", "chase"), 2),
         "action_accent": 2, "next_fx": 2,
         **dict.fromkeys(("score", "best", "starting_best", "clock_phase"), 4)}
FIELDS = ("distance fraction level pace distance_rate points_fraction score bonus tape_progress "
          "line_flash hit stagger chase jump slide new_record record_timer record_note death_timer "
          "clock_phase flight crouch turn_range armed lane").split()


def slot(score):
    check = (score ^ (score >> 16)*109 ^ 0x4d5e) & 65535
    return b"\xe7" + score.to_bytes(4, "little") + check.to_bytes(2, "little")


class Probe:
    def __init__(self, data, symbols, save=b""):
        self.s = symbols
        self.cart = cart = PyBoy(BytesIO(data), ram_file=BytesIO(save.ljust(8192, b"\0")),
                                 window="null", cgb=True, sound_emulated=False)
        cart.set_emulation_speed(0)
        self.mem = cart.memory
        cart.tick(112, True, False)
        cart.button("start", 2)
        cart.tick(210, True, False)
        cart.button("a", 2)
        cart.tick(28, True, False)
        cart.button("a", 2)
        cart.tick(20, True, False)
        assert self.get("screen") == 2
        self.fresh = BytesIO()
        cart.save_state(self.fresh)
        self.samples = None
        cart.hook_register(0, symbols["tick"], self.before_tick, None)

    def get(self, name):
        addr = self.s[name]
        if name in WIDTH:
            return int.from_bytes(self.mem[addr:addr+WIDTH[name]], "little")
        return self.mem[addr]

    def put(self, name, value):
        addr = self.s[name]
        if isinstance(value, int):
            value = value.to_bytes(WIDTH.get(name, 1), "little")
        self.mem[addr:addr+len(value)] = list(value)

    def clock(self):
        addr = self.s["run_time"]
        return bytes(self.mem[addr:addr+6]).decode()

    def before_tick(self, _):
        if self.samples is None:
            return
        if not self.samples:
            for name, value in self.setup.items():
                self.put(name, value)
        row = {name: self.get(name) for name in FIELDS}
        row["clock"] = self.clock()
        addr = self.s["hud_score"]
        row["digits"] = bytes(self.mem[addr:addr+8]).decode()
        self.samples.append(row)

    def stage(self, kind=0, *, ticks=1, ahead=1, tape=3, flags=0, lanes=7, depth=1, lead=0,
              at=0, level=0, rate=1, score=0, prior=1, clock="000:00", **state):
        """Use a single event. The next street remains beyond the lookahead."""
        self.fresh.seek(0)
        self.cart.load_state(self.fresh)
        event = ((at+ahead) & 65535).to_bytes(2, "little") + bytes(
            (kind, tape, flags, lanes, 132 if kind == SPLIT else depth, 1, lead))
        self.setup = dict(route=event, route_head=0, route_count=int(bool(kind)),
                          next_at=(at+2000) & 65535, distance=at, fraction=0, level=level,
                          pace=SPEEDS[level], distance_rate=RATES[level],
                          turn_range=17*SPEEDS[level],
                          next_speed=STARTS[min(level+1, 49)], points_fraction=0,
                          bonus=rate-1, hud_score=f"{score:08d}".encode(), score=score,
                          starting_best=prior, best=prior, new_record=0, hud_delay=0,
                          clock_phase=0, run_time=clock.encode(), welcome_pending=0)
        self.setup.update(state)
        self.samples = []
        for _ in range(ticks+12):
            self.cart.tick(1, True, False)
            if len(self.samples) > ticks:
                sample = self.samples[ticks]
                self.samples = None
                assert sample["digits"] == f"{sample['score']:08d}", sample
                return sample
        raise AssertionError("Game did not complete the expected simulation ticks")

    def wait_for(self, screen):
        for i in range(120):
            self.cart.tick(1, True, False)
            if self.get("screen") == screen:
                return
        raise AssertionError(("Screen did not appear", screen))


def awards(p):
    for rate in range(1, 6):
        for missed in (None, 0, 1, 2):
            # Resolve all three positions, including the surviving tapes after a miss.
            flags = total = 0
            for index in range(3):
                complete = index == 2 and missed is None
                row = p.stage(TAPES, tape=0 if index == missed else 1, rate=rate,
                              ahead=(2-index)*21+1, flags=flags,
                              tape_progress=0 if flags & 16 else index, score=total, prior=9999)
                if index == missed:
                    flags |= 16
                else:
                    total += (50 if complete else 25)*rate
                assert row["score"] == total and row["bonus"]+1 == min(5, rate+complete), row
                assert row["tape_progress"] == (0 if flags & 16 or complete else index+1)
                assert bool(row["line_flash"]) == complete
                flags |= 1 << index
            assert total == (100 if missed is None else 50)*rate
        # One clean clear per event, including an open shoulder or a long rift exit.
        for kind, state in ((TEAR, dict(ahead=-6)), (CREEPER, dict(jump=15, jump_span=38)),
                            (CREEPER, dict(lanes=1)), (ROOT, dict(slide=2)), (SWOOP, dict(slide=2)),
                            (SPLIT, dict(ahead=0, lanes=1)), (TURN, dict(armed=1))):
            row = p.stage(kind, rate=rate, ticks=4, **state)
            assert row["score"] == 50*rate and not row["hit"] and not row["death_timer"], (kind, row)
            assert row["new_record"] and row["record_timer"] == 87
        # A third tape followed by a clear within this very decision.
        row = p.stage(ROOT, rate=rate, flags=3, tape=1, slide=2, prior=50*rate)
        assert row["score"] == 50*(rate + min(5, rate+1)) and row["record_timer"] == 90
        for tape_flags, expected in ((0, 25*rate), (3, 50*rate)):
            row = p.stage(TAPES, ahead=1 if tape_flags else 43, tape=1, rate=rate, flags=tape_flags)
            assert row["score"] == expected and row["record_timer"] == 90 and row["record_note"] == 1
    miss = p.stage(ROOT, score=123, prior=1000, rate=5, tape_progress=2, line_flash=15)
    assert [miss[k] for k in ("score", "bonus", "tape_progress", "line_flash", "hit",
                              "stagger", "chase")] == [123, 0, 0, 0, 22, 30, 420]
    recovered = p.stage(ROOT, ticks=31, rate=5, tape_progress=2)
    assert recovered["distance"] == (10*296+21*222)//256
    assert not recovered["hit"] and not recovered["stagger"] and not recovered["bonus"]
    for prior in (MAX-1, MAX):
        row = p.stage(TAPES, flags=3, tape=1, rate=5, score=MAX-15, prior=prior, ticks=8)
        assert row["score"] == MAX and row["new_record"] == (prior < MAX)
    for prior in (0, 25, 24):
        row = p.stage(TAPES, tape=1, ahead=43, prior=prior)
        assert row["new_record"] == (25 > prior) and bool(row["record_timer"]) == (prior == 24)
        assert row["record_timer"] == 90*row["record_note"]
    print("All five multipliers, line positions, misses, clears, turns, simultaneous awards, stumble and cap passed.")


def progression(p):
    for level, start in enumerate(STARTS):
        for rate in (1, 5):
            for spill in (0, 31):
                row = p.stage(at=start, level=level, rate=rate, ticks=8, points_fraction=spill)
                travel = 8*SPEEDS[level] // 256
                assert row["distance"] == start+travel
                assert divmod(travel*RATES[level]+spill, 32) == (row["score"], row["points_fraction"])
        if not level:
            continue
        row = p.stage(at=start-1, level=level-1, fraction=255, points_fraction=31)
        past = (255+SPEEDS[level-1])//256 - 1
        assert (row["level"], row["pace"], row["turn_range"], row["distance_rate"]) == (
            level, SPEEDS[level], 17*SPEEDS[level], RATES[level])
        assert divmod(31+RATES[level-1]+past*RATES[level], 32) == (row["score"], row["points_fraction"])
        if level >= 34:
            assert row["flight"] == 30 and row["crouch"] == 23
    crossed = p.stage(at=65535, level=49, score=1, points_fraction=31)
    assert crossed["distance"] == 3 and crossed["level"] == 49
    assert (crossed["score"], crossed["points_fraction"], crossed["record_timer"]) == (3, 7, 90)
    still = p.stage(at=53700, level=48, rift_pending=1, points_fraction=31, ticks=5)
    assert still["distance"] == 53700 and still["score"] == 0 and still["points_fraction"] == 31
    print("All 50 speeds, distance bands, fractional carry, rollover and a stopped footfall passed.")


def controls(p):
    # Deliver a fresh D-pad tap at both limits of the approach. A
    # junction is at an integer position, but travel retains 8.8 precision.
    for level, speed in enumerate(SPEEDS):
        for late in range(4):
            p.cart.button("right", 1)
            row = p.stage(TURN, at=STARTS[level], level=level, turn_grace=late)
            travel = (speed//256)*RATES[level]//32
            assert bool(row["death_timer"]) == (late == 3) and row["score"] == travel+50*(late < 3)
        for extra in (0, 1):
            distance = 18*speed + extra
            p.cart.button("right", 1)
            row = p.stage(TURN, at=STARTS[level], level=level, ahead=(distance+255)//256,
                          fraction=(-distance)%256)
            assert (row["armed"], row["lane"]) == (1-extra, extra), (level, extra, row)
        if level == 49:
            continue
        # Put the upgrade 1, 8 or 16 ticks after the tap. Split the
        # remaining 17 ticks between the old speed and the faster steps.
        for old in (1, 8, 16):
            for extra in (0, 1):
                after = (17-old)*SPEEDS[level+1] + extra
                gap = (old+1)*speed - (-after)%256
                before = (gap+255)//256
                p.cart.button("right", 1)
                row = p.stage(TURN, level=level, at=STARTS[level+1]-before,
                              fraction=(-gap)%256, ahead=before+(after+255)//256)
                assert (row["armed"], row["lane"]) == (1-extra, extra), (level, old, extra, row)
    for kind in (ROOT, SWOOP):
        p.cart.button("b", 1)
        row = p.stage(kind, at=54000, level=49, crouch=23)
        assert row["slide"] == 23 and row["score"] == 51 and not row["hit"]
    print("Fresh turns and late inputs passed at every speed, including all 49 upgrades and last-tick ducks.")


def gaps(p):
    # Approach on the marked lane. Trigger the first pickup at precisely
    # 140/141 units, then jump on the third cue using a normal A press.
    for kind, depth, lead in ((TEAR, 1, 90), (TEAR, 2, 94), (TEAR, 3, 98), (CREEPER, 1, 99)):
        row = p.stage(kind, ahead=lead+46, tape=1, depth=depth, lead=lead, at=54000,
                      level=49, flight=30, prior=1000)
        assert row["tape_progress"] == 1
        for _ in range(15):
            p.cart.tick(1, True, False)
            if p.get("bonus"):
                break
        else:
            raise AssertionError(("No third cassette", kind, depth))
        p.cart.button("a", 1)
        p.cart.tick(35, True, False)
        assert not p.get("death_timer") and not p.get("hit") and p.get("bonus") == 1
        travel = (p.get("distance")-54000)*10//32
        assert p.get("score") == travel+200
    # At maximum pace the lip can hold forward travel. Sweep takeoff
    # before AND during that rescue window on each blocked shape.
    for lanes in (1, 2, 3, 4, 6):
        for attempt in range(31):
            mask = lanes if attempt else 7 ^ lanes
            lane = next(i-1 for i in range(3) if mask & (1<<i))
            p.stage(SPLIT, level=49, at=54000, ahead=220, lanes=lanes,
                    flight=30, lane=lane & 255, offset=(lane*34) & 255, prior=1000)
            p.cart.tick(attempt or 1, True, False)
            if attempt:
                p.cart.button("a", 1)
            for _ in range(70):
                p.cart.tick(1, True, False)
                if p.get("death_timer") or p.mem[p.s["route"]+4] & 8:
                    break
            else:
                raise AssertionError(("Unresolved long rift", lanes, attempt))
            assert bool(p.get("death_timer")) == bool(attempt), (lanes, attempt)
            assert not attempt or p.get("fail_reason") == 2
            p.cart.tick(2, True, False)  # release A before restoring the checkpoint
    print("Full-speed jump cues, supported lanes and 150 blocked long-rift takeoffs passed.")


def record_cue(p):
    # Read both visible rows so a single off-color frame during the
    # completion animation or record message fails the check.
    red, blue, amber = (248, 88, 96), (112, 192, 248), (248, 200, 80)
    glyphs = {}
    for ch in set(GLYPHS):
        for ink in (red, blue, amber):
            tile = np.full((8, 8, 3), (8, 16, 32), dtype=np.uint8)
            for y, row in enumerate(FONT[ch].split(), 1):
                for x, bit in enumerate(row, int(ch != "@")):
                    if bit == "1":
                        tile[y, x] = ink
            glyphs[tile.tobytes()] = ch, ink if ch != " " else None

    for action in ("a", "b"):
        # An action, third pickup and record all land in the same tick.
        p.cart.button(action, 1)
        p.stage(TAPES, tape=1, flags=3, rate=5, clock="005:00")
        assert p.get("action_accent") and p.get("next_fx")
        banner, three_tapes, notes = [], [], []
        for i in range(110):
            note = p.get("record_note")
            if not notes or note != notes[-1]:
                notes.append(note)
            if p.get("action_accent") or p.get("next_fx"):
                assert note == 1  # both channels are available to gameplay first
            strip = lcd(p.cart)[:16].reshape(2, 8, 20, 8, 3).transpose(0, 2, 1, 3, 4)
            cells = [glyphs[cell.tobytes()] for cell in strip.reshape(40, 8, 8, 3)]
            label = "".join(ch for ch, _ in cells)
            colors = [ink for _, ink in cells]
            assert HUD.fullmatch(label[:20]) and label[20:] in (" "*20, " - NEW HIGH SCORE - ")
            assert set(colors[:6]) <= {red, None} and set(colors[14:20]) <= {amber, None}
            assert set(colors[6:14]) == {blue}, (action, i, label, colors[6:14])
            assert set(colors[20:]) <= {blue, None}, (action, i, label, colors[20:])
            if label[20:].strip():
                banner.append(i)
            if label[15:18] == "@@@":
                three_tapes.append(i)
            p.cart.tick(1, True, False)
        assert banner == list(range(banner[0], banner[0]+90))
        assert three_tapes == banner[:18]
        assert notes == [1, 2, 3, 4, 5, 0]
    print("Red clock, steady blue score, three amber tapes, 90 blue record frames and action priority passed.")


def assert_memorial(p, reason, score, prior, clock):
    p.wait_for(4)
    p.cart.tick(3, True, False)
    assert p.get("best") == max(score, prior) and p.get("starting_best") == prior
    assert np.array_equal(lcd(p.cart), results(score, prior, reason, clock)), (reason, score, prior, clock)


def endings(p):
    for initial, final in (("000:59", "01:00"), ("004:59", "05:00"), ("099:59", "100:00"),
                           ("112:34", "112:35"), ("999:59", "999:59")):
        for reason, (kind, state) in enumerate((
                (ROOT, dict(chase=2)), (TURN, dict(turn_grace=3)),
                (SPLIT, dict(ahead=35, jump=2, jump_span=38, lanes=3)))):
            row = p.stage(kind, score=4000, prior=4100, clock=initial,
                          clock_phase=262144-4389, **state)
            assert row["death_timer"] and p.get("fail_reason") == reason
            p.cart.tick(12, True, False)
            assert text(p.cart)[0] == f"{final:<6}00004000    X1"
            assert_memorial(p, reason, 4000, 4100, final)
            assert p.get("clock_phase") == 0
        p.stage(clock=initial, clock_phase=262144-4389, score=4000, prior=4100)
        p.cart.tick(5, True, False)
        p.cart.button("start", 2)
        p.wait_for(3)
        run = p.get("score")
        p.cart.button("select", 2)
        assert_memorial(p, 3, run, 4100, final)
    # A tie stays ordinary. A first positive score gets the ending without
    # triggering the in-run fanfare. A queued flourish cannot survive death.
    for prior in (0, 1, 2):
        row = p.stage(TURN, turn_grace=3, score=1, prior=prior, points_fraction=28)
        assert row["death_timer"] and row["score"] == 2 and not row["record_note"]
        assert row["record_timer"] == (90 if prior == 1 else 0)
        assert_memorial(p, 1, 2, prior, "00:00")
    print("All endings match the 160x144 master with 01:00, 05:00, 100:00, 112:35 and 999:59. "
          "Fatal ticks, ties and first records passed.")


def pause_and_save(p):
    # First slot contains the old high. The flash, banner and running
    # score must survive the illustrated pause and exactly one resume.
    p.stage(TAPES, tape=1, flags=3, rate=5)
    cart = p.cart
    cart.tick(3, True, False)
    assert text(cart) == ("00:00 00000250 @@@X5", "- NEW HIGH SCORE -")
    cart.button("start", 2)
    p.wait_for(3)
    keys = ("clock_phase", "record_timer", "score", "line_flash", "distance")
    frozen = [p.get(k) for k in keys]
    assert 0 < frozen[1] < 90 and frozen[3]
    cart.tick(3700, False, False)
    assert frozen == [p.get(k) for k in keys] and p.clock() == "000:00"
    notes = [p.get("record_note")]
    cart.button("start", 2)
    p.wait_for(2)
    assert text(cart)[1] == "- NEW HIGH SCORE -"
    for i in range(140):
        cart.tick(1, True, False)
        phase = p.get("clock_phase")
        elapsed = ((int(p.clock()[-2:])*262144+phase)-frozen[0])//4389
        assert abs(elapsed-i) <= 5, (elapsed, i)
        if i < frozen[1]-5:
            assert text(cart)[1] and abs(p.get("record_timer")+elapsed-frozen[1]) <= 1
        if i > frozen[1]+5:
            assert not text(cart)[1] and not p.get("record_timer")
        note = p.get("record_note")
        if notes[-1] != note:
            notes.append(note)
    assert notes == [1, 2, 3, 4, 5, 0], notes
    cart.button("start", 2)
    p.wait_for(3)
    final = p.clock()[1:]
    score = p.get("score")
    assert bytes(p.mem[0, 0xa000:0xa00e]) == slot(1)+bytes(7)
    cart.button("select", 2)
    assert_memorial(p, 3, score, 1, final)
    save = bytes(p.mem[0, 0xa000:0xa00e])
    assert save == slot(1) + slot(score)
    cart.button("a", 2)
    p.wait_for(2)
    assert p.get("starting_best") == score and not p.get("score")
    assert not any(p.get(k) for k in ("new_record", "record_note", "record_timer", "bonus", "level"))
    assert text(cart) == ("00:00 00000000    X1", "")
    return score, save


def persistence(data, symbols, score, save):
    # Reload with both slots intact, a torn write, and a valid empty save.
    for source, expected in ((save, score), (save[:-1]+bytes([save[-1]^1]), 1), (b"", 0)):
        p = Probe(data, symbols, source)
        try:
            assert p.get("starting_best") == p.get("best") == expected
            if expected != score:
                continue
            p.stage(TAPES, flags=3, tape=1, score=score, prior=score)
            p.cart.tick(10, True, False)
            p.cart.button("start", 2)
            p.wait_for(3)
            updated = p.get("score")
            p.cart.button("select", 2)
            assert_memorial(p, 3, updated, score, "00:00")
            assert bytes(p.mem[0, 0xa000:0xa00e]) == slot(updated)+slot(score)
            p.cart.button("b", 2)
            p.wait_for(0)
            p.cart.tick(5, True, False)
            assert any(np.array_equal(lcd(p.cart), pose) for pose in title_poses(updated))
        finally:
            p.cart.stop(save=False)
    print("Pause, resume, one record flourish, quit, retry, title and both save slots passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--listings", type=Path)
    args = parser.parse_args()
    data = args.rom.read_bytes()
    symbols = addresses(data, args.listings) if args.listings else link(data)
    p = Probe(data, symbols, slot(1))
    try:
        awards(p)
        progression(p)
        controls(p)
        gaps(p)
        record_cue(p)
        endings(p)
        score, save = pause_and_save(p)
    finally:
        p.cart.stop(save=False)
    persistence(data, symbols, score, save)


if __name__ == "__main__":
    main()

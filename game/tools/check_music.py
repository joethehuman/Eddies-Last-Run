"""Compare the editable parts, register pairs and film cues with a linked GBC."""
import argparse
from pathlib import Path
from struct import pack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"music"))
from scenes import opening
from score import CHASE, MEMORIAL, RECORD, TITLE
from voices import clean, pickup

BANK = 16384
BAR = 16 * 36


def check(rom):
    parts = CHASE + [TITLE, MEMORIAL, RECORD]
    unique = {}
    orders = [bytes(unique.setdefault(row, len(unique)) for row in part) for part in parts]
    assert len(CHASE) == 4
    assert all(len(order) % 4 == 0 and order for order in orders)
    # Follow the three-byte banked pointers from the table in the sound bank.
    # The two waveforms and the first bar identify the directory without a map.
    core = rom[4*BANK:5*BANK]
    # This pulse-2 answer is a queued road effect, independent of the
    # four-bar memorial ending. Durations are in LCD refreshes.
    flourish = b"".join(pack("<HBB", *note) for note in (
        (1825, 6, 0x72), (1860, 6, 0x72), (1899, 6, 0x72), (1936, 12, 0x82), (0, 0, 0)))
    assert core.count(flourish) == 1, "Missing or stale in-run high score cue"
    assert len(CHASE[3]) == 96
    signatures = bytes(pickup()+clean())
    assert core.count(signatures) == 1, "Missing or stale instrument samples"
    pos = core.index(signatures) + len(signatures)
    for i, bar in enumerate(unique):
        ptr = int.from_bytes(core[pos:pos+2], "little")
        bank = core[pos+2]
        assert 124 <= bank < 132 and BANK <= ptr <= 2*BANK-BAR, (i, bank, ptr)
        offset = (bank-1)*BANK + ptr
        assert len(bar) == BAR and rom[offset:offset+BAR] == bar, f"Measure {i} differs"
        pos += 3
    # The bank-local order directory follows the seven order lists.
    pos += sum(map(len, orders))
    for i, order in enumerate(orders):
        addr = int.from_bytes(core[pos:pos+2], "little") - BANK
        assert addr >= 0 and core[pos+2] == len(order) and core[addr:addr+len(order)] == order, i
        pos += 3
    shots = opening()
    pos += sum(20*(len(shot)+1) for shot in shots)
    for i, shot in enumerate(shots):
        addr = int.from_bytes(core[pos:pos+2], "little") - BANK
        stream = b"".join(pack("<H", t)+notes for t, notes in shot) + b"\xff\xff"+bytes(18)
        assert addr >= 0 and core[addr:addr+len(stream)] == stream, f"Opening shot {i+1}"
        pos += 2
    assert all(bar[0] & 0x80 for bar in (TITLE[0], CHASE[0][0]))
    print(f"Matched the record flourish, both waves, {len(unique)} measures, {sum(map(len, orders))} arranged bars "
          f"and {sum(map(len, shots))} timed film rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom.read_bytes())

"""Compare every linked roadside pose against its art on each district skyline."""
import argparse
import re
from pathlib import Path

from PIL import Image

from frontage_tiles import DIRECTORY, FIRST_BANK, END_BANK, STEP, patch
from landmarks import FRONTAGES, PASS_LENGTH
from road_geometry import SKY, SRC, mirrored_tiles, pack_rows, tile
from road_sky import build_sky_assets


def check(rom):
    # Reproduce the actual tile-limited sky using indexed pixels only.
    with Image.open(SKY) as sky:
        _, vistas = build_sky_assets(sky, tile, mirrored_tiles, pack_rows, lambda *args: None)
    header = (SRC / "frontages.h").read_text()
    table = header.split("frontage_banks[] = {")[1].split("}")[0]
    banks = bytes(map(int, re.findall(r"\d+", table)))
    per_lot = PASS_LENGTH // STEP
    assert len(banks) == (len(FRONTAGES)-1)*per_lot and banks in rom
    for pose, bank in enumerate(banks):
        assert FIRST_BANK <= bank < END_BANK
        page = rom[bank*16384:(bank+1)*16384]
        slot = 2*(pose % DIRECTORY)
        start = int.from_bytes(page[slot:slot+2], "little") - 0x4000
        assert 2*DIRECTORY <= start < len(page) and start % 16 == 0
        data = page[start:]
        count = data[0]
        cells = data[9:9+2*count]
        kind, frame = divmod(pose, per_lot)
        for district, sky in enumerate(vistas):
            where = kind+1, frame*STEP, district
            offsets, pixels = patch(kind+1, frame*STEP, sky)
            assert count == len(offsets), where
            assert cells == b"".join(i.to_bytes(2, "little") for i in offsets), where
            strip = data[1+district]*16
            assert strip >= 9+2*count, where
            assert data[strip:strip+16*count] == pixels, where
    print(f"Matched {len(banks)} poses across {len(vistas)} districts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    check(parser.parse_args().rom.read_bytes())

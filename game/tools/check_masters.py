"""Re-export the active Aseprite artwork into a temporary folder and check its build inputs."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from obstacle_art import SHEETS

ART = Path(__file__).resolve().parents[1] / "art"


def sources():
    for stem in ("road-surface", "turn-sign", "roadside/type/Small sign type"):
        yield stem, 1, 1
    for key, (name, columns, frames, _, _) in SHEETS.items():
        folder = "obstacles" if key in ("bat", "glide") else "storm"
        yield f"{folder}/{name}", columns, frames
    for name in ("house", "lab", "mailbox", "ranch", "school", "tower", "trailer", "warm_trailer"):
        yield f"roadside/streets/{name}", 12, 144
    for name in ("Bolt", "Fall", "Runner", "Motion", "Pickups", "Guide", "Pause", "Results"):
        yield f"storm/{name}", 1, 1
    yield "storm/Flock", 6, 6
    yield "storm/Horizon", 1, 8
    yield "storm/Opening", 4, 4
    yield "storm/Title", 2, 2


def compare(actual, path):
    with Image.open(path) as expected:
        if actual.size != expected.size:
            raise ValueError(f"{path.name} has different dimensions from the master")
        if expected.mode == "P" or actual.mode == "P":
            if expected.mode != actual.mode or actual.tobytes() != expected.tobytes():
                raise ValueError(f"{path.name} has different material or transparency indices")
            # A change in the palette order can break the tile compiler even
            # when two material inks happen to have the same displayed color.
            used = (1 + expected.getextrema()[1]) * 3
            if actual.getpalette()[:used] != expected.getpalette()[:used]:
                raise ValueError(f"{path.name} has a different indexed palette")
        if actual.convert("RGBA").tobytes() != expected.convert("RGBA").tobytes():
            raise ValueError(f"{path.name} differs from the visible Aseprite composite")


def check(cli):
    masters = frames = 0
    with TemporaryDirectory() as stage:
        for stem, columns, count in sources():
            target = Path(stage) / (Path(stem).name + ".png")
            meta = target.with_suffix(".json")
            # A sheet export turns index zero into transparency on the
            # single-frame asphalt master. Use normal Save As for stills.
            export = (["--save-as", target] if count == 1 else
                      ["--sheet", target, "--sheet-columns", str(columns)])
            subprocess.run([
                cli, "-b", ART / (stem + ".aseprite"), *export,
                "--format", "json-array", "--data", meta,
            ], check=True, stdout=subprocess.DEVNULL)
            if len(json.loads(meta.read_text())["frames"]) != count:
                raise ValueError(f"{stem} must contain {count} frames")
            with Image.open(target) as actual:
                if stem == "storm/Title":
                    for x, name in ((0, "Title"), (160, "Strum")):
                        compare(actual.crop((x, 0, x+160, 144)), ART / "storm" / (name + ".png"))
                else:
                    compare(actual, ART / (stem + ".png"))
            masters += 1
            frames += count
    print(f"{masters} Aseprite masters, {frames} frames match the build PNGs and material indices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aseprite", default="aseprite", help="path to the Aseprite executable")
    check(parser.parse_args().aseprite)

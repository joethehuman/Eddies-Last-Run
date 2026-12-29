#!/usr/bin/env python3
"""Build the checked-in cartridge sources with stock GBDK-2020 on macOS or Linux."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


GAME = Path(__file__).resolve().parents[1]


def sdk_root():
    if os.environ.get("GBDK_HOME"):
        sdk = Path(os.environ["GBDK_HOME"]).expanduser()
    elif shutil.which("lcc"):
        sdk = Path(shutil.which("lcc")).resolve().parents[1]
    else:
        sdk = Path.home() / "Library/Application Support/modretro-chromatic/toolchain/.local/gbdk"
    if not (sdk / "bin/lcc").is_file():
        raise SystemExit("Set GBDK_HOME to the directory containing bin/lcc from GBDK-2020 4.5.0.")
    return sdk.resolve()


def build():
    sdk = sdk_root()
    config = json.loads((GAME / "build.json").read_text())
    sources = sorted(Path("game/src") / p.name for p in (GAME / "src").iterdir()
                     if p.suffix in (".c", ".s"))
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        # Keep paths passed to the compiler free of spaces and apostrophes.
        (stage / "gbdk").symlink_to(sdk, target_is_directory=True)
        (stage / "game").symlink_to(GAME, target_is_directory=True)
        env = dict(os.environ, GBDKDIR=str(stage / "gbdk") + os.sep)

        def lcc(*flags):
            subprocess.run(["gbdk/bin/lcc", "-msm83:gb", *flags], cwd=stage, env=env, check=True)

        def compile_unit(source):
            obj = source.with_suffix(".o").name
            lcc("-Igame/include", "-Igame/src", "-c", "-o", obj, source)
            return obj

        with ThreadPoolExecutor(max_workers=4) as pool:
            objects = list(pool.map(compile_unit, sources))
        lcc("-Wl-u", "-Wm-yC", "-Wm-yn" + config["title"], "-Wm-yt" + str(config["mapper"]),
            "-Wm-yo" + str(config["romBanks"]), "-Wm-ya" + str(config["ramBanks"]),
            "-o", "release.gbc", *objects)
        return (stage / "release.gbc").read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path,
                        default=GAME.parent / "build/candidate/eddies-last-run.gbc")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".gbc":
        parser.error("Choose a .gbc output file.")
    data = build()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"{sha256(data).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()

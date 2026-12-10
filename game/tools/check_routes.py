"""Build and run the cartridge's route generator on the host, including distance wrap."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

GAME = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="eddie-routes-") as tmp:
        root = Path(tmp)
        (root / "gb").mkdir()
        (root / "gb/gb.h").write_text("#include <stdint.h>\n#define BANKED\n#define NONBANKED\n")
        executable = root / "check"
        subprocess.run([
            *shlex.split(os.environ.get("CC", "cc")), "-std=c99", "-O2",
            "-I", root, "-I", GAME / "src", GAME / "src/route.c",
            GAME / "tests/route_rules.c", "-o", executable,
        ], check=True)
        subprocess.run([executable], check=True)


if __name__ == "__main__":
    main()

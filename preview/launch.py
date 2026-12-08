"""Assemble an explicit cartridge and serve only its private player directory."""
import argparse
import base64
import hashlib
import json
import re
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("rom", type=Path)
parser.add_argument("commit")
parser.add_argument("output", type=Path)
parser.add_argument("--port", type=int, default=8789)
parser.add_argument("--assemble-only", action="store_true")
args = parser.parse_args()
if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
    parser.error("supply the full lowercase source commit")
if args.output.exists():
    parser.error("choose a fresh output directory")
source = Path(__file__).parent / "player"
rom = args.rom.read_bytes()
digest = hashlib.sha256(rom).hexdigest()
name = f"rom/eddies-last-run-{digest[:12]}.gbc"
shutil.copytree(source, args.output)
# Include the native-color dedication in the first document paint, even if
# the ROM, emulator, or additional image requests are still waiting.
card = base64.b64encode((source / "dedication.png").read_bytes()).decode("ascii")
index = args.output / "index.html"
index.write_text(index.read_text().replace('src="dedication.png"', f'src="data:image/png;base64,{card}"'))
(args.output / "rom").mkdir()
(args.output / name).write_bytes(rom)
manifest = args.output / "gbstudio.json"
config = json.loads(manifest.read_text())
config.update(commit=args.commit, sha256=digest, rom=name)
manifest.write_text(json.dumps(config, indent=2) + "\n")
print(args.output.resolve(), digest, flush=True)
if not args.assemble_only:
    handler = partial(SimpleHTTPRequestHandler, directory=args.output.resolve())
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()

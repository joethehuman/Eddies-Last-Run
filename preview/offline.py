"""Bundle the selected ROM, player, WebAssembly and licenses in one local HTML file."""
import argparse
import base64
import hashlib
import json
import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "player"


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def assemble(rom, commit):
    config = json.loads((SOURCE / "gbstudio.json").read_text())
    config.update(commit=commit, sha256=hashlib.sha256(rom).hexdigest())
    payload = dict(config=config, rom=encoded(rom),
                   wasm=encoded((SOURCE / "js/binjgb.wasm").read_bytes()))
    html = (SOURCE / "index.html").read_text()
    html = html.replace("Private playtest", "Offline player").replace(" · Playtest</title>", " · Offline player</title>")
    html = html.replace("review build of Eddie’s Last Run", "edition of Eddie’s Last Run")
    root = SOURCE.parents[1]
    notices = ("LICENSE", "NOTICE.md", "game/credits/Portrait.txt", "licenses/ModRetro-plugin-MIT.txt")
    legal = "\n\n".join((root / name).read_text(encoding="utf-8") for name in notices)
    html = html.replace("</footer>", ' · <a download="Eddies-Last-Run-Notices.txt" '
                        f'href="data:text/plain;base64,{encoded(legal.encode())}">License and credits</a></footer>')
    scripts = re.findall(r'<script defer src="(js/[^"]+)"></script>', html)
    if scripts != ["js/binjgb.js", "js/controls.js", "js/saves.js", "js/script.js"]:
        raise ValueError("Check player script dependencies before packaging")
    html = re.sub(r'<script defer src="[^"]+"></script>\n', "", html)
    html = re.sub(r'<link rel="stylesheet" href="(css/[^"]+)">',
                  lambda m: "<style>\n" + (SOURCE / m[1]).read_text() + "</style>", html)
    html = html.replace('src="dedication.png"', 'src="data:image/png;base64,' +
                        encoded((SOURCE / "dedication.png").read_bytes()) + '"')
    html = re.sub(r'href="([\w.-]+\.txt)"', lambda m:
                  f'download="{m[1]}" href="data:text/plain;base64,{encoded((SOURCE / m[1]).read_bytes())}"', html)
    html = html.replace('id="download" download',
                        f'id="download" download="eddies-last-run-{commit[:7]}.gbc"')
    # Inline scripts are synchronous. Run them after all controls and the first-paint card.
    inline = ['globalThis.eddieOffline = ' + json.dumps(payload, separators=(",", ":")) + ';']
    inline.extend((SOURCE / name).read_text() for name in scripts)
    if any("</script" in text.lower() for text in inline):
        raise ValueError("Embedded script contains a closing tag")
    html = html.replace("</body>", "\n".join("<script>\n" + text + "\n</script>" for text in inline) + "\n</body>")
    return html, config["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("commit")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("supply the full lowercase source commit")
    if args.output.suffix.lower() != ".html" or args.output.exists():
        parser.error("choose a new HTML file")
    html, digest = assemble(args.rom.read_bytes(), args.commit)
    with args.output.open("x", encoding="utf8") as destination:
        destination.write(html)
    print(args.output.resolve(), digest)


if __name__ == "__main__":
    main()

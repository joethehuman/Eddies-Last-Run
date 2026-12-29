# Eddie’s Last Run

I made this Game Boy Color game for G. Outrun the demobats, dodge vines and pick a line through the Upside Down. A third cassette is worth twice as much, but it might be one jump too far.

An unofficial *Stranger Things* fan game.

## [Christmas 2026 edition · v1.0.1](https://github.com/joethehuman/Eddies-Last-Run/releases/tag/v1.0.1)

**[Download the game and manual](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/eddies-last-run-v1.0.1.zip)** · [Read the illustrated manual](docs/Eddies-Last-Run-Manual.pdf) (16 pages) · [Download PDF](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/Eddies-Last-Run-Manual.pdf)

The game is free. Unzip the download and open `Play.html` in a browser, or open the `.gbc` file in a Game Boy Color emulator. You can also play on compatible hardware such as the ModRetro Chromatic.

[Offline player](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/eddies-last-run-v1.0.1-offline.html) · [Cartridge ROM](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/eddies-last-run-v1.0.1.gbc) · [Editable source](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/eddies-last-run-v1.0.1-source.zip) · [Checksums](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/SHA256SUMS.txt) · [Licenses and credits](https://github.com/joethehuman/Eddies-Last-Run/releases/download/v1.0.1/LICENSES.txt)

## Play

Press A or Start to skip the guitar pick, then press again to play. Left and Right change lanes or take a corner. A or Up jumps. B or Down ducks. Start pauses the run. On a keyboard, use the arrow keys, Z for A, X for B and Enter for Start.

[Controls and build instructions](game/README.md) · [Scoring](game/SCORING.md) · [Original score](game/music/README.md)

## Build

With Python 3 and GBDK-2020 4.5.0 installed, set `GBDK_HOME` to the directory containing `bin/lcc` and run `python3 game/tools/build_rom.py`. The result is `build/candidate/eddies-last-run.gbc`. The Christmas ROM has SHA-256 `e6383ccd00fa1df058d33bf1f905de6e5a2e8e5813040ef53b290b1f0219b15a`.

## How the game grew

[Tempest Encore](https://github.com/joethehuman/Eddies-Last-Run/tree/tempest-encore-dedication) preserves the early ROM, results screen and editable source. You can follow [the work on Dustin’s cap](https://github.com/joethehuman/Eddies-Last-Run/commit/ae2585eb0d95e1a3ae1b0e1ae96573ef38543c06) or [browse the full history](https://github.com/joethehuman/Eddies-Last-Run/commits/main/).

The Christmas ROM first shipped as [v1.0](https://github.com/joethehuman/Eddies-Last-Run/releases/tag/v1.0). The [v1.0.0 tag](https://github.com/joethehuman/Eddies-Last-Run/tree/v1.0.0) points to that same commit, which also contains an older Tempest Encore ROM at the top level. The v1.0.1 source adds the manual, license and build instructions and removes those prototype files. All three versions of the Christmas cartridge are byte-for-byte identical.

## Making your own version

The game is source-available. My original contributions, including code, artwork, music and the manual, are available under [Elastic License 2.0](LICENSE) to the extent I control those rights. You can change or remove the personal dedications in your own version. Keep required notices intact and mark your changes.

See [permissions and credits](NOTICE.md) for the original artists, software licenses and limits on third-party material. No franchise rights or official endorsement are included.

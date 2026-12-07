# Eddie's Last Run

A private Game Boy Color fan game Joe made for G to play on the ModRetro Chromatic. Eddie runs through the Upside Down while demobats close in. Think Temple Run: quick to learn, harder as it speeds up, satisfying to retry for a better score. This is a polished arcade runner, not a long campaign. Keep the gift and its source private unless Joe explicitly decides otherwise. Preserve the existing credits and do not reuse licensed or fan-game assets in a public release without checking the rights.

## Start from Tempest Encore

- The canonical baseline is the dedication-restored **Tempest Encore**, not the older Forest Hills Run, Endless, or Upside Down workspaces. The repo baseline includes `Eddies-Last-Run-Tempest-Encore.gbc`, the editable source under `game/`, and the results-screen reference. If opening the Desktop archive instead, extract `Tempest-Encore-Source.zip` and work in its extracted source; editing the ZIP or the ROM alone is not an editable project.
- Keep the original guitar-pick dedication, **“Built for G by Dad”**, before the title on every cold boot. It lasts about 2½ seconds and A or Start skips it without also starting the game. Its editable source is `game/art/dedication.png`; `game/tools/build_art.py` packs it, and `game/src/ui_dedication.c` controls display and input.
- Preserve the current Tempest Encore title, guide, pause and Eddie memorial/results screens unless the task requests a change. Keep the 4 MiB GBC cartridge configuration and SRAM high-score support stable. Do not flash, overwrite, or erase a cartridge without Joe asking.

## Gameplay and art

- The fixed opening teaches the player and passes recognizable Hawkins landmarks. After it, the seeded route varies hazards, cassette trails and junctions. The game is endless, including after its 21st speed tier. Keep turns and lane-specific danger readable at speed; no blind hits, unclear silhouettes, or cheap deaths.
- Left/Right changes lane or takes a marked junction. A jumps, B/Down ducks, Start pauses/resumes/retries, and Select while paused ends the run and saves a record. B on the title opens the guide. Verify any browser control labels against the actual preview mappings.
- Cassettes and clean actions reward timing, with streaks up to ×5. A clipped hazard brings the pursuing bats nearer. An unavoidable full-width rift should need a readable jump; partial rifts and vines should leave a clear lane where designed; full-width bat waves should read as a duck. Where a cassette trail points into a rift, the third pickup's sound must leave enough time to jump even at top speed. Preserve that cue when changing pacing.
- Judge art at native 160×144 and in motion. Use Aseprite for pixel edits where possible, keep indexed masters, and inspect outlines, colors, and silhouette frame by frame. Keep the road, Eddie, threats and cassettes separable against a dark storm palette. Preserve intentional storm and memorial art; do not substitute generated images for reviewed native game art. If adding high-color or changing timing-sensitive rendering, verify on hardware before claiming native compatibility.

## Edit, build, and prove it

- `game/src/game.c` owns controls, pacing, pursuit and scoring; `route.c` owns hazards and route sequencing; `road.c` owns road rendering; `sound.c` and `save.c` own audio and records. Read `game/README.md` before editing. Regenerate generated C tile data with the appropriate `game/tools/` scripts rather than hand-editing it. Preserve the layered Aseprite source and its indexed export.
- From a folder containing `game/`, use the documented Mac helper and GBDK 4.5.0. The helper uses the installed ModRetro toolchain and Node.js; Python with Pillow is needed for art packing. These are external dependencies, not bundled here. Build to a separate candidate path so the tagged baseline ROM stays untouched.
  ```sh
  STUDIO="$HOME/Documents/ChatGPT/ModRetro Games/.agents/skills/sammy-game-boy-studio/scripts/studio.py"
  python3 "$STUDIO" build game /tmp/eddie-candidate.gbc
  python3 "$STUDIO" verify game /tmp/eddie-candidate.gbc /tmp/eddie-evidence
  ```
- Replay boot → dedication → title/guide → gameplay → pause/retry → results. Check natural dedication timeout and both skip buttons, lane input and turn telegraphs, long partial rifts, third-cassette jump timing at high speed, ducking, pursuit, multiplier, and record persistence. Start with `game/playtest.json` and `game/playtests/`; add a targeted replay for a mechanic changed or a bug fixed. Test the exact ROM you deliver. State separately what passed in emulator, USB preview, and on hardware.
- For any playable update, open that exact build in the app's built-in side panel, preferably the ModRetro handheld preview. Leave an active older play session alone. Supply the ROM, exact source revision or path, controls, and a short capture when motion changed. Keep review small and show before/after for art or input feel.

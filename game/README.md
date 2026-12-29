# Eddie's Last Run: Upside Down

Run through the Upside Down, stay ahead of the demobats, and beat your best score. [Read the game manual](../docs/Eddies-Last-Run-Manual.pdf) (PDF, 16 pages).

Download the playable cartridge from the [Christmas release](https://github.com/joethehuman/Eddies-Last-Run/releases/latest) or build the editable project below. The original guitar-pick dedication, “Built for G by Dad”, appears for 2½ seconds at power-on. Press A or Start to skip the dedication and go to the title. The pick is in **art/dedication.png**.

Press B or Select on the title to open the guide. A or Start on the title or guide plays the 16-second opening. The run starts automatically, or you can press A or Start again to skip straight to the road. Release the button between presses. At the memorial, A or Start retries immediately. B returns to the title so the next start plays the opening again.

| Cartridge | Action | Mac launcher |
| --- | --- | --- |
| Left or Right | Move one lane. At the corner, tap in the direction of the yellow arrow. Release an early hold and tap again. | Left or Right arrow |
| A or Up | Jump a low vine or a short rift. A also starts a run or retries. | A, Z or Up arrow during a run |
| B or Down | Duck a bat wave or hanging vines. B opens the guide on the title screen. | S, X or Down arrow during a run |
| Start | Start, pause, resume, or retry. | Return |
| Select while paused | End the run and save a record. | Backspace |

**Watch the road.** Jump the short cracks across the street. You can slip around a two-lane crack or a low vine on the open side. A long rift runs down the street and outlasts a jump. Move onto solid pavement and stay there until the far edge passes. If the center is gone, either side works. You can still steer while airborne. Duck the three oncoming demobats and the high vines. A stumble brings the pursuing bats closer. The recoil and recovery last about half a second. The slowdown still lasts 22 ticks, and a new jump or slide can interrupt the recovery as soon as the original action lock ends. Clear hazards to shake them. Falling, missing a turn or stumbling again while the flock is close ends the run.

**Listen for three.** The top row shows active time in red, your score in blue and the three tapes and multiplier in gold. Pause to see your score and current multiplier under Eddie’s cassette. Take the side trail by the town sign. Later, decide whether to leave an open lane for the cassettes leading to a jump. The third pickup before a short rift is a good time to jump. On a long rift, the cassettes mark a safe path. Eddie needs his boots near the ground to collect them. The icons beside the multiplier fill one by one. Finishing a line briefly fills all three gold icons and plays a rising chime, with a shorter answer at ×5. The score stays blue.

Each cassette pays 25 points. Completing its line adds another 25, then raises your multiplier one step, up to ×5. A whole line earns 100 at ×1 and 500 at ×5. Clean obstacles and turns each pay 50 times your current multiplier. A miss leaves the multiplier alone. A stumble resets it to ×1. Distance pays separately, rising from four points per 32 road units to ten. See the [booklet scoring table](SCORING.md).

**Beat your best.** Pass a saved score to hear a short flourish and see NEW HIGH SCORE once. The clock includes turns and stumbles and stops when you pause or the run ends. Eddie’s memorial shows your score on the left and the best you started with on the right, with time and cause together underneath. A tie keeps the ordinary headings. The first scoring run earns a record ending. Higher scores persist in the same two checksummed battery-backed slots.

## How a run unfolds

The first hazard arrives about three seconds in. The green town sign grows on the left and reveals the coral “HELL” painted over “HAWKINS.” A free line of tapes gives Eddie room to try steering before the first corner. The starting district, opening distance, first hazard and bend vary between attempts. The first long rift comes after that corner and always leaves one dry side.

**src/route.c** selects from 27 short streets. Each has two to five beats and a junction. The patterns specify things like a lane change, a pair of different actions, a narrow path or a free trail. The game varies their orientation, timing, tape lanes and turn direction, avoids the previous two patterns and allows at most three streets between compulsory single-lane crossings. It chooses between streets with and without long rifts, mixing in recovery trails and quicker action pairs. A separate bag deals one short rift, low vine, hanging vine and bat wave per four regular hazards, with no repeat across refills. Long rifts and free lines leave the bag intact.

Short rifts use three depths as the pace increases. Some leave a way around. The generator limits consecutive short gaps of the same width to two. Across many runs, about a third of the gaps span the full road and require a jump. Long rifts can take the center, one edge or two adjacent lanes. Distances for a long rift are measured back from its exit. Following lines leave time for the previous landing, turn or crossing.

The junction arrow stays yellow as it approaches and passes. Tap in its direction just as Eddie reaches the corner. All 50 tiers use the same 20-tick window (about 335 ms), with 17 ticks on approach and three including the crossing. Early presses change lanes and holding them never triggers a turn. An opposite tap cancels an armed turn before the crossing. A fresh correction can still save it. The turn itself keeps Eddie in his chosen lane, so check which side the next tapes are on.

Eddie starts at 296/256 road units per tick and gains 20/256 every 570 road units up to tier 25 at 776/256, about two minutes in. Ten more steps, each 1,560 road units apart, lead to tier 35 at 976/256 around 3m 18s into a clean run. Fifteen smaller increases of 8/256 every 1,637 units bring Eddie to 1096/256 at 53,835 units, about 5:00. Top speed holds through distance wrap. Jump duration falls from 38 to 30 ticks by shortening the apex. Duck duration falls from 29 to 23. Both hold steady from tier 35, as does the 372-unit scenery span. No pace change shortens an action already in progress.

The clock accumulates 4,389/262,144 seconds per active display refresh independently of map redraws. Whole seconds carry into minutes. At 100:00 the clock takes the spare sixth cell and the results row recenters. Both displays hold at 999:59. Distance keeps its own fractional score in thirty-seconds of a point and splits a step when the rate changes.

Scenery has an independent random sequence. After the sign, each seven passes include the school, laboratory, water tower, bungalow, ranch and both trailer colors in shuffled order. No design repeats immediately. The two trailers stay separated. Houses alternate sides and ranches alternate mailbox details. Mailboxes face the asphalt. Each building gets a full stretch of road clear of corners and hanging vines. Its position follows distance, including when Eddie slows or stops at a broken edge.

## Red Storm study

The slate asphalt, plum shoulders, fractured rift walls, water tower, and pursuing bats are native artwork. Reflectors follow both curbs through each junction. The hand-pixeled turn arrow stands on a single mast behind the outer fence. The title, memorial, guide and pause screen share the lettering and colors in **art/storm**. Storm strikes follow an independent clock seeded when the run starts. Lightning starts with a leader, can fork at either of two bends and sometimes strikes twice. A distant crack arrives later than a nearby one. Thunder softens under action cues. **art/storm/Bolt.aseprite** holds the trunk, secondary stroke and roof-safe tip. Export to **Bolt.png** at 24×16. **tools/build_bolt.py** checks the bright joints and packs the three 8×16 patterns and their full-brightness palette. **src/art.c** assembles the strokes and **src/road.c** brightens only the cloud shelf.

## Editable source

This GBDK 4.5.0 project grew out of **Eddie's Last Run - Endless**. The editable cartridge source lives in the repository’s `game/` directory. See the [release guide](../README.md) for the Christmas download and the earlier Tempest Encore build.

- **src/game.c** handles steering, jumping, ducking, pursuit and scoring. **src/route.c** lays out the streets and bat formations.
- **art/road-surface.aseprite** holds three opaque 128×144 material strips in order from left to right. The first is asphalt, the second the left shoulder, and the third the right shoulder. Export the indexed sheet at 384×144 to **art/road-surface.png**. Soil and shadow use the same two inks in both hardware palettes so the curb can pass through an 8×8 tile at any angle.
- **tools/road_surface.py** projects the strips, pavement lip and lane dashes onto the bottom 160×88 pixels of the 160×144 screen. **tools/road_geometry.py** follows the same centerline through the straight, corner entry and bank. **tools/build_road.py** packs the completed views with the hazards and roadside lots.
- **tools/road_patches.py** runs as part of the road build. It bakes the touched cells of each distant rift and vine against all 36 pavement phases. The hidden page reserves its first 96 dynamic patterns for asphalt and the remaining 48 for the mixed cells and their sprite accents. Closer than 60 road units, full views preserve the painted contact masks. The road eases into their pavement phase during the approach.
- **tools/long_rifts.py** projects the continuous cuts onto the road and generates **src/long_rifts.h** and the **src/split_*.c** data banks. The converter mirrors only the crack, keeps the original pavement orientation and uses the same mixed tiles and transparent object detail as short rifts. In a mixed cell, the exposed stripe and asphalt follow the live pavement phase even when the crack holds its pose. The changing tiles form a short prefix before the aligned object pairs. Each variant shares a bank with the default strip, in bank 132 or aligned free space after road and distance data. **src/long_rift.c** selects the strip and clips falls to the lip. Once the lip is on screen a committed fall keeps that map and refreshes its actors. Up to 18 overflow patterns use the shared bank-one strip at page swap. Rebuild with **tools/build_road.py** when geometry or bank placement changes.
- **src/road.c** targets one road update every two display refreshes. **src/road_copy.c** starts the hidden tile transfer in the intervening VBlank. The main loop builds the map and streams the remaining data in blanking intervals. The sky cache belongs to each map page. Roof rows, object accents and score digits must all match when the page becomes visible.
- **art/turn-sign.aseprite** holds twelve native symmetric left-arrow sizes; export to **art/turn-sign.png** in the same indexed palette. **tools/turn_sign_art.py** fits an undistorted arrow cel within the projected plaque, draws the clean gray outline, and uses the mirrored turn map for right turns. Rebuild the roads after edits.
- **art/storm/Faults.aseprite**, **Low vines.aseprite** and **High vines.aseprite** hold the indexed ground hazards. Each 160×88 cel starts at LCD row 56. Short rifts have nine combinations of lane span and depth. Low vines have three lane layouts. High vines always span the street. For the two overhead poses crossing the slide, **tools/obstacle_tiles.py** reserves background pen zero for the road and gives the three vine inks CGB priority. Extra road markings stay behind the runner. Low vines retain ordinary priority. The distant reflections layer carries the two hot seams and the light on the vine crowns into the smaller poses. Export the same-name PNGs by rows, keeping all frames and transparent index zero. Use 12 columns for Faults, 10 for Low vines and 9 for High vines. The earlier timelines in **art/obstacles/** remain available for reference.
- **art/obstacles/Bat flight.aseprite** contains two wing poses at each of five incoming sizes and two pursuit sizes, anchored in 32×16 cels. Export both columns as an indexed PNG with transparent index zero. **Bat glide.aseprite** adds a middle pose for every size in one row of seven. **tools/build_art.py** checks the approach, contact and exit of all three bats with the full range of runner and pursuit poses. The largest wings take the first nine sprite slots and cross all three lanes before flying apart. After a successful duck Eddie stays low through the last 16 road units of the pass. This visual follow-through gives no extra protection.
- **art/roadside/** holds the indexed Aseprite masters, reference drawings in **approach/** and the small lettering in **type/**. The 38×12 town plate in **Small sign type** carries the green lettering and coral graffiti together. **tools/landmarks.py** positions the plate, posts, structures and mailboxes. **tools/build_roadside.py** assembles the original review atlases.
- **art/storm/Horizon.aseprite** contains the eight 160×40 district views. Export all eight indexed cels as one vertical strip to **Horizon.png**. Cloud rows use indices 1 to 4. Rows 24 through 39 use the two dark earth colors at indices 5 and 6. **tools/road_sky.py** uses exact tile flips and rejects art that needs more than 150 patterns.
- **art/roadside/streets/** holds the seven editable building sequences and a separate mailbox. Each Aseprite file has 144 indexed 80×48 cels at the projected screen positions, divided into Structure, Windows and trim, and Signs and details. The first cel begins at LCD row 40. **tools/frontage_tiles.py** packs all 144 distances per lot with up to 32 patterns in VRAM bank zero. Identical poses share records. All eight districts share map offsets, and each unique skyline behind the lot has its own matching pattern strip. The two dark inks shared with the ground leave room for two building accents. Hazard and junction details keep priority. The opening sign uses a dedicated map with object overlays. Its right edge follows the verge and reaches a steady passing speed as the plate grows. Its original inscription appears as one piece when it fits. A shorter lightning tip stays above roofs and the town sign.
- **art/storm/Pickups.aseprite** contains the cassettes and shadows. **tools/build_art.py** packs their indexed export alongside the separate bat and runner masters. It also computes mirrored object lists and the per-distance positions of the cassettes and incoming bats. Regenerate those tables if the lane width or projection changes.
- **art/storm/Runner.aseprite** is the editable 128×144 indexed sheet for Eddie. Export to **art/storm/Runner.png** with palette order intact and color zero transparent. Its four columns by three rows hold the straight run, left bank, and the four action poses (rise/land, jump tuck, duck/slide, stumble). **Motion.aseprite** contains the extended slide and the recovery pose in adjacent 32×48 cells. **tools/runner_art.py** packs the same pixels without resampling. The pass poses rise a pixel. Visual cadence increases gradually over the first 25 tiers. The GBC mirrors the left-bank cels for right banks. **art/sprite-studies.png** shows the packed runner and every small-sprite size.
- **art/storm/Fall.aseprite** contains the indexed 32×48 loss pose. Export it, Motion and Pickups as same-name PNGs. The transient masked tiles reuse incoming bat tiles only after the fall begins. The road packer derives each rift’s foreground edge from its painted shape. During the fall the renderer clips Eddie to that edge.
- **art/storm/Opening.aseprite** contains the four shots with separate speaker and dialogue layers. Export all four frames in a single row to **Opening.png**. **Flock.aseprite** has three small and three large wing cels in 32×16 frames. Keep the small silhouettes centered in the middle 16 pixels and export one horizontal strip to **Flock.png**. **tools/build_opening.py** uses **Opening.json** to produce the background, lighting and object data as part of the panel build. The four ROM banks 120–123 hold the shots in order. Once a run starts, the opening reuses the alternate title map at $9C00. Each VRAM bank provides up to 160 unsigned background patterns. In bank zero, tiles 160–219 carry still details and 220–255 hold the wings. The first eight object slots are reserved for motion. The packer checks the ten-object limit over the full flight path. Shot lengths are 237, 222, 200 and 272 refreshes including their fades. The third includes a 20-frame rest. Keep the scene clock and cue arguments 16-bit throughout.
- **art/storm/Title.aseprite** contains the close-up of Eddie. The two poses share linked cels except for **Picking hand and cuff**. The lettering, highlights and side rules have separate layers, as do the guitar neck, headstock, pickguard and lacquer. Eddie’s boot and back leg meet the **One-pixel baseline** at row 119. Keep x=64–127 and y=136–143 clear in both poses for the eight live digits. Joe’s earlier rooftop drawing and guitar corrections are in **art/rooftop/title.ora**.
- **art/storm/Results.aseprite** retains the layered memorial. Static 8×16 objects provide the extra colors on the title and memorial. The packer rejects a color or tile that does not fit. Keep the first 88 rows unchanged. A record swaps in the blue NEW HIGH SCORE! and PREV HIGH SCORE headings. The margins beside the winning digits on the left carry a small glint in time with the fanfare. The clock and cause share rows 112–119.
- **art/storm/Guide.aseprite** holds the controls and quick scoring tips. **Pause.aseprite** shows a cassette above the live totals and the resume and end controls. Keep the label free of text and use thin stripes for detail. Export both as opaque 160×144 PNGs. On pause, keep y=104–111 clear at x=8–71 for the eight score digits and x=120–127 for the live multiplier digit. **tools/build_panels.py** verifies the four arrow pivots and uses the title digits. Pause borrows 128 actor patterns in bank zero and up to 64 in bank one. Resume restores the actors and map without touching the pending road transfer.
- [**music/**](music/README.md) contains the editable score for *Buying Time*. The title wrist follows the 32-bar guitar arrangement. Four quieter cues follow the opening. The chase climbs from about 144 to 200 BPM with new arrangements at tiers 10, 22 and 35. The last spans 96 bars. Pulse 1 gives way to pickups and pulse 2 can carry a simultaneous action. The memorial and new record each have a separate ending. **src/sound.c** prepares each step and **src/sound_clock.c** plays it on the display clock. Run `python3 game/music/build.py` after editing the score, then build and run `python3 game/tools/check_music.py build/candidate/eddies-last-run.gbc`.
- **src/save.c** saves the record across two checksummed SRAM slots.

## Build the cartridge

Run these commands from the repository root with Python 3 and [GBDK-2020 4.5.0](https://github.com/gbdk-2020/gbdk-2020/releases/tag/4.5.0). Set `GBDK_HOME` to the unpacked directory containing `bin/lcc`. If it is unset, the builder checks `PATH` and the standard ModRetro installation on macOS. The checked-in C sources include the generated artwork and score. You only need the art tools to change those assets.

```sh
export GBDK_HOME="/path/to/gbdk"
python3 game/tools/build_rom.py
shasum -a 256 build/candidate/eddies-last-run.gbc
```

The Christmas cartridge has SHA-256 `e6383ccd00fa1df058d33bf1f905de6e5a2e8e5813040ef53b290b1f0219b15a`. The output goes in `build/candidate/` and never touches a cartridge or save file.

For a single offline file, run the following from the root of a Git clone. With a source ZIP, use the full commit ID for that source in place of `$(git rev-parse HEAD)`. Open **Play.html** and choose **Play with sound**. The selection unlocks audio before the cartridge boots, so the dedication still plays in full. The player reads the embedded ROM directly and checks its SHA-256. Each cartridge digest has separate preview saves. A browser can limit local files to session storage or deny storage altogether. The test uses Node 22 and Python with Pillow, and can take a third argument pointing to the linker symbol JSON to assert exact screen transitions.

```sh
python3 preview/offline.py build/candidate/eddies-last-run.gbc "$(git rev-parse HEAD)" build/candidate/Play.html
node preview/tests/offline.cjs build/candidate/Play.html build/candidate/eddies-last-run.gbc
```

From the checkout root, assemble and launch the private Binjgb player for that exact file. Supply its full source revision. The launcher prints its loopback URL. Keep the same host and port for browser records across revisions.

```sh
python3 preview/launch.py build/candidate/eddies-last-run.gbc "$(git rev-parse HEAD)" build/candidate/player
```

To play that cartridge in the ModRetro plugin’s handheld frame, add `--assemble-only` to the launcher command above, then run `node preview/chromatic.mjs build/candidate/player`. Open the printed local URL in Codex. The player displays the native-color dedication during startup and hands over on the first matching emulator frame.

If the browser shows **Enable sound**, click it during the dedication to hear the first guitar note. The launcher matches the handheld audio queue to the exported player's block size and latency. Run `node preview/chromatic.mjs build/candidate/player --check` to check the served cartridge and the handheld queue at 44.1, 48 and 96 kHz. Restart the preview with a new URL after changing its adapter.

Run `python3 game/tools/check_routes.py` with a host C compiler to check the actual route scheduler across all opening seeds and through distance wrap. This includes three scenery shuffles per seed, a side trail by the sign, a forced move after the first turn, late-game spacing and all five long-rift layouts. A host compiler can miss target-specific code generation bugs.

Run `python3 game/tools/check_compiled_routes.py build/candidate/eddies-last-run.gbc` with PyBoy, Pillow and GBDK 4.5.0. Set `GBDK_HOME` to the directory containing `bin/lcc` or put `lcc` on PATH. The test links into a temporary directory and requires a byte match before reading the route queue via the listings. To reuse an existing link, pass `--listings DIR` with the matching `release.gbc` and the `.rst` files for game, route, sound, sound_clock, road and road_copy. The driver uses button presses and private in-memory saves. It checks all 50 speeds, the clock, music transitions, the HUD with no prior best, hazard order across refills, long crossings and an expert early hold. At opening and maximum pace it checks that the arrow stays yellow through the turn and tests both edges of the input window, cancellation and correction independently of color.

Run `python3 game/tools/check_scoring.py build/candidate/eddies-last-run.gbc` with the same toolchain and optional `--listings DIR`. This separate test stages individual simulation ticks and private saves to check score sources, completion order, distance boundaries, turns, jumps, late ducks, cue priority, clock limits, pause, retry and persistence. It also compares the results screen against the original memorial and the expected labels, digits, clock and cause.

Run `python3 game/tools/check_long_rifts.py build/candidate/eddies-last-run.gbc` with Pillow and NumPy to compare all 275 linked views across 2,385 pavement variants and 600 fall-edge coordinates with the projection.

Run `python3 game/tools/check_frontages.py build/candidate/eddies-last-run.gbc` with Pillow and NumPy after changing the roadside graphics. It decodes both directions of each linked panorama and the tile patterns for every pose in all eight districts. It also checks that every building cell clears the pavement and its exposed corners match every road phase.

Run `python3 game/tools/check_road_patches.py build/candidate/eddies-last-run.gbc` with Pillow and NumPy after rebuilding the road. It decodes the ROM’s patch directories, palettes, mixed tiles and sprite accents and compares all 7,092 combinations with the original artwork on the projected pavement. Use a running emulator to check timing, page swaps and sprite limits separately.

The five ModRetro recordings use A to leave the pick, Start on the title and a new A press to leave the opening. The four marked frames in each sheet show the obstacle sequence, a stumble and pursuit, the welcome sign and landmarks, a fall and retry, and a turn into a long rift. When startup timing changes, inspect all five sheets. Generic replay receipts measure sampled screen/input response. To verify gameplay, observe the native state move from title or guide into a run and the distance advance. For sound, capture varying PCM during a known game cue. A dedication skip or silent buffers alone do not establish either result.

After exporting the editable art, run `python3 game/tools/check_masters.py` with Aseprite on your path, or pass `--aseprite` and the path to its executable. This re-exports the active masters to a temporary directory and compares every composite, palette index and used ink with the build PNGs. Use **Save As** for single images. A sheet export can make the darkest asphalt ink transparent.

To regenerate the tiles after editing the art, use Python with Pillow and NumPy.

```sh
python3 -B game/tools/build_art.py
python3 -B game/tools/build_bolt.py
python3 -B game/tools/build_road.py
python3 -B game/tools/build_panels.py
```

Use native 160×144 RGB555 (every RGB channel a multiple of eight). Export the first two cels of **art/storm/Title.aseprite** to **Title.png** and **Strum.png**. Export the visible composite of **Results.aseprite** to **Results.png**. Keep the live number areas clear. **Title.json** and **Results.json** specify the eight four-color background palettes, eight three-color object palettes, and object rectangles as [left, top, palette]. The first and last pens in background slot seven draw the score. **tools/title_hardware.py** picks an exact background palette per tile and sends only the remaining colors to objects. Both VRAM banks supply patterns. It does not resample the art, change color RAM during scanout, or require a solver. The generated maps and wrist overlays change together in VBlank.

```sh
python3 -B game/tools/build_panels.py
python3 game/tools/build_rom.py build/title-review.gbc
python3 game/tools/check_title.py build/title-review.gbc
```

For small-sprite edits in Aseprite, keep the sheet indexed with color zero transparent and export it as **art/storm/Pickups.png** before rebuilding the tiles. The earlier small-sprites, eddie-runner and eddie-rift-fall sources are kept for reference.

Edit roadside cels in **art/roadside/streets/**. Keep all 144 cels, including any blank exit frames. Export an untrimmed indexed sheet in 12 columns and 12 rows at 960×576 with index zero transparent and the four material inks unchanged. For example, from the checkout root, run the following commands with the Aseprite CLI on your path.

```sh
dir=game/art/roadside/streets
aseprite -b "$dir/tower.aseprite" --sheet "$dir/tower.png" --sheet-columns 12
python3 -B game/tools/build_road.py
```

The road build reads the PNGs and leaves the editable timelines intact. **tools/paint_streets.lua** is the original Aseprite drawing script for this set. To regenerate its starting cels, point its `out` parameter at a new directory. Doing so keeps later hand edits safe. **art/roadside/passes/** and **tools/frontage_art.py** preserve the earlier 65-drawing studies.

## Credits

Unofficial Stranger Things fan game. Eddie Munson, the Upside Down, the demobats, and the Hawkins settings are from the series. The guitar illustration and lettering use Joe’s supplied concert reference and the palette of his V4 masters. The memorial retains Joe’s Eddie-Results-V4 artwork and its refinements. The guide and pause retain the Night Chase controls, type and colors. The opening pairs the supplied portrait with the ceiling gate, Dustin at the door and Eddie facing the approaching flock. The runner, both bat families, cassettes, shadows and lightning were redrawn for the accepted three-lane road.

The GBDK runtime notice is in **credits/GBDK-runtime.txt**.

The earlier portrait is credited in **credits/Portrait.txt**.

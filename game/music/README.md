# Buying Time

The hook climbs D, F, A-flat, drops a semitone to G and leans on E-flat before the low D comes back. The first three hits land on sixteenths 1, 4 and 7. Muted notes fill the spaces in the running version. The opening spreads those same intervals over a clean string. The memorial lets a softer second voice answer them. A record gets a separate climb into a D major finish.

## Arrangement

The title plays 32 bars at about 149 BPM. Each picked stroke cues the existing hand animation. The four film cues follow the shot clocks, including the quiet after Eddie's reply. On the road the tempo climbs from about 144 BPM at tier 1 to 189 at tier 35. It keeps rising to about 200 at tier 50 while the final arrangement loops. The arrangement switches at the next available four-bar boundary. The game never waits for the music.

| Tier reached | Bars available | What changes |
| --- | ---: | --- |
| 1 | 40 | The bent note in the opening call, the low-string answer and a stop |
| 10 | 36 | Sixteenth-note picking, moving bass, displaced accents and fills |
| 22 | 64 | Gallops, twin leads, a solo and a half-time break |
| 35 | 96 | A double-time entrance, high string skips, a breakdown, a solo and a return after roughly two minutes |

A run can move to the next section before playing every bar. The long forms also work if a player loses ground. During a pursuit, a closed hat fills empty offbeats. Each results cue plays once. Retry cuts straight to the first riff.

## Editing

From the repo root, edit the Python source, then run `python3 game/music/build.py` and rebuild the cartridge as described in [the game guide](../README.md). Run `python3 game/tools/check_music.py path/to/build.gbc` to compare both instrument waves, all arranged measures and all shot cues with the linked bytes. Use the title check for the hand and the complete opening. Listen to a run with pickups, turns and pursuit after a change.

- `score.py` holds the parts. Each line in a riff is a bar of 16 steps, grouped by beat. Uppercase roots ring out, lowercase roots mute, `>` accents, `/` slides up, `-` sustains and `.` cuts. An underscore uses a softer bass for the memorial. The lead and harmony columns can bend (`^`), slur (`=`), shake (`~`), echo (`?`), sustain with a wide pulse (`*`) or change note inside one step (`A:G`).
- `voices.py` defines both 32-sample instruments and the kit. The saturated wave combines a low fundamental, its octave and fifth and upper partials. Pulse 2 supplies the high string or melody. Pulse 1 plays a second guitar or a downward drum sweep. The noise channel adds pick attacks, snare, cymbals and rolling toms. Each hit can have a second register change two refreshes later.
- `scenes.py` scores the four shots in refreshes. Switch wave RAM only at a quiet cut with the DAC disabled.
- `build.py` deduplicates bars and emits the order lists, voices, scene tables and 36-byte pairs of register writes. Banks 124–127 currently hold 98 distinct measures. Banks 120–123 belong to the opening and 132 onward includes the rifts.

## Playback

The foreground in bank 4 prepares a sixteenth in the free one of two WRAM buffers. The duration in 1/256 refreshes is `1760 - (pace >> 1) - (pace >> 4)`. Carry the fraction into the next step. On the road the fixed-bank player advances after the skyline scroll reset on scanline 55. It never switches ROM banks in the interrupt. The road retains VBlank for its own transfers.

Actions can borrow a voice without resetting the phrase. The pickup always starts on pulse 1, a simultaneous jump or duck can use pulse 2, and thunder gives way to actions. The bass keeps time underneath. Passing a nonzero best queues D5, F5, A5 and D6 on pulse 2. The notes last 6, 6, 6 and 12 refreshes. The flourish waits for the pickup or action that earned it. An overlapping action can delay the next note.

Pause silences active channels and holds the song position. A record cue still waiting for its first note can play on resume. A partially heard flourish stays silent. A new scene clears the queue.

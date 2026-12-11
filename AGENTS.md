# Eddie's Last Run

A Game Boy Color fan game inspired by Stranger Things, made by Joe DeSapio for his son to play on the ModRetro Chromatic. Eddie races through the Upside Down with demobats closing in. It's a Temple Run-style arcade game: learn it quickly, survive as the pace builds, and try to beat your best run.

## How it plays

- Each run shuffles the first hazard, opening distance, district and junction direction. Give Eddie roughly three seconds to reach the first hazard. The pace rises over 25 tiers and the route continues at top speed.
- Left and Right change lanes or take a marked junction. A or Up jumps. B or Down ducks. Start pauses, resumes, or retries. Select on the pause screen ends the run and records the score. A or Start on the title starts a run. B or Select opens the guide.
- Cassettes award 25 points times the current multiplier. Clean hazard clears and turns build the streak, raising the multiplier every three clears up to ×5. Clipping a hazard brings the bats closer. Rifts and low vines block two adjacent lanes or all three. Hanging vines and incoming bat waves always span all three. A hazard following a cassette trail must block the cassette lane. Standalone trails get open road afterward. When a cassette trail leads to a rift, the third pickup's sound must leave time to jump even at top speed.
- A junction needs a fresh tap toward the marked turn in its final 34 ticks or three-tick grace period. An opposite tap cancels an armed turn, and a fresh correction can still save it.
- The cold boot opens with the guitar-pick dedication, “Built for G by Dad.” It advances after about 2½ seconds. A or Start skips to the title. The results screen doubles as Eddie's memorial. Preserve these beats and persistent high scores.

## Source and quality bar

The editable game is in [`game/`](game/). See [`game/README.md`](game/README.md) for the source layout, build prerequisites, and playtest entry points. Use the indexed art masters rather than editing packed graphics. At native 160×144, Eddie, the cassettes, and the hazards should stay distinct against the storm even at full speed.

When changing gameplay, test the exact ROM from cold boot through results. Cover both dedication skip buttons, turns, partial rifts, third-cassette timing, pause and retry, and score persistence as relevant. Distinguish emulator or USB preview results from native hardware tests. Retain existing third-party notices.

# Eddie's Last Run

A Game Boy Color fan game inspired by Stranger Things, made by Joe DeSapio for his son to play on the ModRetro Chromatic. Eddie races through the Upside Down with demobats closing in. It's a Temple Run-style arcade game: learn it quickly, survive as the pace builds, and try to beat your best run.

## How it plays

- A seeded route varies hazards from the first street. Leave time to see the opening obstacle, and keep cassette trails and junctions readable among the Hawkins landmarks. The run continues even after the last speed tier.
- Left and Right change lanes or take a marked junction. A or Up jumps. B or Down ducks. Start pauses, resumes, or retries. Select on the pause screen ends the run and records the score. B on the title opens the guide.
- Cassettes award 25 points times the current multiplier. Clean hazard clears and turns build the streak, raising the multiplier every three clears up to ×5. Clipping a hazard brings the bats closer. Make it clear whether to change lanes, jump a rift, or duck a bat wave. When a cassette trail leads to a rift, the third pickup's sound must leave time to jump even at top speed.
- The cold boot opens with the guitar-pick dedication, “Built for G by Dad.” It advances after about 2½ seconds; A and Start skip it without starting a run. The results screen doubles as Eddie's memorial. Preserve these beats and persistent high scores.

## Source and quality bar

The editable game is in [`game/`](game/). See [`game/README.md`](game/README.md) for the source layout, build prerequisites, and playtest entry points. Use the indexed art masters rather than editing packed graphics. At native 160×144, Eddie, the cassettes, and the hazards should stay distinct against the storm even at full speed.

When changing gameplay, test the exact ROM from cold boot through results. Cover both dedication skip buttons, turns, partial rifts, third-cassette timing, pause and retry, and score persistence as relevant. Distinguish emulator or USB preview results from native hardware tests. Retain existing third-party notices.

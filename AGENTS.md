# Eddie's Last Run

A Game Boy Color fan game inspired by Stranger Things, made by Joe DeSapio for his son to play on the ModRetro Chromatic. Eddie races through the Upside Down with demobats closing in. It's a Temple Run-style arcade game: learn it quickly, survive as the pace builds, and try to beat your best run.

## How it plays

- Each run shuffles the first hazard, opening distance, district and junction direction. Give Eddie roughly three seconds to reach the first hazard. The pace rises over 35 tiers. Keep the first 25 on the original speed curve, then space out the last ten increases. The run continues at top speed.
- Left and Right change lanes or take a marked junction. A or Up jumps. B or Down ducks. Start pauses, resumes, or retries. Select on the pause screen ends the run and records the score. A or Start on the title starts a run. B or Select opens the guide.
- Cassettes award 25 points times the current multiplier. Collect all three tapes in one line to raise the multiplier by one, up to ×5. Pay the third tape at the previous rate. A missed tape leaves the multiplier alone. A stumble resets it to ×1 and brings the bats closer. Short rifts and low vines block two adjacent lanes or all three. Hanging vines and incoming bat waves span all three. Long rifts remove one or two lanes for 132 road units. Keep at least one lane supported and make the safe route legible before the near edge.
- Keep lines of three. A line paired with a jump or duck must lead through the hazard. The third sound before a short rift must leave time to clear the far lip at every pace. A line along a long rift must stay on solid ground. Allow time to land, finish a turn and cross lanes before the next pickup. Preserve the free side trail by the town sign and periodic recovery streets.
- Show points, tape progress and the current multiplier on one line. Keep instructions in the Run Guide and detailed scoring rules in the booklet. Pause shows a cassette with a wordless label, current score and multiplier, and the two controls. Keep the junction arrow the same yellow from its first appearance until it leaves the screen. Require a fresh tap toward it on every tier, including the first corner. Allow 17 approach ticks and three at or just past the crossing. An early hold only steers. An opposite tap cancels an armed turn and a fresh tap can correct it before commitment. Carry the intended lane through the bend.
- During a successful duck, the hanging vines and incoming wings pass in front of Eddie. Keep the slide visible through the overlap without extending collision protection. A stumble shows 30 ticks of recovery while the original penalty timer runs for 22.
- The cold boot opens with the guitar-pick dedication, “Built for G by Dad.” It advances after about 2½ seconds. A or Start skips to the title. The results screen doubles as Eddie's memorial. Preserve these beats and persistent high scores.

## Source and quality bar

The editable game is in [`game/`](game/). See [`game/README.md`](game/README.md) for the source layout, build prerequisites, and playtest entry points. Use the indexed art masters rather than editing packed graphics. At native 160×144, Eddie, the cassettes, and the hazards should stay distinct against the storm even at full speed.

When changing gameplay, test the exact ROM from cold boot through results. Cover both dedication skip buttons, turns, partial and long rifts, third-cassette timing, pause and retry, and score persistence as relevant. Check the compiled hazard order across bag refills as well as the host rules. Distinguish emulator or USB preview results from native hardware tests. Retain existing third-party notices.

# PaceLine: race your own best hill run

Tasks 302–304 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7795505823). An optional live comparison for the [hill run](../../../Checks/HillRun/README.md) (Anděl → Kesnerka, start + 8 timed lines). The [production timing code](../../../Assets/PragueDrive/HillRun/PaceLine.cs), [check program](Check/) and [player notes](HOOKS.md) use the same challenge coordinator.

```sh
dotnet run -c Release --project unity/Tools/HillRun/PaceLine/Check
```

.NET 8, about 4 s. Exit status 1 if any check fails. No randomness, no wall clock, no files.

## What the player gets

- **Against your best, nothing else.** The reference is always the run HillRun itself keeps as best: highest score, then shorter time. A quicker run with a lower score never becomes the pace. No other car, no ghost in the lane.
- **One line at a time.** Crossing a line shows `LINE n ±x.x s` for 4 s of play. The number is HillRun's own split delta for that line, not a second calculation.
- **Between lines.** `VS BEST ±x.x s`: your clock minus your best run's clock when it first reached the furthest point you have reached. Plus two progress fractions toward the next line (you and your best at the same clock) for two ticks on the existing segment bar.
- **First run, or a run with nothing stored:** nothing is shown.

## How it works

- `Observe(run, seconds, paused)` once per frame after `HillRun.Update`. It reads only HillRun's public state (`State`, `Elapsed`, `NextGate`, `NextGateDistance`, `Splits`, `NewBest`, `BestScore`, `BestTime`, `BestTimes`), so the clock, pause, gate order and void rules are HillRun's.
- While running it records the clock at every 10 m of route station from the start line (308 bins on this course), interpolating within frames. Reversing never rewrites a bin; the furthest station reached is used.
- On `Finished` with `NewBest` the recording becomes the reference and its last bin is set to HillRun's exact finish time. Any other ending (void for any reason, cancel, dismiss, pin change, car switch) throws the recording away.
- **Modes.** `Trace` when the stored trace matches HillRun's current best bit for bit. `Gates` when HillRun has a best but no matching trace (for example a best saved before this feature): it compares exactly at the lines and linearly in between. `None` without a best.
- **Storage.** A separate key (see `HOOKS.md`), so the existing `PragueDrive.HillRun.AndelKesnerka.v1` string and its format are untouched. `PaceLine;1;<course key>;10;<score>;<time>;308;t0,…,t307`, invariant culture, about 3 KB, refused above 32,768 characters or 1,024 bins. The course key is an FNV-1a hash of the gate names and stations, so a changed course never reuses an old trace.
- **Fails closed.** `Import` changes nothing unless: the tag, version, key, bin size and bin count match; score and time equal HillRun's imported best exactly; every value is finite, starts at 0 and never decreases; the last value is the best time; and each stored split time falls between the trace bins around its line (±0.25 s, because HillRun times the crossing where the car meets the line, which can be off the route line).
- **Cost.** No allocation per frame (two preallocated 308-float buffers swapped on a new best). One binary search and a few divisions per frame; no route search of its own.

## Checks (45, all pass on `70f454c`)

Real GT on the real course: the `Checks/HillRun` driver (production `DriveModel`, `Ground.bytes`, parked cars, `StreetTram`, `StreetVehicles`), arming and stepping through the real `DriveChallenges`.

```
careful 60 Hz: 288.11 s, score 1000.0     eager (Route law) 60 Hz: 281.71 s, score 771.4
eager vs careful pace:  split deltas -0.40 -0.71 -0.98 -1.14 -1.36 -2.63 -3.71 -6.40 s; live -6.41…+0.11 s
careful vs eager pace:  split deltas +0.40 +0.71 +0.98 +1.14 +1.36 +2.63 +3.71 +6.40 s; live -0.23…+6.40 s
```

- Two contrasting runs in both orders. Careful first: it becomes the pace, the quicker eager run reads early throughout but scores lower and does not replace it. Eager first: careful reads late, scores higher, replaces it. The careful trace is bit-identical in both orders.
- At all 8 lines the flash equals HillRun's split delta exactly; the live delta on the frame before a line is within 0.114 s (eager) and 0.073 s (careful) of it.
- Careful trace at 30 and 144 Hz within 0.117 s and 0.074 s of 60 Hz at every bin.
- HillRun's stored best string is byte-identical with and without PaceLine. Export → import restores the exact trace (3,030 characters). 18 corrupt or mismatched strings (truncated, other version, other course key, NaN, infinity, decreasing, decimal comma, wrong score or time, splits that disagree, over-long, …) are refused, leave HillRun's best alone and fall back to gate mode. A pace without a HillRun best is refused.
- Moving the pin away mid-run hides the comparison and clears the flash; reselecting keeps the pace.

Kinematic walker along the route line (exact clock):

- Exact tie (same score, same time) and same score but slower keep the pace. 15 m/s is faster but loses score to speeding: pace kept; live delta 600 m in is −10.000 s against an exact −10.000 s. 13 m/s at full score replaces it.
- Progress fractions toward the next line match the exact positions within 0.01.
- 10 s of pause freeze the live delta and the line flash; the flash clears after 4 s of play and the next line replaces it.
- Cancel, restart (only the new attempt is recorded, exact at 300 m), teleport (Discontinuity), a corridor cut past split 4 (SkippedGate): none changes the pace.
- An existing HillRun best string imports unchanged; with no pace stored the gate-only mode is within 1 ms of the straight-line estimate before line 2.
- 13.5 m/s trace at 10/30/144/240 Hz within 0.02 ms of the exact clock at every bin.
- 6,000 running frames of `HillRun.Update` + `Observe`: 0 bytes allocated.

## Limits

- The simulation exercises the live challenge coordinator. The Windows Unity player is still needed to check HUD readability and persistence on a real computer.
- "Clean" means HillRun's best by its own score-first rule, not "zero contacts": a best with a contact is still the reference if nothing scored higher.
- The live delta compares clocks at the same route station. On the frame before a line it can differ from the split delta by up to about 0.1 s, because the line is timed where the car crosses it.
- The 4 s flash and the 10 m bin are design choices.
- Only the outbound course exists, so only it has a pace.

# Queue gaps: low-speed traffic behaviour (tasks 317–319)

An offline replay of the production lane fleet (`StreetTraffic`) against a patched copy, on the real `Lanes.csv`, `Ground.bytes`, `Track.csv` and the Anděl signal plan. The patch is a recipe for the shared runtime (`hooks.diff`). Nothing under `Assets/` is edited by this folder.

| File | What |
| --- | --- |
| `apply_patch.py` | Eight anchored edits to `Assets/PragueDrive/Traffic/StreetTraffic.cs`. `--diff` prints `hooks.diff`, `--check` confirms it is current, `--scratch DIR` writes a renamed copy (`StreetTrafficQueued`) for the replay. |
| `hooks.diff` | The production patch. |
| `Replay/` | .NET 8 console replay. Builds the scratch copy automatically, then runs both fleets through identical scenarios. |
| `results.csv` | Output of the last full replay (column meaning depends on the scenario, see below). |

```sh
python3 -I unity/Tools/Traffic/QueueGaps/apply_patch.py --check
dotnet run -c Release --project unity/Tools/Traffic/QueueGaps/Replay      # about 3 s; --quick for less
```

## What the fleet does today

There are no queues to fix. The eleven lanes are independent: one car per lane, laid out apart by the baker, and no car checks another car. So a jam or an overlap between two traffic cars cannot happen, and the replay confirms none in 600 s with the tram running (0 car–car and 0 car–tram overlaps). No two lanes near Anděl or Ženské domovy come within 12 m of each other; the only close pair in the district is Křížová (4.5 m apart).

What a player can see at low speed is how each car stops and starts. Measured at the 120 Hz traffic tick:

1. **Every pull-away is an instant step to full acceleration.** Speed goes from 0 to 1.85 m/s² in one tick, so jerk is 222 m/s³, on every lane and every model (the van pulls away exactly like the hatchback).
2. **Pull-away has no reaction time.** A car moves on the same tick its blocker clears: 0.000 s after the GT leaves, and on the tick the Anděl southbound lamp turns green (12 of 12 releases in 900 s).
3. **Cars sharing a blocker restart in step.** When the GT stops on the Křížová centre line, both lane cars stop; after it leaves, both move off 0.008 s later, on the same tick.
4. **Every lane-end arrival snaps to rest.** The stopping curve `√(2·Brake·gap)` is followed one tick late, so a car reaches the end of its lane at 0.60–0.85 m/s and stops in one tick (144 one-tick stops in 600 s, largest 0.85 m/s). These cars then wait in view.
5. **Standstill gap behind the GT is 2.14–2.18 m on all five local lanes**, identical for every car.
6. **Not changed by this patch, reported for review:** a walker who steps into the lane 18–33 m ahead of a car at up to 11.6 m/s is closer than the 3.1 m/s² stopping distance. The final body-overlap safeguard then stops the car, closest 0.001 m on Radlická and 0.033 m on Radlická north junction while still moving. No contact was recorded. The scripted walker ignores cars (the game's walker has its own contacts), so cases where the walker walks into a standing car are excluded from that figure.

## The patch (`hooks.diff`)

All edits only delay a start, soften acceleration, or lower a speed target. Braking capability, every overlap test, the walker, GT, tram and junction checks are untouched.

- **Jerk-limited pull-away:** acceleration rises at most 4.5 m/s³ to the existing 1.85 m/s² (about 0.4 s). Braking is not jerk-limited.
- **Seeded reaction time:** a standing car waits 0.45–1.05 s after it is released, from a hash of lane index and restart count. Deterministic, no `System.Random`, no allocation.
- **Varied standstill gap:** each lane adds 0–0.9 m (seeded by lane index) to the existing 2.5 m stop-short distance. Never less than today.
- **Tick-budgeted stopping curve:** the planned-stop target now includes this tick's own travel, the same formula `JunctionDrive.Limit` already uses at the Anděl line. Cars reach a lane end, a stopped GT or a walker at walking pace instead of snapping.

## Results (before / after)

**GT stops 40 m ahead, waits 6 s, leaves** (120 Hz):

| Lane | Standstill gap m | Reaction s | Pull-away jerk m/s³ | 0→5 m/s s | Metres in 10 s |
| --- | --- | --- | --- | --- | --- |
| Radlická | 2.14 / 2.84 | 0.00 / 0.65 | 222 / 4.5 | 2.71 / 3.50 | 79.6 / 70.4 |
| Radlická north junction | 2.17 / 2.29 | 0.00 / 0.83 | 222 / 4.5 | 2.71 / 3.68 | 50.6 / 46.8 |
| Radlická to Anděl | 2.16 / 2.73 | 0.00 / 0.97 | 222 / 4.5 | 2.71 / 3.82 | 71.6 / 60.8 |
| Ostrovského | 2.18 / 3.12 | 0.00 / 0.63 | 222 / 4.5 | 2.71 / 3.48 | 61.4 / 57.2 |
| Kováků | 2.18 / 2.77 | 0.00 / 0.64 | 222 / 4.5 | 2.71 / 3.49 | 54.5 / 48.5 |

At 30, 60 and 144 Hz the Radlická gap is identical (2.841 m) and the reaction time is within one frame of 120 Hz (0.633, 0.650, 0.653 s).

**Walker steps 4 m into the lane, stands 3 s, walks on** (6 offsets per lane): pull-away jerk 222 → 4.5 m/s³ on every lane; clearance while moving unchanged or larger (Radlická to Anděl 1.64 → 2.59 m, Kováků 1.73 → 2.56 m); no extra hard stops; no contact.

**Anděl southbound signal, 900 s:** 12 / 12 stops at red; green→move 0.000 s → mean 0.82 s (0.51–1.07); 0 / 0 conflicting groups live while a car is in the junction; 3,304 m / 3,304 m travelled. Low-speed jerk 10,156 → 2,093 m/s³; the remainder is `JunctionDrive`'s own clamp at the stop line, which this patch does not touch.

**Whole fleet, 600 s at 120 Hz:** travel 45,161 → 44,683 m (−1.1 %); restarts 151 / 150; peak jerk 11,916 → 2,239 m/s³; largest one-tick stop 0.85 → 0.18 m/s; minimum tram clearance 1.48 → 1.58 m; 0 B allocated over 600 steady steps.

**Křížová, GT stopped between both cars:** restart 0.008 s and 0.008 s → 0.533 s and 0.825 s (0.29 s apart).

**GT reverses towards a waiting car** (Radlická, Ostrovského): the waiting car never creeps forward; closest 0.29–0.30 m, set by the scripted GT.

**GT stalled across the Anděl southbound exit for 90 s:** no conflict, car holds 7.53 m away in both, resumes after the GT leaves.

**Pause:** zero and NaN time steps leave every car's pose and speed unchanged.

## Existing checks with the patch applied

`hooks.diff` was applied to a working copy, then reverted:

- `unity/Checks/Traffic`: pass.
- `unity/Checks/SignalCycles`: pass.
- `unity/Checks/Route`: pass. Gold-line minimum projected traffic gap 0.32 m (0.28 m without the patch).

An earlier version that braked for planned stops on a gentler 2 m/s² curve failed the Route check's Kroupova encounter (`nearest traffic after junction` must be under 20 m): it shifted the van's timeline so it was offstage when the GT turned in. That check depends on timing; any later tuning of these constants should rerun it.

## Unknowns

- Nothing ran in Unity. Whether 0.45–1.05 s reaction and 4.5 m/s³ look natural on screen is a design call; both are constants at the top of the patch.
- The reaction time and spacing are seeded per lane index. Reordering `Lanes.csv` changes which car gets which value.
- Hard stops for a walker stepping out too close (finding 6) remain. Softening them would need earlier walker prediction, not a change to the safeguard.
- Throughput figures are from this replay's traffic clock; the GT's own presence changes them in play.

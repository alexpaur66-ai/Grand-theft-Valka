# Queue gaps and low-speed traffic

The eleven surveyed lanes each carry one independent driver. The lane file, lane addresses, start positions and junction occupancy slots are the same. The low-speed change lives in [StreetTraffic.cs](../../../Assets/PragueDrive/Traffic/StreetTraffic.cs) and applies when a car yields to the player, a walker or a tram, reaches the lane end, or waits for the Anděl signal.

## Live behaviour

- Pull-away acceleration rises at up to 4.5 m/s³ toward the existing 1.85 m/s². The 3.1 m/s² service brake and the final contact guard still apply.
- Each lane adds a deterministic 0–0.9 m to the existing 2.5 m stop-short allowance. The sampled gap is still passed through the zebra clearance check.
- The stopping calculation budgets the current tick's travel before braking to the planned stop. The signal's own boundary and swept-exit check still set a separate ceiling.
- A stopped driver waits 0.45–1.05 s after a sustained opening. A new obstruction clears the timer, and a low positive target cannot inch the car forward while it waits. Seeding uses the existing lane index and the driver's restart count. Recovery clears the active timer and keeps the existing obstacle-array reference and offstage visibility rules.

The walker interface is the existing `Step(car, seconds, walker)` call and `WalkingObserver.Ahead/Predict`. This change takes effect after the observer and tram determine a blocked lane sample. It preserves their prediction horizons and collision margins. The [walker rows in the replay](results.csv) record the old and current stationary stop and restart paths on the same scripted inputs.

## Measured on the district

| Check | Baseline | Live |
| --- | ---: | ---: |
| Radlická standstill gap behind the GT | 2.137 m | 2.841 m |
| Radlická time from clear gap to moving | same tick | 0.650 s |
| Five local pull-away jerk peaks | 222 m/s³ | 4.5 m/s³ |
| Two cars released together on Křížová | 0.000 s apart | 0.292 s apart |
| Anděl green-light release, mean of 12 | 0.000 s | 0.818 s |
| Largest one-tick stop over the fleet replay | 0.85 m/s | 0.18 m/s |
| Outbound tram's closest fleet clearance | 1.479 m | 1.583 m |
| Return coach's clearance at a fixture crossing | 1.691 m | 1.870 m |
| Car travel over 600 s | 45,161.2 m | 44,683.1 m |
| Creep across ten short openings | 2.336 m | 0.000 m |

The car held at an identical 2.841 m gap at 12, 30, 60, 120 and 144 Hz. Reaction measurements agreed within one rendered frame plus the fixed traffic tick. No active vehicle pair overlapped in the 600 s replay. The return service ran beyond the replay's 50 m clearance bracket from the existing road lanes. A separate perpendicular fixture uses the return coach's real collision bodies and confirms that the lane car waits for the tail to clear. Steady stepping allocated zero bytes.

The stopped car reopened from a sustained opening in 0.825 s after ten interruptions. A GT reversing toward it left positive clearance without drawing the waiting car forward. Both versions held outside the Anděl box while the exit was blocked for 90 s and later cleared without a conflicting green.

Late walker entries still trigger the final contact guard on Radlická. Closest measured moving clearances are 0.001 m on Radlická and 0.033 m on its north approach, with 4 and 1 hard stops respectively in each version. There were no moving-car contacts in the scripted samples. The script continues its path through standing cars and the replay logs those overlap ticks separately.

Both cars completed the dry and wet gold-line and Kroupova drives without contact or interruption to guidance. Each Kroupova run also needs a traffic encounter within 20 m after the junction. In the wet GT, the normal departure gave a clear detour with no encounter in that range. A second departure after nine seconds produced 2.85 m projected separation on the branch and also passed the full safety checks. The fixed hold only applies to the test when the first trip has no encounter.

## Reproduce

The replay compares the exact queue-only sources with the pre-queue car recovered from [the zero-context patch](hooks.diff). The generator reverses [StepOut](../StepOut/hooks.diff) first so the original queue and walker measurements can be reproduced independently. It uses the current district lanes, ground, both tram tracks and signal schedule. The fixture adds one temporary lane to exercise the return-tram crossing. It does not write scene assets.

```sh
python3 -I unity/Tools/Traffic/QueueGaps/apply_patch.py --check
dotnet run -c Release --project unity/Tools/Traffic/QueueGaps/Replay
dotnet run -c Release --project unity/Checks/Traffic
dotnet run -c Release --project unity/Checks/SignalCycles
dotnet run -c Release --project unity/Checks/Route
dotnet run -c Release --project unity/Checks/Route -- --wet
dotnet run -c Release --project unity/Checks/Route -- --crossover
dotnet run -c Release --project unity/Checks/Route -- --crossover --wet
```

Use `git apply --unidiff-zero unity/Tools/Traffic/QueueGaps/hooks.diff` to apply the study patch on the pre-queue source. `apply_patch.py --write-diff BASELINE_CS` regenerates it from a supplied pre-queue file.

The replay writes `results.csv` beside its executable. The GT-block rows report standstill gap, reaction time, pull-away jerk and distance 10 s after release. The walker rows report moving clearance, pull-away jerk and hard stops. Separate rows show clearance for each tram service. These are headless simulation checks. Unity play and how the acceleration feels on a running display remain unverified.

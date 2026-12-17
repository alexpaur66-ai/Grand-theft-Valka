# Step-out: room for a walker who steps into the road (tasks 344–346)

#261 (QueueGaps) reported that a walker stepping into a lane 18–33 m ahead of a car at up to 11.6 m/s leaves 0.001 m (Radlická) and 0.033 m (Radlická north junction) while the car is still moving. This folder reproduces those cases on the production code, adds a small anticipation rule shared by the lane cars and the tram, and measures both. Nothing under `Assets/` is edited by this folder.

| File | What |
| --- | --- |
| `StepOutYield.cs` | The rule: a static helper with no allocation. `apply_patch.py` appends it to `Geography/WalkingObserver.cs`, so the 15 check projects that already compile that file need no new `Compile` lines and Unity needs no new `.meta`. |
| `apply_patch.py` | Anchored edits to `StreetTraffic.cs`, `StreetTram.cs` and `WalkingObserver.cs`. `--diff` prints `hooks.diff`, `--check` confirms it is current, `--scratch DIR` writes renamed copies for the replay, `--apply ROOT` patches a checkout. |
| `hooks.diff` | The production patch, zero context (`git apply --unidiff-zero hooks.diff`). |
| `Replay/` | .NET 8 console replay: production `StreetTraffic`/`StreetTram` against the patched copies on the real `Lanes.csv`, `Ground.bytes`, `Track.csv` and the Anděl signal plan. |
| `results.csv` | Output of the last full replay, one row per case. |

```sh
python3 -I unity/Tools/Traffic/StepOut/apply_patch.py --check
dotnet run -c Release --project unity/Tools/Traffic/StepOut/Replay          # about 14 s; --quick for fewer offsets
# integrate (from the repository root, on main 9be6478):
git apply --unidiff-zero unity/Tools/Traffic/StepOut/hooks.diff
```

## Why the car came within millimetres

Every lane car uses the same collision box (1.80 × 4.30 m, `StreetTraffic.HalfWidth/HalfLength`) and one braking rate, 3.1 m/s². At 11.6 m/s that needs 21.7 m plus the 2.5 m stop-short. The walker prediction (`WalkingObserver.Predict`) only looks 1.25 s ahead, so a walker 4 m beside the lane at 1.4 m/s is not "in the path" until about 0.5 s after they start. By then the room is gone, and the final overlap safeguard sets the speed to zero in one tick: an instant stop from 4–7 m/s (480–834 m/s² in one tick) with the body 0.005–0.045 m from the walker. No contact is recorded, but the car visibly freezes.

## The rule (`StepOutYield.Limit`)

Per vehicle tick, in the vehicle's own frame (ahead, right):

- **In or entering the path.** The path is the body width plus the walker plus 0.55 m each side. A walker outside it counts as *entering* when their sideways speed would bring them into it before the vehicle arrives plus 1.2 s. The vehicle then follows the ordinary service curve to stop 2.5 m (car) or 2 m (tram) short of them. Only when that curve can no longer be met may it brake harder, up to an emergency rate (car 6 m/s², tram 2.5 m/s²).
- **Standing at the kerb**, within 1.2 m of the path and not moving: approach on the service curve and pass at no more than 4.2 m/s.
- **Restart.** A vehicle that stopped for a walker waits 0.8 s after they have left the path, and holds again if they turn back.
- Beside the body (front already past the walker) it does nothing; the existing overlap safeguard still stops the vehicle on any contact. Braking limits for the GT, tram, signals and junctions are unchanged.

The emergency rates, 0.55 m, 1.2 s, 0.8 s and 4.2 m/s are design values, not sourced measurements. Real cars on dry asphalt can usually brake harder than 6 m/s²; that figure was not checked against a source here.

The rule reads the walker's velocity, which `WalkingObserver` already estimates; the patch only exposes it (`VelocityX/VelocityZ`).

## Results (before / after, 120 Hz unless stated)

Lane cars: five lanes near Anděl and Ženské domovy × six scripts × six offsets (walker centre 18–33 m ahead of the car centre), 180 cases. The car is at its running speed when the script starts (5.4–11.6 m/s). Walk 1.68 m/s and sprint 4.6 m/s are `WalkModel`'s speeds.

| Script | Min clearance while moving, m | Instant stops | Contacts | Mean metres lost per case | Longest restart after walker clears, s |
| --- | --- | --- | --- | --- | --- |
| **Literal #261 case**: appears 4 m out already walking 1.4 m/s, 3 s pause mid-lane | 0.005 / 2.372 | 5 / 0 | 0 / 0 | 45.4 / 50.9 | 0.00 / 0.82 |
| Walks from 8 m out and crosses | 0.003 / 1.874 | 7 / 0 | 0 / 0 | 5.6 / 18.4 | 0.00 / 0.82 |
| Walks out, sprints from the kerb | 0.010 / 1.874 | 7 / 0 | 0 / 0 | 3.4 / 11.1 | 0.02 / 0.52 |
| Walks out, pauses 3 s mid-lane, continues | 0.003 / 1.874 | 7 / 0 | 0 / 0 | 9.3 / 27.7 | 0.00 / 0.82 |
| Walks in to 0.7 m from the lane centre, turns back | 0.003 / 1.874 | 7 / 0 | 0 / 0 | 5.3 / 17.7 | 0.02 / 0.88 |
| Walks to the kerb, waits 4 s, walks away | 1.095 / 1.095 | 0 / 0 | 0 / 0 | 0.5 / 5.7 | – |

"Instant stop" = more than 6.3 m/s² in one frame from above 1 m/s while the walker is present (the safeguard's freeze). After the patch the hardest braking in any car case was 5.2 m/s², and 48 of 152 measured cases briefly used more than 3.2 m/s².

**Possible and impossible.** Classified from the car's speed and the room to the walker's near edge when the script starts: 24 of 180 cases are beyond the 3.1 m/s² service brake, none beyond 6 m/s². Of the 33 instant stops before, 29 happened in cases the service brake could have handled had the walker been anticipated. A driver could have anticipated those: the walker was visible and heading for the road. The literal script is the hardest case: the walker appears already moving 4 m from the lane, with no earlier approach to read.

**Frame rate** (literal case, Radlická, 18 m): 30, 60, 120 and 144 Hz give 2.372, 2.372, 2.372 and 2.373 m, no instant stop, no contact.

**Throughput.** With no walker the fleet's 600 s travel is identical (45,161.2 m both), so the rule is inert off foot. The cost is per encounter: 5–18 m more lost per crossing (the car now stops instead of freezing late, then waits 0.8 s). A walker standing 2.4 m from the Radlická lane for 600 s changed nothing in that run (28,933.4 m both); no car passed the spot.

**Allocation.** 0 B over 600 steady fleet ticks, with and without a walker.

**Tram, outbound service** (7 offsets 25–60 m ahead, at 7.0 m/s when the script starts): minimum clearance while moving 1.069 → 1.804 m, no instant stops, no contacts. The walker waiting at the kerb 25–30 m ahead: 0.20 → 1.91 m. One case is worse: walking to the kerb 35 m ahead, the tram passes at 7.2 m/s with 1.153 → 0.840 m while the walker is still approaching and never enters. That is a timing shift from slightly earlier braking, not a new conflict.

**Return service.** Not scripted. It holds at Anděl until boarded and only moves with the player aboard, when there is no walker, or while repositioning empty (≤ 6 m/s) after the player alights. The patch handles its reverse direction (`direction*pose`), but no replay covers it.

## Existing checks with `hooks.diff` applied

Applied to a scratch checkout of main `9be6478` with `git apply --unidiff-zero` (`git diff --check` clean), then:

- `unity/Checks/Traffic`: pass (17 s).
- `unity/Checks/SignalCycles`: 158 pass, 0 fail.
- `unity/Checks/Tram`: pass.
- `unity/Checks/FootTraffic`: pass.
- `unity/Checks/Walking`: pass.
- `unity/Checks/Route`: pass. Gold-line minimum projected traffic gap 0.28 m and tram gap 5.46 m, as before.

## With #261 (queue comfort)

`hooks.diff` applies to main, not on top of #261's `hooks.diff`: both rewrite the `float target = …` and `float next = …` lines of `StreetTraffic.Advance`. To combine them, insert this patch's `decel`/`StepOutYield` block right after #261's `target` statement, and use `decel` in place of `Brake` in #261's `next` line. The rule only lowers `target` and raises the allowed braking, so it does not interact with #261's reaction time or jerk limit except that a car released by a walker waits the longer of the two.

## Limits

- Nothing ran in Unity. Whether a 0.8 s wait and passing at 4.2 m/s look natural is a design call (constants in `StepOutYield.cs`).
- Walker scripts are straight perpendicular crossings in the lane's frame. Diagonal paths, groups and crowd pedestrians are not covered. Lane cars and trams yield only to the player's walker; the crowd is not part of `StreetTraffic`.
- The vehicle body is the shared 1.80 × 4.30 m box for every model; mirrors are not in it.
- The walker velocity is the observer's frame estimate (120 Hz walker tick). A walker standing still but about to move is only treated as "at the kerb".

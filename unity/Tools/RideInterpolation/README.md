# Ride interpolation (tasks 197–199, 245–247)

High-refresh presentation for both player vehicles, the Vltava GT and the crossover. `DriveModel` advances in whole 240 Hz ticks and the view draws the latest tick, so at most refresh rates each frame holds a varying number of ticks and the drawn car judders (`Checks/StreetFeel`, #195 and its revision #200). `RidePresentation` draws the car one tick (4.17 ms) behind the wall clock, interpolated between two simulated ticks. It reads the model and never writes to it. The simulation, its tick rate and contacts stay as they are.

Run from a checkout of main, or of main with this folder merged (the hooks and the traced copy target main `bff5178`):

```sh
dotnet run -c Release --project unity/Tools/RideInterpolation   # about 15 s, exits 1 on failure
python3 unity/Tools/RideInterpolation/make_traced.py --check    # traced model copy is current
python3 unity/Tools/RideInterpolation/make_hooks.py --check     # hooks.diff current and git-applies cleanly
```

## Files

- `RidePresentation.cs`: the proposal. `RidePose` (plain struct: position, yaw, heave, pitch, roll, steering, four hub heights, wheel spins and which body it belongs to) and `RidePresentation` (`Snap`, `Advance`, `Pose`, `GuardSnaps`). Pure C#, no UnityEngine, no allocation per frame. Intended home: `Assets/PragueDrive/Simulation/RidePresentation.cs` with a new `.meta`.
- `make_hooks.py` → `hooks.diff`: the call-site changes, held as exact text replacements and written out as a diff by the script. `--check` fails if the diff is stale, if `git apply --check` rejects it, if any line ends in whitespace (blank context lines are written empty, which `git apply` accepts), if `GtView.Place`, `GtCabin.Aim(RidePose)` or `DriveCamera.Follow` still read body, wheel or steering geometry from the model, or if a pose-restoring call lacks a `Presentation.Snap`.
- `make_traced.py` → `Traced/TracedModel.g.cs`: a test-only copy of `DriveModel.cs`, `DriveRide.cs` and `DriveContacts.cs` with a callback after every tick and read access to the tick accumulator. The check steps it beside the real model with the same inputs and requires identical poses on every frame, so its per-tick trace is the ground truth.
- `Program.cs`, `RideInterpolation.csproj`: the check. It reuses `Checks/StreetFeel/Feel.cs`, `RouteDriver.cs` and `Cars.cs` read-only (same resampling, jolt rule and driver) and leaves #200's harness unchanged.
- `results.txt`: output of the run below.

## Hooks (22 replacements in 5 files)

- `PragueGame`: one `RidePresentation` for whichever body is active. `Advance(Car, dt)` right after `Car.Step`. `Snap` after `Car.Reset` (start, recovery, district edge), after a successful `walk.TryExit(Car)` (it calls `Park`, which resets heave, pitch, roll and tyre contacts; this is the review finding on this PR), after `Car.TrySwitchVehicle()` (F5: new body, wheelbase and parked ride) and on re-entry. Every `gt.Place` and `rig.Follow` gets the pose.
- `GtView.Place`: shell, doors (`PlaceDoors` uses the shell offset and lean), cockpit and both mirrors (children of the shell), wheels, calipers and the contact patch from the pose. Hub spacing still comes from `car.Side`/`car.End`, which is safe because the pose snaps whenever the body changes. Lamps read the model.
- `GtCabin.Aim(in RidePose)`: the seat camera uses the same pose as the shell and cockpit, with each body's eye and pitch. The old `Aim(DriveModel)` remains as a wrapper.
- `CabinReadings` and `GtCabin.Place` take the presented steering angle, so the GT rim and gloves and the crossover rim turn with the drawn front wheels. Speed, revs, gear and lamps still read the model.
- `DriveCamera.Follow`: position and attitude from the pose; speed, vehicle and zoom from the model. `Snap` and `Cycle` read the model as today; at those moments the two agree.

## How it works

`Advance(car, dt)` mirrors `DriveModel.Step`'s accumulator exactly (same 250 ms clamp, same `+ .001` rounding), so it knows how many ticks ran and the fraction of a tick left over. It keeps two poses one tick apart and draws `Lerp(previous, latest, fraction)`. With one tick in a frame the previous pose is exact. With several, it is taken on the chord of the frame; wheel spin restores whole turns from the speed and the active body's wheel radius first, so a stall cannot spin a wheel backwards. Angles take the shorter way round. Contact frames (`TouchedObstacle`) and restored poses draw the resolved pose unblended, so an impact is never softened. Paused frames do not call it, so the pose holds.

Guard: if a ticked frame finds a different body than the last pose, or a step longer than 0.25 m per tick plus 5 cm (well beyond the 24.5 m/s drive limit), it draws the model unblended and counts `GuardSnaps`. A missed `Snap` after a teleport or switch therefore costs one frame without interpolation, never a streak across the district. In all route drives below `GuardSnaps` stays 0.

## Results (main `bff5178`, .NET 8, dry)

Gold line outbound at the 49 km/h cap, measured on the 60 Hz display clock that #200 keeps for display comparisons. "Today" reproduces the StreetFeel frame-clock column (latest tick drawn). Both bodies, 30–240 Hz including fractional rates.

| rate | GT jolts today → presented | crossover jolts today → presented | worst error vs ideal, GT / crossover |
|---|---|---|---|
| 30 Hz | 0 → 0 | 0 → 0 | 0.37 mm 0.37° / 0.35 mm 0.36° |
| 59.94 Hz | 38 → 0 | 40 → 1 | 0.15 mm 0.19° / 0.19 mm 0.04° |
| 60 Hz | 0 → 0 | 1 → 1 | 0.21 mm 0.20° / 0.21 mm 0.19° |
| 75 Hz | 131 → 0 | 141 → 1 | 0.21 mm 0.20° / 0.18 mm 0.19° |
| 90 Hz | 151 → 0 | 149 → 1 | 0.17 mm 0.14° / 0.16 mm 0.14° |
| 119.88 Hz | 38 → 0 | 39 → 1 | 0.12 mm 0.07° / 0.13 mm 0.02° |
| 120 Hz | 0 → 0 | 1 → 1 | 0.13 mm 0.08° / 0.13 mm 0.07° |
| 143.856 Hz | 112 → 0 | 118 → 1 | 0.12 mm 0.06° / 0.12 mm 0.06° |
| 144 Hz | 88 → 0 | 96 → 1 | 0.12 mm 0.06° / 0.13 mm 0.06° |
| 165 Hz | 121 → 0 | 116 → 1 | 0.12 mm 0.04° / 0.12 mm 0.04° |
| 200 Hz | 111 → 0 | 105 → 1 | 0.12 mm 0.04° / 0.12 mm 0.05° |
| 240 Hz | 0 → 0 | 1 → 1 | 0 / 0 |

From 59.94 Hz up, the crossover's single remaining jolt also appears on the 240 Hz tick clock at the same rate, so it is an event in that body's simulated ride on this route, not frame judder. The check requires presented jolts ≤ tick-clock jolts and a peak below max(4 m/s², 1.25 × tick clock). Where on the route it happens was not investigated here. Peaks and latency per rate are in `results.txt`.

Latency: the presented car is always exactly one tick, 4.17 ms, behind the wall clock; today it is 0–1 tick behind, varying frame to frame, which is the judder. Added mean latency is 0.5–1 tick (2.1–4.2 ms), one full tick at 30/60/120/240 Hz.

Other checks, all passing, for both bodies where it applies:

- **Switching** (F5 at a stop, GT → crossover and back): the first frame equals the model exactly, with the new body flag; the next 3 s stay within 0.07 mm and 0.01° of the ideal; no guard snaps.
- **Missed Snap guard**: a switch without `Snap` and a 140 m teleport without `Snap` are each drawn exactly on the next ticked frame.
- **Exit while settling** (review finding): braking from 40 km/h to a stop and getting out, `Park` resets the ride. Without the new `Snap` the parked car would stay drawn 1.73° pitched (crossover also 3.7 mm high) for the whole walk; with it the pose is exact.
- **Steering**: in a 144 Hz slalom a rim driven from the model would differ from the drawn front wheels by up to 30.6° (GT) and 31.7° (crossover) of rim angle; the hooks feed the rim the presented angle. Presented error 0.09 mm, 0.10°.
- **Irregular frames** (seeded 3–45 ms frames, zero-length frames, 0.4 s stalls; 30 Hz clock): 59 jolts drawing the latest tick, 4 presented (at the stalls); 1.12 mm, 0.21° from the ideal; never drawn backwards. A second run of the same frame sequence gives a bit-identical pose hash, and two full runs print identical output apart from the timing line.
- **Physics unchanged**: the 144 Hz drive with and without the presentation ends with identical position, yaw and speed and the same impact count; the traced copy matches the model on every frame of every run, including switches and parks.
- **Recovery, pause, rest**: a reset draws the new pose that frame; 200 paused frames leave the pose bit-identical and the first resumed frame moves one frame of travel; no drift over 2 s parked.
- **Reverse, wrapping, impacts** (both bodies): reverse within 0.10 mm, 0.04°; ±180° yaw and 360° spin wrap correctly; every contact frame (467 GT, 440 crossover) is drawn unblended and never past the resolved pose.
- **Cost**: about 150–220 ns per `Advance` on this container's .NET 8 (not Unity Mono or IL2CPP), 0 bytes allocated over 2,000,000 calls.

## Not tested

- Unity editor or player, real GPU frame pacing, and `hooks.diff` compiling in Unity. `git apply --check` passes on main `bff5178`. All numbers come from the .NET model and a controlled clock.
- Doors, cockpit and mirror alignment are covered only by the static rule in `make_hooks.py --check` (they are children of the placed shell), not by a render.
- Camera changes and the crossover hood view were not exercised in Unity.
- `Replay`, `HillRun` and `Parking` checks drive the model directly and are unaffected; the in-game replay view, if it draws a car, is not hooked here.
- Moving traffic, tram and residents; wet runs.

# Ride interpolation (tasks 197–199)

High-refresh presentation for the Vltava GT. `DriveModel` advances in whole 240 Hz ticks and the view draws the latest tick, so at 75, 90, 144 and 165 Hz each frame holds one, two or three ticks and the drawn car judders (`Checks/StreetFeel`, #195 and its revision #200). `RidePresentation` draws the car one tick (4.17 ms) behind the wall clock, interpolated between two simulated ticks. It reads the model and never writes to it.

```sh
dotnet run -c Release --project unity/Tools/RideInterpolation   # about 6 s, exits 1 on failure
python3 unity/Tools/RideInterpolation/make_traced.py --check   # traced copy is current
```

## Files

- `RidePresentation.cs`: the proposal. `RidePose` (plain struct: position, yaw, heave, pitch, roll, steering, four hub heights and wheel spins) and `RidePresentation` (`Snap`, `Advance`, `Pose`). Pure C#, no UnityEngine, no allocation per frame. Intended home: `Assets/PragueDrive/Simulation/RidePresentation.cs` with a new `.meta`.
- `hooks.diff`: exact call-site changes, applies to main `9846207` with `git apply`. `PragueGame` advances the presentation right after `Car.Step` with the same `dt` and snaps it after `Car.Reset` and when re-entering a GT that `WalkModel` parked. `GtView.Place`, `DriveCamera.Follow` and `GtCabin.Aim` take the pose for geometry; lamps, gear, speed and the cabin instruments still read `DriveModel`. Not compiled here: no Unity was available.
- `make_traced.py` → `Traced/TracedModel.g.cs`: a test-only copy of `DriveModel.cs`, `DriveRide.cs` and `DriveContacts.cs` with a callback after every tick and read access to the tick accumulator. The check steps it beside the real model with the same inputs and requires identical poses on every frame, so its per-tick trace is the ground truth.
- `Program.cs`, `RideInterpolation.csproj`: the check. It reuses `Checks/StreetFeel/Feel.cs`, `RouteDriver.cs` and `Cars.cs` read-only (same resampling, jolt rule and driver), and leaves #200's harness unchanged.
- `results.txt`: output of the run below.

## How it works

`Advance(car, dt)` mirrors `DriveModel.Step`'s accumulator exactly (same 250 ms clamp, same `+ .001` rounding), so it knows how many ticks ran and the fraction of a tick left over. It keeps two poses one tick apart and draws `Lerp(previous, latest, fraction)`. With one tick in a frame the previous pose is exact. With several, it is taken on the chord of the frame; wheel spin restores whole turns from the speed first, so a stall cannot spin a wheel backwards. Angles take the shorter way round. Contact frames (`TouchedObstacle`) and restored poses draw the resolved pose unblended, so an impact is never softened. Paused frames do not call it, so the pose holds.

## Results (main `9846207`, .NET 8, dry)

Gold line outbound at the 49 km/h cap, measured on the 60 Hz display clock that #200 keeps for display comparisons. "Latest tick" reproduces the StreetFeel frame-clock column.

| rate | latest tick (today) | presented | tick clock | error vs ideal | mean lag behind wall clock |
|---|---|---|---|---|---|
| 60 Hz | 2.4 m/s², 0 jolts | 2.3 m/s², 0 | 2.4, 0 | 0.21 mm, 0.20° | 0 → 1 tick |
| 75 Hz | 14.4, 131 | 2.5, 0 | 2.6, 0 | 0.21 mm, 0.20° | 0.40 → 1 |
| 90 Hz | 19.1, 151 | 2.7, 0 | 2.6, 0 | 0.17 mm, 0.14° | 0.33 → 1 |
| 120 Hz | 2.5, 0 | 2.5, 0 | 2.4, 0 | 0.13 mm, 0.08° | 0 → 1 |
| 144 Hz | 11.7, 88 | 2.3, 0 | 2.4, 0 | 0.12 mm, 0.06° | 0.33 → 1 |
| 165 Hz | 9.9, 121 | 2.5, 0 | 2.4, 0 | 0.12 mm, 0.04° | 0.50 → 1 |

"Error vs ideal" is the largest difference from the exact pose one tick behind (position; worst angle among yaw, pitch, roll, steering and wheel spin). It is non-zero only where a frame holds several ticks. Latency: the presented car is always exactly one tick, 4.17 ms, behind the wall clock; today it is 0–1 tick behind, varying frame to frame, which is the judder. Added mean latency is 0.5–1 tick (2.1–4.2 ms).

Other checks, all passing:

- **Irregular frames** (seeded 3–45 ms frames, zero-length frames, 0.4 s stalls; 30 Hz clock): 59 jolts drawing the latest tick, 4 presented (at the stalls); 1.12 mm, 0.21° from the ideal; never drawn backwards along the route. A second run of the same frame sequence gives a bit-identical pose hash (replay determinism).
- **Physics unchanged**: the 144 Hz drive with and without the presentation ends with identical position, yaw and speed and the same impact count; the traced copy matches the model on every frame of every run.
- **Recovery**: a reset mid-drive draws the new pose exactly on that frame; the next frame moves 0 mm (car at rest).
- **Pause**: 200 zero-second frames leave the pose bit-identical; the first resumed frame moves 67.6 mm at 35 km/h (one 144 Hz frame of travel is 67.5 mm).
- **Reverse** at 144 Hz with full lock: 0.10 mm, 0.04° from the ideal.
- **Angle wrapping**: 179° → −179° midpoint is 180°, spin 355° → 5° midpoint is 0°; a full-lock circle at 165 Hz crosses ±180° with 0.02° error.
- **Impacts**: driving into a wall, all 467 contact frames draw the resolved pose unblended and no frame draws the car past it.
- **Rest**: no drift over 2 s parked.
- **Cost**: about 150–210 ns per `Advance` on this container's .NET 8 (not Unity Mono or IL2CPP), 0 bytes allocated over 2,000,000 calls.

## Not tested

- Unity editor or player, real GPU frame pacing, and `hooks.diff` compiling. All numbers come from the .NET model and a controlled clock.
- Camera change: the pose does not depend on the camera, and the hooks leave `DriveCamera.Snap`/`Cycle` reading the model as today (at rest or on a cut the two agree within a tick). Not exercised in Unity.
- `Replay`, `HillRun` and `Parking` checks drive the model directly and are unaffected; the in-game replay view, if it draws a GT, is not hooked here.
- Moving traffic, tram and residents; wet runs.

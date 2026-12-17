# Saloon dynamics (tasks 392–394)

A third, explicit drive profile for the city saloon: a modest four-speed rear-drive family car with lower grip, more body roll and its own engine braking. It plugs into the game's real `DriveModel` through a small anchored installer. GT and crossover behaviour is unchanged, shown by identical traces.

Wheel geometry comes from the pinned CitySaloon road model, PR #280 head `d56b3c5` (`unity/Tools/MotorPool/CitySaloon/README.md`): hubs at (±0.68, 0.285, ±1.21) m, tyre radius 0.285 m, bump travel 0.075 m. **Every other number in `DriveModel.Saloon.cs` is a design value chosen for feel, not a measurement of a real car.**

## Files

| File | What |
| --- | --- |
| `DriveModel.Saloon.cs` | New partial class for `Simulation/`: `VehicleBody { Gt, Crossover, Saloon }`, the saloon constants, `TrySwitchVehicle(VehicleBody)`, gear pull, rear-axle traction cap, engine braking. |
| `install.py` | Anchored installer: 20 single-line anchors, 15 in `DriveModel.cs` and 5 in `DriveRide.cs`, each must match exactly once on `a845ffa` or nothing is written; refuses CRLF and a second install; dry run by default. |
| `Check/` | .NET 8 console project that compiles the game's `Simulation/*.cs` (no Unity stubs), like `unity/Checks/Driving`. |
| `run_checks.py` | Builds main unpatched and a patched scratch copy, compares 18 GT/crossover traces, runs 12 saloon checks, `--write` refreshes `report.json`. |
| `test_install.py` | Offline installer tests, no .NET. |
| `AUDIT.md` | Every two-car assumption in `unity/Assets` by domain, with file:line. |

## Run

From the repository root, with the .NET 8 SDK on `PATH`:

```sh
python3 -m unittest discover -s unity/Tools/PlayerSaloon/Dynamics -p 'test_*.py'
python3 unity/Tools/PlayerSaloon/Dynamics/run_checks.py            # add --write to refresh report.json
```

Apply to the game (not done in this PR):

```sh
python3 unity/Tools/PlayerSaloon/Dynamics/install.py               # dry run, prints the 3 files
python3 unity/Tools/PlayerSaloon/Dynamics/install.py --write
python3 unity/Tools/metadata.py                                    # creates DriveModel.Saloon.cs.meta
```

After installing, `unity/Checks/Driving` still passes 22/22 (run on a scratch copy).

## Profile (design values)

| | GT | Crossover | Saloon |
| --- | ---: | ---: | ---: |
| Half wheelbase / half track / tyre (m) | 1.24 / .766 / .309 | 1.186 / .713 / .324 | 1.21 / .68 / .285 (#280) |
| Full-throttle pull (m/s²) | 5.79 | 5.1 | 4.3 / 3.9 / 3.5 / 3.15 by gear |
| Upshift speeds (m/s) | 8.5 / 14.4 / 19.5 | same | 6.4 / 11.1 / 15.6 |
| Friction brake per unit grip (m/s²) | 9.6 | 9.6 | 8.4 |
| Lift-off engine braking at 3000 rpm (m/s², gears 1–4) | none | none | 1.15 / .72 / .46 / .32, scaled by rpm; off while braking, shifting or reversing; fades out between 2 and 0.5 m/s |
| Tyre stiffness front/rear, lateral caps | 90/94, 5.65/6.1 | same | 80/82, 5.0/5.35 |
| Yaw inertia term | 1.65 | 1.65 | 1.85 |
| Roll gain, cap, spring, damping | .005, .048, 225, 20 | same | .0085, .078, 150, 15 |
| Rigid bump stop (m) | .058 | rubber stops | .075 (#280 travel) |
| Rear-drive traction cap | — | — | 9.81 × grip × rear share; share .47 + .227 × (grade + accel/g), clamped .3–.7 |

The rear share and transfer factor assume a 0.55 m centre of gravity over the 2.42 m wheelbase (0.55 / 2.42 = 0.227). Both are assumptions.

## Measured in the check run (`report.json`, controlled clock)

- **GT and crossover unchanged:** 18 traces (3 scenarios × 30/60/144 Hz × 2 bodies, 17 values per frame: pose, speed, rpm, gear, steer, pitch, roll, heave, slip, impact, throttle, wheel spin, steer and height) hash identically, unpatched vs patched. Negative control: changing one GT literal (rear stiffness 94 → 94.01) in the patched copy changed all 18 hashes.
- 0–50 km/h: GT 3.18 s, crossover 3.70 s, saloon 5.25 s. Speed after 40 s full throttle: 85.3 / 82.7 / 70.8 km/h. Gears 1-2-3-4.
- Lift-off from 50 km/h over 2 s: 1.04 / 1.06 / 1.45 m/s².
- Peak roll in the same 40 km/h turn: 2.72° / 2.70° / 4.31°.
- Full-lock lateral acceleration from 55 km/h: 10.61 / 10.53 / 9.16 m/s².
- Stop from 50 km/h, dry / wet: saloon 10.35 / 11.44 m, GT 9.17 / 10.16 m. The wet stop stays straight (|x| and |yaw| < 0.001).
- Hill starts on cobbles from rest, 5 s full throttle, dry and wet: 29.9 m at 9.52 %, 24.6 m at 15.4 %, 23.9 m at 16.2 %, 22.3 m at 18 %; rollback at most 0.6 mm. Grades: 9.52 % fitted route maximum (`unity/Tools/Smichov/data/ELEVATION.md`), 15.4 % lidar steepest (`unity/Tools/TerrainEvidence/README.md`), 16.2 % measured axle grade (`unity/Tools/Smichov/DriveLinks/README.md`), 18 % map threshold (`unity/Tools/Smichov/Grading.md`). Not the real Na Konvářce road surface; a planar ramp.
- Front-wheel steering only; at 0.5 s right lock the wheels sit at 30.0° / 40.5° (Ackermann), rears 0°.
- Park/reverse: held brake engages reverse after 0.34 s, as for the other cars; −5.67 m/s after 3 s; handbrake holds on 9.52 %.
- Recovery: a 0.6 s handbrake turn at 45 km/h rotates 26.8° and settles; `Reset` keeps the saloon body and rests.
- Car swap at rest on a 12 % × 8 % slope through GT → saloon → crossover → saloon → GT → saloon keeps pose, weather and pitch; refused while moving; legacy F5 toggle from the saloon gives the GT.
- Saloon end pose at 30, 60 and 144 Hz: identical (spread 0 m).

## Integration seam

- `install.py` touches only `Simulation/DriveModel.cs` and `DriveRide.cs` and adds `DriveModel.Saloon.cs`. No input, menu, view or sound change.
- The game still swaps GT ↔ crossover with F5. To drive the saloon a caller needs `Car.TrySwitchVehicle(VehicleBody.Saloon)` plus a view, cabin and sound for it (386–391, 395–397). `AUDIT.md` lists every place that still reads the bool.

## Not verified

- Unity editor or player: not run. The checks compile the same C# files under .NET 8 (`LangVersion 9.0`), not inside Unity.
- The traction cap did not bind on asphalt or cobbles in these runs (dry and wet hill starts are identical); it can bind on grass or gravel. Wet grip loss only starts above 2 m/s.
- The feel numbers have not been driven by a person.

# Hill run: an optional, smooth point-to-point drive

Tasks 167–169 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791220385). A pure C# model in [`Assets/PragueDrive/HillRun/HillRun.cs`](../../Assets/PragueDrive/HillRun/HillRun.cs) and this standalone check. See the [driver controls](../../README.md#try-the-gt-challenges) and [HUD](../../Assets/PragueDrive/Runtime/DrivePanel.Challenges.cs).

```sh
dotnet run -c Release --project unity/Checks/HillRun
```

.NET 8, about four seconds. Exit status 1 if any check fails. No randomness or wall clock. The regular CI list includes this suite.

## Course (167)

Anděl → Kesnerka, 3,069.9 m along `Resources/Smichov/Route.csv`, start line + 7 splits + finish line. Stations come from [`Tools/RouteLandmarks/index.csv`](../../Tools/RouteLandmarks/index.csv): GTFS stop positions (Dec 2016 extract, CC0) and OSM junction nodes (ODbL). Junction lines are placed 12 m past the node so they are square to the street, not the corner. Stop lines sit at the stop's nearest route station; these are nominal service positions, not platform edges.

| # | Line | Route s (m) | Source |
| --- | --- | ---: | --- |
| 0 | Anděl (start) | 90.0 | GTFS U1040Z2, nearest s 83.6 |
| 1 | Radlická (from Plzeňská) | 227.3 | OSM node 1249876215 + 12 m |
| 2 | Křížová (from Radlická) | 1283.3 | OSM node 21600009 + 12 m |
| 3 | Správa sociálního zabezpečení | 1625.0 | GTFS U817Z2 |
| 4 | Na Konvářce (from Křížová) | 2080.2 | OSM node 31794899 + 12 m |
| 5 | Pod Konvářkou | 2129.1 | GTFS U562Z1 |
| 6 | Pod Děvínem (from Na Konvářce) | 2439.2 | OSM node 26730724 + 12 m |
| 7 | Konvářka | 2543.1 | GTFS U282Z1 |
| 8 | Kesnerka (finish) | 3159.9 | GTFS U252Z1 |

Each line is 24 m long (±12 m), square to the route tangent over ±3 m. The corridor is 14 m either side of the route line. The route's last 39 m to the K Závěrce junction are outside the course.

## Rules (168)

- **Opt-in.** `Arm(sample)` only from a stopped GT (|speed| ≤ 0.3 m/s), driver aboard, on the route 1–60 m before the start line and inside the corridor. Otherwise it returns `Moving`, `NotInCar`, `NotAtStart` or `AlreadyRunning`. Unarmed driving is never timed.
- **Approach.** While armed, reversing, rolling back over the line and stopping are all allowed. The first forward crossing starts the clock at the interpolated crossing moment. Getting out, a flagged reset or driving 120 m from the start line disarms silently.
- **Clock.** Scaled frame deltas, capped at 0.25 s per frame like `DriveModel.Step`. `Paused` or a non-positive delta adds nothing. Line crossings are interpolated within the frame, accumulated in double precision.
- **Void.** `LeftCar` (InCar false), `Jump` (caller's `Airborne`; the GT has no airborne state today, so this is reserved), `Discontinuity` (caller's `Teleported` after reset, rollback, recovery or respawn, or movement more than (speed + 1 m/s) × dt + 2.5 m in a frame), `LeftCourse` (over 14 m off the route line), `WrongWay` (crossing the last line backwards, or 30 m back from the furthest station), `SkippedGate` (crossing any later line before the next one), `Cancelled`.
- **Score.** Starts at 1000, never rewards time. Contacts −100 per onset (`Impact` above 0.02). Over 50 km/h, the general Czech built-up area limit: −(15 + km/h over) per second. Pavement (sidewalk weight above 0.5): −30 per second. Harsh driving, from accelerations derived from real deltas and smoothed over 0.25 s (frame-rate independent): lateral above 4 m/s², braking above 4.5 m/s², acceleration above 3.5 m/s², −40 × (1 + relative overshoot) per second. These thresholds are design assumptions, not measured comfort data.
- **Best.** Highest score, ties broken by the shorter time. Splits carry time and score deltas against the stored best. `ExportBest()` / `ImportBest()` give an invariant-culture string for `PlayerPrefs`; a string for a different number of lines is rejected.

## HUD state

`State` (Idle, Armed, Running, Finished, Void), `VoidReason`, `NextGate`, `NextGateName`, `NextGateDistance` (route metres), `Elapsed`, `Score`, `Contacts`, `SpeedingSeconds`, `HarshSeconds` with lateral/braking/acceleration parts, `PavementSeconds`, `PeakKph`, `LongitudinalAccel`, `LateralAccel`, `Splits` (gate, time, score, delta time, delta score; NaN deltas without a best), `BestScore`, `BestTime`, `NewBest`.

## Integration

[DriveChallenges](../../Assets/PragueDrive/Runtime/DriveChallenges.cs) selects the course by the map pin. [PragueGame](../../Assets/PragueDrive/Runtime/PragueGame.Challenges.cs) arms it on Enter or controller A and records a local best on desktop. A suspended game freezes the attempt. Travelling, restoring a safe pose or leaving the car invalidates an active run. Changing a pin ends the current challenge and preserves the best.

The start and finish interpolate the gate crossing within a frame. Continuous penalties cover only the interval on the course. An impact reported at the end of a frame after the finish is excluded. The check also exercises a reset during a paused or zero-duration frame.

## What the check runs (169)

- **Real GT.** Production `DriveModel`, `DistrictGround` with the baked `Ground.bytes`, parked cars, `StreetTram` and `StreetVehicles` traffic, as `Checks/Route` uses them. The GT starts at rest 40 m before Anděl, is armed, then driven with `Checks/Route`'s pure-pursuit steering, parked-car offsets and corner speed law, with the asked-for acceleration capped at 2.5 m/s². 30, 60 and 144 Hz, dry and `Wetness = 1`. The same route with Route's uncapped speed law runs once at 60 Hz for comparison.
- **Kinematic walker.** A point moved along the route line at a set speed, in double precision, reporting its own heading. It checks each arm refusal, unarmed driving, exact time at 10/30/60/144 Hz, approach reversing, pause, zero-length frames, a 20 m mid-course reverse, each void reason, a 13 m-wide cut past split 4 that crosses split 5, contact counting, pavement, speeding, lateral and braking penalties, best/deltas, export/import, dismiss and cancel.

## Result on `d19000e`

```
GT  30 Hz dry: Finished in 288.19 s, score 1000.0, contacts 0, harsh 0.00 s, speeding 0.00 s, peak 49.0 km/h
GT  60 Hz dry: Finished in 288.11 s, score 1000.0
GT 144 Hz dry: Finished in 288.04 s, score 1000.0
GT 30/60/144 Hz wet: identical to dry
      splits 15.2 96.7 126.9 163.6 168.8 207.7 218.4 288.2   (60 Hz)
GT  60 Hz dry Route law: Finished in 281.71 s, score 771.4, harsh acceleration 5.08 s
Kinematic 12 m/s: 255.8250 s at 10, 30, 60 and 144 Hz (exact 255.8250 s)
68 km/h kinematic run: 161.6 s, score 0
59 PASS, 0 FAIL
```

## Limits

- No Unity editor or player ran. The HUD, input, persistence and reset flagging are the integrator's.
- Wet runs match dry exactly: `Wetness` only lowers available grip, and this careful driver never reaches the grip limit. It shows the course is drivable in rain, not that rain changes the score.
- Accelerations are inferred from the pose and speed the game exposes, not from tyre forces. The 0.25 s filter and the limits are first guesses for playtesting.
- Only the outbound direction. A Kesnerka → Anděl run would need its own line set.
- No walking test with the real `WalkModel`: leaving the car is fed as `InCar = false`.

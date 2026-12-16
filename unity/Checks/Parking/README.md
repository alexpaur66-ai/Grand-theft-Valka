# Keyboard parking with the GT

Task 33 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7760244193). Reverse parallel parking into two kerb spaces, one on Radlická near the Anděl end and one on the Pod Děvínem hill, using only inputs a keyboard can give, then a legal exit through a door.

```sh
dotnet run -c Release --project unity/Checks/Parking
```

.NET 8, about three seconds. Exit status 1 if any run fails. Output is identical between runs (no randomness, no wall clock). Set `PARK_TRACE=1` to print the pose after each leg.

## What runs

The check compiles the production `DriveModel`, `WalkModel`, `DistrictGround`, `FreeDriveMap`, `StreetTram` and `StreetTraffic` sources unchanged, with the baked `Ground.bytes`, `Route.csv`, `Track.csv` and `Lanes.csv`, as `RecoveryStress` does. Each frame steps traffic first, then calls `DriveModel.Step(dt, W, S, D−A, Space, manoeuvre: true)` with every input 0 or 1, the same call `PragueGame` makes with Shift held. Nothing in the district is moved, and the simulation is not edited.

- **Spaces.** `fleet-collisions.json` is read only to know which baked obstacles are parked cars (all 62 match a `Ground.Obstacles` box). For each parked car within 3.5 m of the route, the check slides a GT-sized box back along the parked row until it touches any baked obstacle or a wheel leaves asphalt or setts. The first car with room for the GT plus 2 m behind it, and a clear lane beside it, gives the space. Radlická: route station 311 m, 1.25% local grade along the route line. Pod Děvínem: station 2542 m, 5.59% local uphill grade along the route line. Both have at least 22 m of free kerb (the search stops there). The target leaves 1.5 m to the parked car ahead and about 0.25 m between the kerb-side tyre face and the first non-road sample.
- **Placement.** The GT is placed 12 m before the start of the manoeuvre, in the lane beside the parked car, with `walk.Reset`, `car.Reset`, `vehicles.MakeRoom`, the order of `PragueGame.ResetTo`. Everything after that is keyboard input.
- **Driver.** Pull alongside with Shift + W, tapping A or D to hold the lane, and brake with S. Hold S to engage reverse. Reverse at full lock towards the kerb, then full counter-lock, then centre the wheel. Two habits are learned once on flat, empty ground at each frame rate by grid search: how early to counter-steer (metres) and how early to centre the wheel (degrees). Rain runs reuse the dry habits. If the GT is not within 0.3 m and 3° of the kerb line and 0.6 m of the target, short forward and reverse legs with pure-pursuit tapping of A and D correct it, up to six legs in total. Space then holds the handbrake and `WalkModel.TryExit` is called.
- **Matrix.** Each space at 60 Hz and 30 Hz frames, dry and full rain (`Wetness = 1`), with the learned habit and with a counter-lock 0.5 m late to test recovery. 16 runs.

## Measures and pass rules

| Measure | How | Rule |
| --- | --- | --- |
| Clearance | Separating-axis gap between the GT box and every baked obstacle within 9 m, and traffic within 12 m, each frame. A lower bound on the true distance | Above 0.02 m, peak `Impact` at most 0.01 |
| Speed | `DriveModel.Kph` | At most 16 km/h |
| Kerb contact | Frames with any wheel centre off asphalt or setts | None for the learned habit. The late lock mounts the kerb by design and must end with all wheels on the road |
| Recovery | Legs used, final pose | Inside the space tolerance within six legs |
| Exit | `WalkModel.TryExit` succeeds; side from the walker's position | Required |

## Result on `aba6d40`

```
Full-lock reverse radius of the rear axle at manoeuvre speed on flat asphalt: 3.43 m

Radlická near Anděl: route station 311 m, behind the parked car at -199.3, -106.6; 22.0 m of free kerb behind it, kerb on the right; kerb 1.12 m right of the target line; target centre -200.07, -101.12, yaw 171.3°
   60 Hz dry  learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.27 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral -0.03 m, along -0.31 m, yaw +0.3°, kerb gap 0.22 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.1, -0.9, -25°, reversing
   60 Hz dry  late lock PASS  legs 6, 17.5 s, max 15.0 km/h, min gap scenery 0.13 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 286, final lateral +0.09 m, along -0.46 m, yaw +2.0°, kerb gap 0.04 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.3, +0.3, -4°, forward
   60 Hz rain learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.27 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral +0.00 m, along -0.33 m, yaw +0.6°, kerb gap 0.18 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.1, -0.9, -25°, reversing
   60 Hz rain late lock PASS  legs 6, 17.5 s, max 15.0 km/h, min gap scenery 0.12 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 292, final lateral +0.10 m, along -0.49 m, yaw +2.1°, kerb gap 0.04 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.3, +0.3, -5°, forward
   30 Hz dry  learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.34 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral +0.02 m, along -0.43 m, yaw +0.3°, kerb gap 0.16 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.0, -0.9, -26°, reversing
   30 Hz dry  late lock PASS  legs 6, 17.6 s, max 15.0 km/h, min gap scenery 0.10 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 149, final lateral +0.10 m, along -0.50 m, yaw +2.2°, kerb gap 0.02 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.3, +0.3, -5°, forward
   30 Hz rain learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.33 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral +0.00 m, along -0.40 m, yaw +0.5°, kerb gap 0.18 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.0, -0.9, -25°, reversing
   30 Hz rain late lock PASS  legs 6, 17.6 s, max 15.0 km/h, min gap scenery 0.07 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 148, final lateral +0.10 m, along -0.47 m, yaw +2.2°, kerb gap 0.04 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.1 m across; GT at +1.4, +0.3, -4°, forward

Pod Děvínem hill: route station 2542 m, behind the parked car at -138.1, -1934.2; 22.0 m of free kerb behind it, kerb on the right; kerb 1.12 m right of the target line; target centre -133.61, -1937.45, yaw -55.3°
   60 Hz dry  learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.30 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral -0.01 m, along -0.38 m, yaw +0.5°, kerb gap 0.18 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.0, -0.8, -24°, reversing
   60 Hz dry  late lock PASS  legs 6, 17.5 s, max 15.0 km/h, min gap scenery 0.10 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 292, final lateral +0.10 m, along -0.49 m, yaw +2.2°, kerb gap 0.02 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.3, +0.3, -5°, forward
   60 Hz rain learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.28 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral -0.02 m, along -0.36 m, yaw +0.6°, kerb gap 0.18 m, exit driver's door (road side); tuning 0.55 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.0, -0.9, -24°, reversing
   60 Hz rain late lock PASS  legs 6, 17.5 s, max 15.0 km/h, min gap scenery 0.13 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 290, final lateral +0.10 m, along -0.50 m, yaw +2.1°, kerb gap 0.02 m, exit driver's door (road side); tuning 0.05 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.3, +0.3, -5°, forward
   30 Hz dry  learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.33 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral +0.05 m, along -0.43 m, yaw +0.5°, kerb gap 0.12 m, exit driver's door (road side); tuning 0.50 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.0, -0.8, -26°, reversing
   30 Hz dry  late lock PASS  legs 6, 17.6 s, max 15.0 km/h, min gap scenery 0.12 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 152, final lateral +0.10 m, along -0.52 m, yaw +1.6°, kerb gap 0.04 m, exit driver's door (road side); tuning 0.00 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.3, +0.3, -5°, forward
   30 Hz rain learned   PASS  legs 2, 9.0 s, max 15.0 km/h, min gap scenery 0.32 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 0, final lateral +0.04 m, along -0.40 m, yaw +0.7°, kerb gap 0.14 m, exit driver's door (road side); tuning 0.50 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.0, -0.8, -24°, reversing
   30 Hz rain late lock PASS  legs 6, 17.6 s, max 15.0 km/h, min gap scenery 0.11 m, traffic 9.00 m, peak impact 0.00, kerb mount frames 150, final lateral +0.11 m, along -0.49 m, yaw +2.4°, kerb gap 0.00 m, exit driver's door (road side); tuning 0.00 m, 3.5°
        closest scenery: parked car 1.73×3.82 m at +5.5 m along, +0.2 m across; GT at +1.3, +0.3, -6°, forward

All parking runs passed.
```

All 16 runs pass. The learned habit parks in two legs, about nine seconds, with at least 0.27 m to the parked car ahead and no kerb contact. A late counter-lock puts a kerb-side wheel on the kerb for 148 to 292 frames (4.77 to 5.07 s at each run’s frame rate); the correction legs recover within the six-leg limit, but every recovered run uses all six and ends 0.00 to 0.04 m from the kerb at the flank. Rain changed no outcome: the wet grip loss in `DriveModel` starts above 2 m/s, and the reverse runs at about 8 km/h. No traffic came within 9 m of either space during the runs. The driver always exits on the road side, because `TryExit` tries the driver's door first.

## Limits

- The habits are tuned to this model, so this shows that parking is possible with digital keys at 30 and 60 Hz, not that a person finds it easy. Steering is applied per frame; a human taps less precisely.
- Spaces are gaps in the game's own parked row. Whether parking is permitted at these places in the real street is not known. Parked car positions are estimates (see the [Fleet README](../../Tools/Fleet/README.md)).
- Kerb contact is detected from the ground surface kind at the four wheel centres, not from tyre width or the kerb height.
- Only parallel reverse parking behind a parked car was tested. No perpendicular bays, no forward entry, no tram tracks.
- Camera, sound and the HUD are outside the simulation, so the check says nothing about how visible the kerb is from the seat.

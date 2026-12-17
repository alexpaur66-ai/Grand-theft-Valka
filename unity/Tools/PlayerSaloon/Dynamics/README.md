# Four-speed city saloon · tasks 392–394

The [production simulation](../../../Assets/PragueDrive/Simulation) accepts three bodies. The GT remains the default. Stop in the crossover and press **F5** to select the saloon. The [body, cabin and driver](../Assembled/README.md), [rear engine sound](../../Soundscape/SaloonEngine/README.md), walking contacts, replay and remembered parking all use this profile. The [original integration audit](AUDIT.md) records the scope at the time of the dynamics study.

## Selecting a body

Use `car.TrySwitchVehicle(VehicleBody.Saloon)` within the game assembly. The other values are `Gt` and `Crossover`. Read `car.Body` or `RidePose.Body`. The legacy no-argument call still toggles GT and crossover, and returns to the GT from a saloon.

The call returns false for an invalid or unchanged selection, a sliding, rolling or turning body above 0.05 m/s, or a longer car that would overlap the lane limits or a static or moving obstacle. Success preserves position, heading, weather, ground and obstacles. It clears wheel spin, steering, shifting, skid and reverse hold, settles on the new four tyre patches and starts in first. Call `RidePresentation.Snap(car)` after success. The presentation also guards missed snaps, including a GT ↔ saloon change before the next physics tick.

Use `DriveModel.HalfWidth` (0.915 m) with **`car.ContactHalfLength`** for a live footprint. The GT and crossover retain the 2.12 m half-length. The saloon uses 2.15 m for a 4.262 m body. Existing non-simulation callers of the old constant `DriveModel.HalfLength` need review before exposing the saloon.

## Geometry and handling

The [CitySaloon geometry](../../MotorPool/CitySaloon/README.md) supplies the design dimensions in metres, with +X right, +Y up and +Z forward. Hub positions are (±0.68, 0.285, ±1.21), about the road-level midpoint. A tyre is 0.165 m wide and rolls about local +X at radius 0.285 m. The suspension checks use the existing view's 0.508 m pivot. Compression stops at +75 mm and full extension at −90 mm. A completely extended wheel can lift clear across a diagonal step.

The earlier study could turn the inner wheel to 40.5°. The live rack uses the 24° inner-wheel limit to set the bicycle steering angle before the physics step. The outside tyre reaches 19.602° and both point around a common centre 6.115 m from the rear axle midpoint. Only the front pair steer. The high-speed steering assistance remains active.

The handling values are design choices. Full-throttle pulls are 4.3, 3.9, 3.5 and 3.15 m/s² before the shift and speed curves. Upshifts occur at 6.4, 11.1 and 15.6 m/s. Lift-off braking depends on gear and rpm, fades at walking pace and disengages while braking, shifting or reversing. Rear-wheel traction uses the two driven patches separately from the four-wheel service brakes. Static rear load is 47%, with signed load transfer assuming a 0.55 m centre of gravity over the 2.42 m wheelbase. The same traction bound applies when reversing, with less rear load. Grip remains a simplified axle model.

### Controlled-clock results

See [live.json](live.json) for the measurements. These are scripted .NET 8 runs. Human handling, Unity rendering and device performance remain unverified.

| Metric | GT | Crossover | Saloon |
| --- | ---: | ---: | ---: |
| 0–50 km/h, seconds | 3.18 | 3.70 | 5.25 |
| km/h after a further 40 s at full throttle | 85.3 | 82.7 | 70.8 |
| Lift-off deceleration from 50 km/h over 2 s, m/s² | 1.04 | 1.06 | 1.45 |
| Peak roll on a 40 km/h turn, degrees | 2.72 | 2.70 | 4.07 |
| Full-lock lateral acceleration from 55 km/h, m/s² | 10.61 | 10.53 | 9.16 |
| Service stop from 50 km/h, dry / wet, m | 9.17 / 10.16 | — | 10.35 / 11.44 |

- The wet stop stays straight. Swapping which axle rests on grass while keeping two tyres on asphalt changes forward speed at 0.7 s from 1.96 to 1.51 m/s. Reverse speed magnitude changes from 1.62 to 0.98 m/s at 1.04 s including the reverse delay.
- Synthetic cobbled ramps test 9.52%, 15.4%, 16.2% and 18% grades. At these loads the traction cap does not bind, so full-pedal dry and wet launches travel the same distance. The separate street checks start on actual PG01 terrain at five route stations and the steep approach to Franty Kocourka. In 24 forward and reverse starts, dry and wet, the steepest measured slope was 16.212%. At manoeuvre pace the shortest 2 s climb was 1.95 m and maximum rollback was 0.6 mm.
- The full 3,198.9 m route passed both ways at 15/30/60/120 Hz and on 100 ms keyboard pulses. The saloon driver uses a wider entry at square junctions. Worst offset was 1.37 m and minimum passing room was 0.391 m. The same kerb, camera and clearance checks apply. At 1,271 m it needs a three-point turn. The tighter space at 3,190.9 m takes five points. The main and Kroupova guided drives kept their pins routed in rain and dry weather.
- The [connector replay](../../Smichov/DriveLinks/README.md) adds 18 saloon drives at 30/60/144 Hz, dry and wet, on keyboard, analogue and manoeuvre inputs. Begin winding on right lock before the Franty Kocourka hairpin. The conservative 2.04 m wide test box kept at least 1.474 m from solids along the link.

## Reproduce

Run from the project root with Python 3 and .NET 8 on PATH.

```sh
d=unity/Tools/PlayerSaloon/Dynamics
python3 -I -m unittest discover -s "$d"
python3 -I "$d/run_checks.py"
dotnet run -c Release --project unity/Checks/Driving
dotnet run -c Release --project unity/Checks/Route -- --saloon
dotnet run -c Release --project unity/Checks/Route -- --saloon --wet
dotnet run -c Release --project unity/Tools/Smichov/DriveLinks/Replay
```

`run_checks.py` compiles a frozen two-car reference and the **installed** simulation in separate temporary projects. Each emits 18 GT and crossover traces from weave, hill and reverse scenarios at 30/60/144 Hz. Seventeen values per frame include pose, longitudinal speed, steering, gearing, rpm, suspension, slip, impact and wheels. Byte lengths and SHA-256 hashes must match on the same host. The live build also runs 19 saloon scenarios. Use `--write` to refresh only [live.json](live.json) after a successful comparison. For the live checks alone run `dotnet run -c Release --project "$d/Check"`.

The [baseline](Baseline) holds the three unmodified DriveModel source files from `a845ffaa80047a474b6d45ca954e97a197758e0b` as text. [saloon_baseline.py](saloon_baseline.py) verifies their SHA-256 after line-ending normalization. No Git history, Unity installation or network fetch is needed for the inputs. Running both builds locally avoids mistaking platform-specific math-library differences for a physics regression.

For the original #305 study use `python3 -I "$d/run_checks.py" --study`. This additionally applies [install.py](install.py) and the local [study profile](DriveModel.Saloon.cs) to another temporary copy of the frozen inputs. It repeats the original 12 checks and trace comparison. [report.json](report.json) records the historical run. The shipped model uses [the production profile](../../../Assets/PragueDrive/Simulation/DriveModel.Saloon.cs). Keep study inputs separate from future live tuning.

After changing simulation code, regenerate the three dependent test harnesses and check each again with `--check`.

```sh
python3 -I unity/Checks/StreetFeel/make_prototype.py
python3 -I unity/Tools/RideInterpolation/make_traced.py
python3 -I unity/Tools/RideInterpolation/HillBump/make_probe.py
```

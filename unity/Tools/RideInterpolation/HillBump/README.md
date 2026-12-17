# HillBump (tasks 323–325)

The crossover's 5.740 m/s² vertical peak at route metre 2,307.4 on Na Konvářce, found by the 200 Hz RideInterpolation check after #245. This folder traces it to one wheel, one stop and three ground triangles, measures the ground against lidar, and prototypes a local fix to the ride model in a generated copy. Nothing shipped is edited.

## Result

**Cause: the crossover's rigid arch stop over the rear-right wheel.** `DriveRide.UpdateRide` keeps the body at least 32 mm (crossover) or 58 mm (GT) above each wheel's contact, as a hard clamp: `heave = minHeight; heaveRate = Max(0, heaveRate)`. On this stretch the four contacts are not in one plane (the road twists by 30–65 mm across the crossover's wheelbase and track), so the body rides 10–16 mm from the rear-right stop for the whole bend.

- Outbound at 200 Hz the rear-right margin falls to zero at 199.296 s. For 5 ticks (21 ms, about 11 cm of travel) the body is pinned to the stop and rises with it at 2.9 mm per tick instead of its free 2.4 mm. The stop releases when the wheel leaves the steeper triangle. The body then continues at its stored `heaveRate`, which the clamp never raised. That velocity step is the −5.740 m/s² sample at 199.322 s on the 60 Hz comparison clock.
- No input or steering event is involved: no wheel is on a kerb or a lip (`TyreSupport` adds nothing), no wheel is drooping, and the driver's pedals are steady.
- **Inbound (downhill) it is much worse and was not covered by any check.** The front-left stop is hit 3 times at the same bump. The peak is 23.8–35.3 m/s² over all rates and lateral positions, against 2–3 m/s² elsewhere on the inbound route. RideInterpolation drives only outbound.
- The GT never reaches its 58 mm stop here, at any rate, offset or direction.

**Ground: partly a real slope break, partly faceting.** `slope_break.py` follows the rear-right wheel path across the shipped `Ground.bytes`:

| along path | triangle | game slope | lidar slope | game − lidar |
|---|---|---|---|---|
| −1.25 to 0 m | 15744 | 8.0 % | 7.4–7.5 % | +4 to +9 mm |
| 0 to 0.75 m | 15741, 15720 | 10.0–12.3 % | 9.6–12.2 % | 0 to −1 mm |
| 0.75 to 2.5 m | 15723, 15716 | 8.6–8.8 % | 11.2–12.3 % | −10 to −57 mm |

The lidar is a linear TIN of the 67 ČÚZK DMR 5G ground points (sheet PRAH73) within 12 m, about 2.6 m apart, so it cannot resolve anything shorter than a few metres. It does show the road steepening from about 7.5 % to 12 % at the same place, within 0.25 m, so the first break is real. It does not show the return to 8.8 % 0.75 m later. That return is where the stop releases. The three triangles are a fan around one vertex at (−84.0, 44.41, −1860.0), 0.4–0.6 m from the wheel path. A smoother ground would reduce the twist here, but the ground is a shared bake, and the stop would still be rigid wherever else a twist reaches 32 mm. No ground change is proposed.

**Fix: a short rubber in front of the rigid stop.** [`fix.diff`](fix.diff) changes only `DriveRide.cs` (22 lines in, 1 out):

1. Within 15 mm of a wheel's stop the body gets an upward push that grows with the square of the compression, up to 4.5 m/s² at full compression (`StopRubber = .015f`, `RubberStiffness = 300f`). No damping term; damping made it worse in every variant tried.
2. If the rigid stop is still reached, the body takes the stop's own vertical rate, limited to the existing `maxSlopeRate` road-grade limit, instead of zero. It then leaves the stop without a velocity step. Kerb steps still teleport the body as before; the rate limit stops them launching it.

The 32 mm and 58 mm limits, `TyreSupport`, droop, steering, grip, wet grip, gearbox, contacts and every threshold are unchanged. The GT gives identical numbers on every run here because it never comes within 15 mm of its stop on this stretch.

| Crossover, 60 Hz clock, all-tick reference | shipped | fixed |
|---|---|---|
| Outbound whole route, peak at the bump, 60 / 144 / 200 / 240 Hz | 4.34 / 6.13 / 5.74 / 5.97 m/s² | 2.12 / 2.14 / 2.23 / 2.27 m/s² |
| Inbound whole route, peak at the bump, 30–240 Hz | 12.4–34.4 m/s² | 2.10–2.38 m/s² |
| Hill stretch, both directions, −0.3 / 0 / +0.3 m, 60 / 144 / 200 Hz and wet | up to 35.3 m/s², 3–15 rigid-stop ticks | at most 2.87 m/s², 0 rigid-stop ticks |
| Largest increase on any hill run | | +0.21 m/s² (outbound, +0.3 m, 200 Hz: 1.72 → 1.92) |
| RideInterpolation, presented crossover jolts, every rate | 1 | 0 |
| RideInterpolation, 200 Hz phase-matched crossover peak | 5.740 m/s² | 2.554 m/s² |

The rubber's two constants were tuned on these same runs (18 variants of band, stiffness and damping), so the hill table is not an independent check. The existing checks below are the independent part.

## Existing checks with the fix applied

In a scratch checkout of the base revision with `fix.diff` applied and the RideInterpolation trace regenerated, these passed: StreetFeel (dry and `--wet`, including its kerbs), RideInterpolation, Driving (21/21), Route, HillRun, BrakeDistance, RecoveryStress, Parking, Shower, GtSkids, SideStreets, Walking, Tram, Traffic, PinTurns, DestinationReach, WindowsXboxInput and Smoke. RideInterpolation fails until `make_traced.py` is rerun, because its traced copy no longer matches `DriveRide.cs`. Its rule that the unfiltered 144 and 200 Hz control must still fail still holds. The other Checks projects that compile the simulation were not run. Nothing ran in Unity.

## Files

- `make_probe.py` generates `Probe/ShippedModel.g.csx` (DriveModel, DriveRide, DriveContacts renamed, with a tick callback, as RideInterpolation's `make_traced.py`) and `Probe/FixedModel.g.csx` (the same with `FIX` applied), and writes `fix.diff`. `--check` fails if any of the three is stale.
- `Probe/Probe.csx` reads the private ride state of both copies.
- `Program.csx` drives both copies with the StreetFeel / RideInterpolation driver, compares each with the all-tick reference at the display instants on the 60 Hz clock, and checks that ShippedModel matches the real `DriveModel` frame by frame. `results.txt` is its output.
- `slope_break.py` and `slope-break.json` hold the ground and lidar comparison.

C# sources here are `.csx`, and `Directory.Build.props` puts this project's `bin/` and `obj/` in the system temp folder. The parent `RideInterpolation.csproj` compiles every `*.cs` below it, so a `.cs` file or a local `obj/` here would break its build.

## Reproduce

From the repository root, with .NET 8 and Python 3 (numpy):

```sh
python3 -B unity/Tools/RideInterpolation/HillBump/make_probe.py --check
dotnet run -c Release --project unity/Tools/RideInterpolation/HillBump     # about 20 s, prints PASS
python3 -I unity/Tools/RideInterpolation/HillBump/slope_break.py           # mesh part
# lidar part: laspy+lazrs, scipy, pyproj; PRAH73.laz from ČÚZK DMR 5G
python3 -I unity/Tools/RideInterpolation/HillBump/slope_break.py --lidar /path/PRAH73.laz --write
```

To try the fix against the existing checks, in a scratch checkout:

```sh
git apply --unidiff-zero unity/Tools/RideInterpolation/HillBump/fix.diff
git diff --check
python3 -B unity/Tools/RideInterpolation/make_traced.py   # the traced copy must follow DriveRide.cs
```

`fix.diff` has zero context lines, so it needs `--unidiff-zero` and applies only to `DriveRide.cs` as of the base revision below.

## Sources

- Ground: `unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes` at the base revision.
- Lidar: ČÚZK DMR 5G sheet PRAH73 (CC BY 4.0, credit "ČÚZK, 2026"), the copy already used by HillHeights. Transform from HillHeights `to_czech` (EPSG operation 5239). Heights compared relative to the median offset only.

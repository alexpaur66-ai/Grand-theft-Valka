# Na Konvářce · crossover suspension

On the climb, look for the change of grade around metre 2,307.4 of the gold route. Drive the same bend downhill. The previous hard limit caught the front-left wheel repeatedly on the descent. In a 60 Hz simulation the peak went from 27.933 to 2.348 m/s² after fitting progressive stops. [Full paired results](results.txt) include the GT, both directions, wet pavement and different driving lines.

## What changed in the car

The [production suspension](../../../Assets/PragueDrive/Simulation/DriveRide.cs) keeps 32 mm of upward travel on the crossover and 58 mm on the GT. On the crossover, the final 15 mm engage rubber stops. Each compression contributes an upward acceleration proportional to its square, up to 4.5 m/s² per corner. All four springs see the same predicted body position.

If the rigid limit is reached, the body follows the fastest rising loaded corner. The velocity is capped at the existing 20% grade allowance. It can be negative on a descent. The previous clamp to zero interrupted the descent at each contact. The wheels still follow the same ground and tyre model. The GT retains its original stop and its paired measurements match exactly.

## Measurements

The driver follows the gold line at up to 48.6 km/h. The model ticks at 240 Hz. The probe samples the complete tick history at each display instant with the same one-tick delay as the camera. StreetFeel resamples those poses onto a common 60 Hz clock. These are simulated accelerations. Frame rates describe the input schedules.

| Crossover test | Rigid peak in m/s² | Progressive peak in m/s² |
|---|---:|---:|
| Uphill at 200 Hz, within 15 m of the bend | 5.740 | 2.225 |
| Uphill at 200 Hz, full route | 5.740 | 2.554 |
| Downhill at 60 Hz, within 15 m of the bend | 27.933 | 2.348 |
| Downhill at 240 Hz, within 15 m of the bend | 34.415 | 2.211 |
| Highest uphill peak across 30 offset and weather passes | 6.345 | 2.609 |
| Highest downhill peak across 30 offset and weather passes | 35.362 | 3.241 |

The test covers 36 complete drives and 120 shorter passes, each comparing both suspensions. The full runs use 30, 59.94, 60, 90, 120, 144, 165, 200 and 240 Hz. The shorter runs cover route metres 2,200–2,420, five offsets from −30 to +30 cm, four dry rates and two wet rates. None reached a rigid stop with the new setup.

The short runs helped tune the rubber. The strongest improvement occurs downhill. There is a small increase in the uphill 30 Hz pass, from 1.627 to 1.878 m/s². Another change of grade at inbound metres 796–805 produces peaks up to 3.255 m/s² at 90 Hz. That is outside the measured bend. The tool reports these separately and checks the original whole-route limits as well as the central pass at the bend. A separate [driving check](../../../Checks/Driving/Program.cs) mirrors a diagonal gradient, climbs a square kerb on both wheels and verifies body travel, settling, and switching cars.

## Terrain evidence

[Mesh and elevation samples](slope-break.json) follow the rear-right wheel uphill. The source is the same [ČÚZK survey](../../HillHeights/) used by the hillside bake. The local comparison uses a linearly interpolated surface through 67 DMR 5G ground points within 12 m on sheet PRAH73. Spacing is about 2.6 m.

| Distance along tyre path | Terrain triangles | Game grade | Lidar grade | Game minus lidar |
|---|---|---:|---:|---:|
| −1.25 to 0 m | 15744 | 8.0% | 7.4–7.5% | +4 to +9 mm |
| 0 to 0.75 m | 15741, 15720 | 10.0–12.3% | 9.6–12.2% | 0 to −1 mm |
| 0.75 to 2.5 m | 15723, 15716 | 8.6–8.8% | 11.2–12.3% | −10 to −57 mm |

The steepening is supported by the survey. The short return to 8.8% in the game sits near a shared mesh vertex and is below the resolution of this source. The terrain stays unchanged.

## Reproduce

Use .NET 8 and Python with NumPy from the project root. For the optional source comparison, use the local PRAH73 sheet with laspy, lazrs, SciPy and pyproj. The normal mesh check reads the committed surface and sample report.

```sh
b=unity/Tools/RideInterpolation/HillBump
python3 -I "$b/make_probe.py" --check
python3 "$b/slope_break.py"
dotnet run -c Release --project "$b"
dotnet run -c Release --project unity/Tools/RideInterpolation
dotnet run -c Release --project unity/Checks/Driving
```

[make_probe.py](make_probe.py) derives both test copies from production. It restores the old rigid limit for `ShippedModel` and records the current suspension as `FixedModel`. Both expose a test-only tick trace. [fix.diff](fix.diff) documents the installed change. After editing the source, regenerate both copies with `python3 -I "$b/make_probe.py"` and use `dotnet run -c Release --project "$b" -- --write "$b/results.txt"` to refresh the comparison.

# ParkingMemory (tasks 398–400)

This is the original #309 study. The production interaction and current checks are in [Remembered parking](PRODUCTION.md).

## Archived behavior

One optional remembered parking spot. The player gets out of the car at a settled, legal stop and the game remembers where. On the next start the car waits there instead of at Anděl, with a one-line prompt: `Parked on <street> / Enter to continue / R for Anděl`. If anything about the spot is no longer safe, the game forgets it and starts at Anděl as today.

Nothing in `unity/Assets` is changed by this PR. `install.py` is the integration, for the integrator to run.

## Files

| File | What |
| --- | --- |
| `Runtime/ParkingMemory.cs` | Pure C# rules: record format, stop check, place check, restore check, box and rail geometry. No Unity calls, no storage access. |
| `parking_memory.py` | Python port of the same rules, line for line. |
| `district.py` | Read-only Python readers for `Ground.bytes` (PG01), `Route.csv` and the three tram track tables. |
| `gen_vectors.py`, `vectors.json` | Shared cases: 8 real or synthetic spots × 2 cars, 20 records, 10 stop samples, 8 restores, 6 geometry cases. |
| `Check/` | .NET 8 console check. Runs the vectors through the C# rules, then parks both cars with the production `DriveModel`, `DistrictGround` and `FreeDriveMap`. |
| `integration/PragueGame.ParkingMemory.cs` | New `PragueGame` partial that reads and writes the record. |
| `install.py` | Anchored installer: 3 edits to `PragueGame.cs`, each must match exactly once, plus 2 new files. Dry run by default. |
| `test_parking_memory.py` | Python tests. |

## Run

From the repository root, Python 3 (no packages) and .NET 8:

```sh
python3 -I -B -m unittest discover -s unity/Tools/ParkingMemory -p 'test_*.py'
python3 -B unity/Tools/ParkingMemory/gen_vectors.py --check
dotnet run -c Release --project unity/Tools/ParkingMemory/Check
```

The installer documents the study's old integration anchors and refuses the current project.

## The record

One PlayerPrefs string under `PragueDrive.ParkedCar.v1`, at most 96 ASCII characters:

```
P1;<car>;<x>;<z>;<yaw>;<route station>;<Route.csv key>;<FNV-1a of the rest>
P1;0;-200.07;-101.12;171.3;305.5;6c2eadec;3e6f42c4
```

Car 0 is the Vltava GT and car 1 the crossover. Numbers must match `-?[0-9]{1,5}\.[0-9]{1,2}`, so NaN, infinity, exponents and spaces are refused before parsing. Any other version prefix (`P2`…) returns `wrong_version`. A well-signed record naming a car this build does not have returns `stale_vehicle`. Either way the game forgets it and starts at Anděl. The saloon (#280, model 5) would need a `P2` record or `CarCount = 3`.

## Rules

A stop is remembered only when all hold (`CheckStop`, `CheckPlace`):

| Rule | Value | Source |
| --- | --- | --- |
| In the driver's seat | not on foot, tram, replay or photo | |
| Body speed | ≤ 0.05 m/s | `DriveModel.Stopped` |
| Settled | ≥ 1.0 s unpaused at that speed | design value |
| Handbrake | on (getting out parks the car, so the exit counts) | design choice |
| Inside the district | ≥ 10 m from the map edge | `FreeDriveMap.DrivingRecoveryInset` |
| On the road | all 4 hubs on Asphalt or Cobble | `DistrictGround.Sample` |
| Clear of trams | car box ≥ 1.4 m from every track centreline in `Track`, `ReturnTrack`, `RadlickaOpposite` | design value |
| Not occupied | separating-axis gap ≥ 0.25 m to every baked obstacle | design value; same SAT bound as `Checks/Parking` |

On restore (`CheckRestore`) the same place rules run again with the district as loaded now. If `Route.csv` has changed (different key), the spot is refused as `changed_roads` when the closest route station moved more than 3 m or a wheel is now off the road. If the crossover failed to load this session the crossover record is `stale_vehicle`.

## Measured

`dotnet run` on main `a845ffa`: **336/336 checks pass** (52 from `vectors.json`). Python: **10 tests pass**.

Places, sampled by the production classes and by the Python readers (agree within 2 mm, station within 5 cm):

| Spot | Source | GT / crossover |
| --- | --- | --- |
| Radlická kerb near Anděl (−200.07, −101.12) | `ParkingPlaces.cs` radlicka-kerb | ok, 1.498 m to the parked car ahead (Checks/Parking says 1.5 m), 3.29 m from the tram track |
| Na Konvářce right kerb, station 2216.17 (1.651, −1857.728) | `HillParking/candidates.csv` "fits" row | ok, 2.572 m clear |
| Pod Děvínem kerb (−133.61, −1937.45) | `ParkingPlaces.cs` | ok, 1.498 m |
| Ženské domovy court bay SC03 | `ParkingPlaces.cs` | ok, 6.968 m |
| Plzeňská on the outbound track, station 30.7 | `Track.csv` | on_rails (box crosses the centreline by 0.91 m) |
| Na Konvářce pick 2211.17 | `HillParking/picks.csv`; a hatch is baked there | occupied (−1.78 m) |
| Radlická kerb moved 3 m kerbside | synthetic | off_road (0 hubs on road) |
| 6 m from the east edge | synthetic | outside_district |

Drive model, both cars, at 30, 60 and 144 Hz:

- Placed at Radlická, Na Konvářce 2216, Pod Děvínem and SC03 with the handbrake on for 3 s: drift 0.0 mm. Record → decode → restore → `ok`; a fresh model reset to the decoded pose (switching to the crossover where needed) holds within 0.0 mm for 2 s. Records are 49–52 characters.
- Drive-in at the three kerb spots (10 m back, 2.5 s throttle, brake to rest, handbrake at 5 s): the verdict goes `moving → not_settled → no_handbrake → ok` every time; never `ok` while moving or before 1 s still. SC03 is skipped here because a straight run-in from 10 m back starts outside the court.
- Na Konvářce (about 9% grade) without the handbrake for 3 s at 60 Hz: speed 0.000 m/s, verdict `no_handbrake`.

Restores: unchanged spots `ok`; crossover saved but unavailable → `stale_vehicle`; a car box placed on the Na Konvářce spot → `occupied`; `Route.csv` re-based so stations shift about 13 m (first three points dropped) → `changed_roads`; a street renamed elsewhere (key changes, stations do not) → `ok`; a record on the tram track → `on_rails`.

Records: 2,000 random spots round-trip exactly; 5,000 random single-character edits of a valid record are never accepted.

## Controls

No new binding. Remembering happens on the existing exit (F, or Y on the controller). At start the car waits at the spot; the existing Ready inputs (Enter or W/S, A on the controller) start driving, and R (existing `Travel(0)`) still takes the player to Anděl. The prompt uses `PadReady` to show "A / Enter" with a controller.

## Storage safety

`RestoreParkedCar` reads the record only in standalone player builds that are not batch mode or `--prague-smoke` (the same guard as `RestorePreferences`). Writes happen only after that read succeeded. The editor, tests and smoke runs never read or write it. The tests here write only inside a temp directory (the installer test).

## Still needed

- Unity editor or player check: **not run**. `integration/PragueGame.ParkingMemory.cs` is not compiled here because it uses UnityEngine; `ParkingMemory.cs` compiles under .NET 8 with `TreatWarningsAsErrors`.
- Traffic: `ResetTo` already calls `vehicles.MakeRoom(Car)`, so moving traffic is not part of the occupancy check. Only baked obstacles are.
- A way to forget the spot on purpose (for example a map-menu entry). Today it is replaced at the next exit and cleared when a restore fails.
- The prompt is shown with `Show` at load; whether it is still visible when the title screen appears is not checked.
- The saloon needs `CarCount = 3`, its hub offsets in `HalfWheelbase`/`HalfTrack`, and a `P2` record or a migration.
- The tram clearance (1.4 m), obstacle clearance (0.25 m), settle time (1 s) and station drift (3 m) are design values, not measured.

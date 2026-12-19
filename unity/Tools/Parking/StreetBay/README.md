# StreetBay: the precision park in all three cars (tasks 503–505)

Task from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7800280202). Base main `d314c1a`.

## Finding on main

The optional precision park (`Parking/ParkingPlaces.cs`, `Runtime/DriveChallenges.cs`) is **GT-only**. `DriveChallenges.SetVehicle(isGt)` sets `Available = false` for the crossover and the saloon, and `Step` and `RetryParking` return early, so their attempt never arms; the HUD says "Use the Vltava GT". Every `ParkingAttempt` is also built with the GT's 2.12 m half-length, so a saloon (2.15 m) would be measured 3 cm short at each end. `check-main.txt` is the control run on main: the crossover and saloon stay `Ready` at all three places.

## What the installer changes (`install.py`, not applied)

Part A, 7 anchored edits in 3 files, each must match exactly once:

- `ParkingPlaces.cs`: `ParkingAttempt.Fit(halfWidth, halfLength)` measures against another body. A change restarts the attempt and keeps the best score.
- `DriveChallenges.cs`: parking runs in any car; each frame fits the attempt to `DriveModel.HalfWidth` and `car.ContactHalfLength`. The hill run stays GT-only (`Available` keeps that meaning).
- `DrivePanel.Challenges.cs`: "Use the Vltava GT" only when the hill run is selected; on foot the map note says "Return to the car".

No input, scoring, timing, place or storage key changes. Existing best scores stay valid.

Part B, `--with-plachty`, 2 more edits: adds `plachty-layby` (from `place.json`) to `ParkingPlaces.All` and its HUD name. It refuses unless `unity/Tools/Smichov/AndelReturn/contract.json` (PR #324) is in the tree, because on main the kerb has no road surface.

```sh
python3 unity/Tools/Parking/StreetBay/install.py            # dry run
python3 unity/Tools/Parking/StreetBay/install.py --apply    # part A
python3 unity/Tools/Parking/StreetBay/install.py --apply --with-plachty   # after #324 lands
```

A second run and CRLF files are refused. No new asset, so `metadata.py` adds 0 GUIDs.

## Jindřicha Plachty lay-by (`place.json`, `streetbay.py`)

Derived from PR #342 at `f584a5a` (`ReturnParking/layout.json`, read with `git show`, SHA-256 recorded). OSM way 1425264147, purple zone, stations 361.44–367.58, between the parked saloon (st 358.36) and estate (st 370.66) of #342.

| | Value | Kind |
| --- | --- | --- |
| Clear kerb between the parked bodies | 7.703 m | from #342 layout |
| Place centre, yaw | 321.001, −145.998, −96.127° (westbound) | derived |
| Width × length | 2.2 × 6.0 m (as the shipped kerb places) | design |
| Gap to each parked car | 0.852 m | derived |
| Slack per body (side / end) | GT and crossover 0.185 / 0.88 m, saloon 0.185 / 0.85 m | derived |
| Start | 331.202, −147.327, 10 m upstream and 2.41 m left (the Radlická offset) | design |

Jindřicha Plachty is one-way westbound in OSM (PR #324), so only the eastern approach is legal; the kerb is on the right, as at Radlická. **Not driven**: main has no road there and #342's row is not baked; the check lists the place and skips it.

## Checks

`run_check.py` runs `Check/` (adapted from `unity/Checks/ParkingPlaces`) on this checkout and on a scratch copy of the tracked `unity/` tree with part A applied. The check compiles the production `DriveModel`, `WalkModel`, `DriveChallenges`, ground, route, lanes and track. Each body drives each place at 30, 60 and 144 Hz dry and 60 Hz wet, departs at 60 Hz, and nudges the parked car at Radlická. Clean runs then call `WalkModel.TryExit` (the 0.28 m walker).

```sh
python3 unity/Tools/Parking/StreetBay/run_check.py     # about 2 min, .NET 8
python3 -I -B -m unittest discover -s unity/Tools/Parking/StreetBay -p 'test_*.py'
python3 unity/Tools/Parking/StreetBay/streetbay.py --check
```

Result (`check-installed.txt`, exit 0):

- All three bodies parked dead centre in SC03 complete with score 100 (end margin 0.380 m GT and crossover, 0.350 m saloon). On main only the GT does.
- GT and crossover: all 32 driven runs pass at the Radlická kerb, the Pod Děvínem kerb and SC03, scores 97–100 clean, ≤10.0 km/h, contact runs count one touch (clean 66).
- 36 clean parks (12 per body) end with a successful exit on foot.
- A GT→saloon switch mid-hold restarts the attempt against the longer body and keeps the best; a same-body refit keeps the result.
- **Saloon findings (13, reported, not gating):** at both kerb places it completes but with one contact (scores 75–91), and at SC03 it ends 2.1 m beside the bay. The scripted driver reuses the GT's rear-axle waypoints and parking habit; the saloon's 24° rack lock gives a 5.27 m habit radius (GT 3.43, crossover 3.18; open-ground fit scaled to the GT's 3.43 m from `Checks/Parking`). Whether a player can park the saloon cleanly in SC03 through the raised gate needs a saloon-specific line or a human test.
- Installer: 7 Python tests (dry run, apply, second run, CRLF, Plachty refusal and apply). With `--with-plachty` and #324's `contract.json` in a scratch tree, the check still compiles and passes.

## Not done

- Unity not run; HUD text not seen on screen.
- The Plachty lay-by is not driven and has no traffic yet; re-run with `STREETBAY_PLACHTY=1` once #324, #336 and #342 are baked.
- No new key, button or score; feedback is the existing cue line (clearance and angle), retry is the existing ENTER / A.

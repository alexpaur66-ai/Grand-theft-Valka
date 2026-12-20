# Return grade (tasks 452–454)

Grades the 652 m legal Anděl return of [#324](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/324) (Na Bělidle → Staropramenná → Vrázova → Svornosti → Jindřicha Plachty → Nádražní) into the district height field, and rehearses the live Ground and Street bake with it in a scratch copy. New files only; nothing here is installed, baked or run in Unity.

- Base: main `cdf4b6a`. Route pinned: #324 branch `agent/449-andel-return` at `9ee85cd`, file `unity/Tools/Smichov/AndelReturn/profile.csv` (route 1, 328 stations every 2 m). If #324 moves before integration, rerun `measure.py` and the rehearsal on its new head.
- Frame: game metres, +X east, +Y up, +Z north, the same frame as `geometry.elevation()`.

## Influence mask

[`mask.geojson`](mask.geojson), 1.5 m cells:

- `influence` (42,968 m²): every cell where the correction can be non-zero. Full target within 8.5 m of the centreline, smoothstep fade to zero at 33.5 m. Zero on and within 2.25 m of the shipped road, track, gravel and footway (`surfaces.district()` before #324), fading in over a further 3 m.
- `beyond_ground_east` (5,869 m²): the part east of `surfaces.OUTER` x = 336, where the shipped bake has no ground tile at all.

## How the height is set (`terrain.py`)

| | Value | Kind |
| --- | ---: | --- |
| Lidar profile | #324 `profile.csv`, ČÚZK DMR 5G (PRAH72) | measured, smoothed here with an 8 m Gaussian |
| Game minus lidar at the Na Bělidle cut | −187.084 m | measured against the shipped height |
| Game minus lidar at the Nádražní stub | −193.431 m | measured against the shipped height |
| Offset between them | linear in station | design: adds 6.35 m over 652 m (0.97 %) |
| Blend from shipped ground into the target | 60 m at each end | design |
| Core / fade / hold | 8.5 / 25 / 2.25 + 3 m | design |

The game terrain is not on the lidar datum and its two ends differ by 6.35 m from the lidar difference, so a pure lidar shape cannot meet both shipped ends; the linear tilt is the smallest change that does. The new road has a flat crossfall inside the core. `reshape()` adds a bilinear lookup of the correction grid after `DriveLinks.terrain.reshape()`.

## Rehearsal: live Ground and Street rebake in scratch

From a disposable copy of main `cdf4b6a` (`unity/Tools` and `unity/Assets/PragueDrive/Resources/Smichov` are enough), with `PYTHONPATH` providing scipy:

```sh
python3 -B unity/Tools/Smichov/street.py            # control: Ground.bytes 40d83c23… = shipped, byte for byte
cp -a <#324>/unity/Tools/Smichov/AndelReturn unity/Tools/Smichov/
cp -a <this>/unity/Tools/Smichov/ReturnGrade unity/Tools/Smichov/
python3 -I unity/Tools/Smichov/AndelReturn/install.py --repo . --apply
python3 -I unity/Tools/Smichov/ReturnGrade/install.py --repo . --apply
python3 -B unity/Tools/Smichov/street.py            # fails: "ValueError: asphalt", area discrepancy −3,378.8 m²
python3 -I unity/Tools/Smichov/ReturnGrade/rehearse.py --repo . --apply
python3 -B unity/Tools/Smichov/street.py            # passes, ~22 s
python3 -B unity/Tools/Smichov/ReturnGrade/measure.py <shipped Ground.bytes> unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes
```

The failing step reproduces the #324 tile-selection problem: `street.build()` uses the extended layers only for the two DriveLinks tiles, so #324's road is counted in the layer areas but never triangulated. `rehearse.py` adds scratch-only hooks from `ground.py`: every tile the mask touches uses the extended layers, and an east column of two tiles (x 336–432, z −240…144) gets ground and grass. That is one way to close the hole; the #324 join fix may choose another, and these hooks are not part of `install.py`.

Expected result of the passing bake (hashes from this rehearsal):

| | Shipped | Rehearsed |
| --- | ---: | ---: |
| Ground.bytes SHA-256 | `40d83c23a7c0…` | `fd06c1943564…` |
| Street.bytes SHA-256 | `d815593caa21…` | `0225c42d938f…` |
| Ground surface triangles | 164,119 | 166,900 (936 in the east tiles) |
| Asphalt / stone / sidewalk area | 133,112 / 634 / 174,781 m² (stone from #324's README) | 136,491 / 1,096 / 176,499 m² |
| Street batches | 244 | 251 |
| Obstacles | 12,974 | 12,974 |

## Measured (`report.json`, from `measure.py`)

- Shipped paving: 0.0 m change on every shared paved vertex (road, stone, footway, gravel). Adjoining tracks, tactile paths and the main route keep their heights.
- Outside the mask: at most 2.1 mm, on grass vertices next to its edge (the 1-cell smoothing reaches past the weight edge).
- Ground vertices changed: 959; largest raise 0.567 m, largest cut 2.904 m.
- Coverage: all 328 centreline stations lie on road triangles (with the rehearsal hooks); without the east tiles the route has no ground beyond x 336, about 96 m.
- Centreline against target: max 0.050 m, RMS 0.008 m. Steps at the joins: 0.026 m at Na Bělidle, 0.005 m at Nádražní.
- Grade along the centreline: max 6.48 %, at station 6 m, where the shipped radar ground east of the cut already rises at about 6 %. Elsewhere the target follows the smoothed lidar (≤3.04 %) plus 0.97 % tilt.
- Crossfall at ±2 m: 95th percentile 0.98 %, max 3.63 % (at the bends, where the nearest-station lookup changes).
- Body over a wheelbase (mid-point minus the axle chord): 2.42 m saloon crest 17.3 mm (station 12) and sag 12.9 mm (station 2); 2.70 m crest 26.2 mm and sag 19.4 mm. Against the saloon's 180 mm static underbody (#280) that leaves at least 154 mm. Not a drive-model replay.
- Double road: one station (s 2.0, at (147.00, −37.77)) has two road triangles 2.4 cm apart. That is the overlap of #324's Na Bělidle setts with the shipped asphalt cap, the case Astra asked the #324 fix to remove.
- Shipped buildings in the mask: 7; corrections under their outlines are 0.003–0.356 m (largest: 35184402745703, 0.356 m; then 35184402745990, 0.175 m). Their pads are not regraded here.

## Integration (`install.py`, not applied)

Two anchored edits in `unity/Tools/Smichov/geometry.py`, each matched exactly once: an import of `ReturnGrade.terrain.reshape` after the DriveLinks import, and `elevation()` wrapping `grade_connector(...)` in it. Refuses CRLF, a second install, and a checkout without #324's `AndelReturn/profile.csv`. Composes with #324's installer, which edits only `surfaces.py`. Then rebake in the usual order ([DriveLinks/HOOKS.md](../DriveLinks/HOOKS.md)); the selector and east-tile change must come from the #324 fix or from `ground.py`.

## Run

```sh
python3 -I -B -m unittest discover -s unity/Tools/Smichov/ReturnGrade -p 'test_*.py'
```

9 tests: installer dry run, apply once, refuse second run, refuse CRLF, refuse without #324; rehearsal refuses a git checkout and finds its anchors on main plus #324's line; report invariants; mask current (runs when #324's profile is present or `RETURN_GRADE_PIN` points at a #324 extract, and scipy is importable).

## Still needed

- The #324 join fix (tile selection, setts over the old cap). Then rerun the rehearsal on its head.
- Houses, kerbs and collisions along the four blocks (455–457); house pads at the 7 shipped buildings in the mask.
- `grading.py --check-fit`, `check_route_heights.py`, `foliage.py --check-ground` and the DriveLinks replay were not run on the rehearsal.
- No Unity editor or player run; no production drive replay.

## Sources

Terrain © ČÚZK DMR 5G, sheet PRAH72, via #324's `profile.csv`. Route geometry © OpenStreetMap contributors, ODbL 1.0, via #324.

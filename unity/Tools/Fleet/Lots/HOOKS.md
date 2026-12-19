# Bake steps, after #407 and #411 have merged

Three small edits, kept as diffs because the files are held by other PRs. All three apply to current `main` (`git apply --check`, 0848459). The dry run below was done earlier, on a scratch copy of #397's head `9c2b74f4` (since closed; #384 landed the same cars on main).

| Diff | File | What it does |
| --- | --- | --- |
| [hooks/1-surfaces-make-layers.diff](hooks/1-surfaces-make-layers.diff) | `Smichov/surfaces.py` | `make_layers()` also paves the five polygons (`lot_pad.extend`, same shape as `corridor.extend`) |
| [hooks/2-street-tile-pieces.diff](hooks/2-street-tile-pieces.diff) | `Smichov/street.py` | `tile_pieces` uses the extended layers on tiles the lots touch. Without it `street.py` stops with `ValueError: asphalt` (area discrepancy 967 m², because only DriveLinks tiles used the extended layers) |
| [hooks/3-parking-plan.diff](hooks/3-parking-plan.diff) | `Fleet/parking.py` | `plan()` adds `lot_sites.lot_bays(...)` after the hill and survey cars. It refuses a stale `bays.json` |

`check.py` needs no change: it already allows any street after the hill cars.

## Order

1. The queue ahead of this one merged: #407 (edge houses), then #411 (city tree trunks).
2. Apply the three diffs. `street.py` hunk 2 is four lines; if #384 moved the context, redo it by hand.
3. `python3 -B unity/Tools/Fleet/Lots/lots.py --write` (the placer reads the new tree, fixture and house collisions) and commit `bays.json`.
4. `python3 -B unity/Tools/Fleet/build.py`, then `python3 -B unity/Tools/Smichov/street.py`, then `python3 -B unity/Tools/Fleet/check.py`.
5. Fleet README: the count, the section number and the new `Lots` paragraph.
6. The same checks as for any Fleet change: `dotnet run --project unity/Checks/Packs -c Release`, `Route`, `Tram`, `Crowd`; `python3 -B unity/Tools/Smichov/check_ground_seams.py`.

Order matters in step 3: `build.py` rewrites `fleet-collisions.json`, and `lots.py` reads it as the existing cars (less the lot bays already in `bays.json`).

## Dry run result (scratch copy of #397, not committed)

- `build.py`: 121 sites, `Parked.bytes` 105 batches, 793,618 triangles, 12.5 MB (was 8.4 MB).
- `street.py`: Ground 164,163 triangles, 13,023 obstacles; all five paving layers within 0.4 m² of their layer area.
- `check.py`: 121 collision boxes in PG01, minimum gap to GT line 1.305 m, to tracks 2.351 m, 484 tyre contacts, peak compression 1.21 mm.
- 41 lot bays: the 42 on `main` minus one lost to a #397 design car. One #397 design car on Křížová dropped because the kerb moved (see README).
- `check_ground_seams.py` on the rebaked Ground: 7,858 seam vertices, largest gap 0.004 mm, PASS.
- Not run: the .NET checks (no dotnet in this cloud session), Unity, the PC. Lot sections are split to 12 cars each, because 30 cars in one section overflowed a 65,535-vertex `Trim` batch (`coach.py` raises).

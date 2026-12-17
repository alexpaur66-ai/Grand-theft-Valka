# ReturnParking (tasks 485–487)

Parked cars and one empty playable lay-by on the new Anděl return street. The row sits on the right-hand kerb of Jindřicha Plachty, where OpenStreetMap maps separate parallel street-side parking areas in the purple Prague parking zone. Every other stretch of the 652 m route is left empty; the table below says why.

Nothing outside this folder is changed. `install.py` is the integration for the integrator. Unity was not run.

## Pinned inputs

| Input | Pin | Read as |
| --- | --- | --- |
| Route, road and footway polygons, junction extents | #324 `9d8869cf7558a31d6b1a91f5b93f890b7fb83f3c` (`AndelReturn/contract.json`, `prototype.geojson`) | `git show`, SHA-256 checked in `pinned.py` |
| Zebras | #334 `f3c67f2ea44784c10e17d8f91984ce1664ec8988` (`ReturnMarkings/layout.json`) | same |
| Parking evidence | `osm-parking.json`, OSM API map boxes used by #324, retrieved 2026-12-17 | committed, made by `fetch_osm.py` |

The ground is not pinned: the scratch placement check below uses main's ground (`geometry.elevation`), because the #336 regrade is not installed. Rerun `parking.py` after that rebake.

## Run

From the repository root, Python 3 with NumPy and Shapely:

```sh
python3 -I -B unity/Tools/Smichov/ReturnParking/return_parking.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/ReturnParking -p 'test_*.py'
python3 -I unity/Tools/Smichov/ReturnParking/fetch_osm.py      # refresh the OSM evidence (network)
```

`return_parking.py` without `--check` rewrites `layout.json`, `picks.csv` and `results.json` (about 2 s).

## Evidence and decisions

Map data © OpenStreetMap contributors, ODbL 1.0. Route ways: Staropramenná (106483723) and Jindřicha Plachty (25919746) carry `parking:both=separate`; Na Bělidle, Vrázova, Svornosti and Nádražní carry no `parking:*` tag. No `highway=service` way lies within 12 m of the route. Areas within 4.5 m of the centreline (`layout.json` → `evidence`):

| Decision | Areas |
| --- | ---: |
| Used: parallel, street-side, purple zone, Jindřicha Plachty | 4 |
| Supported but left empty (untagged zone, or another street) | 6 |
| Refused: diagonal or perpendicular bays reach into what the route builds as footway | 8 |
| Refused: under 5 m² on the route road | 2 |

None of the used areas carries `access=private`, `no` or `customers`. The zone colour is taken as tagged (`parking:zone=purple`); no sign was checked. The six untagged-zone parallel areas (Na Bělidle, Staropramenná, the west end of Jindřicha Plachty) could take cars too; they are left empty so the row stays small and only uses the best-evidenced kerb.

## Result

11 static cars in two staggered groups, stations 352–417 m and 471–508 m on the right kerb, using the four Fleet bodies (hatch, saloon, estate, crossover) and their envelopes from `Fleet/parking.py`. One bay is left empty as the lay-by.

| Check | Result |
| --- | --- |
| All car envelopes inside the #324 road polygon | yes |
| Clear of every #324 junction extent + 5 m, #334 zebra + 5 m, and 12 m from both joins | yes |
| Closest two parked cars | 1.553 m (Fleet rule ≥ 0.94 m) |
| Free carriageway beside each car (to the far kerb) | 3.751–3.953 m |
| Free lane centre relative to the route centreline | 0.920–1.025 m away from the parked side |
| Closest parked box to the route centreline | 0.851 m |
| Zebra 1511563738 used by 479–481 (s 450.60–454.20) | nearest cars at s 417.44 and 471.19 |

**For 476 (traffic):** with the row in place, a traffic lane on Jindřicha Plachty between s 349 and 511 should be centred about 1.0 m left of the route centreline (per-car values: `layout.json` → `cars[].lane_centre_offset_m`, positive towards the parked side).

### Lay-by, all three player cars

Lay-by in OSM area 1425264147 (purple), s 361.44–367.58, between parked cars at s 358.36 and 370.66; the clear kerb between their bodies is about 7.9 m. Player car pose at the kerb: (320.948, −145.933), yaw −96.127°, 0.115 m from the kerb.

| | GT | Crossover | Saloon |
| --- | ---: | ---: | ---: |
| Body gap to the parked neighbours | 1.685 m | 1.685 m | 1.655 m |
| Driver and passenger exits (port of `WalkModel.FindExit`, 0.28 m square): passage and escape | both | both | both |
| Walk back from the footway to the kerb-side door | 0.60 m, clear | 0.60 m, clear | 0.60 m, clear |
| Reverse-in manoeuvre found (two full-lock arcs) | yes | yes | yes |
| ... smallest gap to a parked car / to the kerb | 0.238 / 0.053 m | 0.098 / 0.156 m | 0.447 / 0.271 m |
| ... turning radius used | 3.352 m | 3.205 m | 6.115 m |
| Remembered parking: car box ≥ 0.25 m from obstacles | yes | yes | yes |
| Map edge distance today (East 336) / with East 408 | 15.05 / 87.05 m (≥ 10 m recovery inset) | same | same |

The manoeuvre is a kinematic bicycle model at walking pace with steering locks from `DriveModel` (GT and crossover 0.637 rad; saloon rack lock from its 24° inner lock), sampled every 0.2 m of travel. It is not the production drive model and no driver drove it. The crossover's 0.098 m is the tightest margin.

### Production placement check (scratch)

On a scratch copy of main `6f03d24` with the #324 installer and then this installer applied, `python3 unity/Tools/Fleet/parking.py` places 83 cars instead of 72; the 11 new rows are this row, and each passes the production rules: inside baked-layer asphalt with 4 cm margin, outside the exclusion set (crossings, furniture, foliage, distance and fixture collisions), ≥ 0.94 m from every other car, and the grade and tyre-travel limits in `Bay.suspend()` on main's ground. `git diff --check` was clean; the installer refuses a second run and CRLF.

## Integration (`install.py`)

Two anchored edits to `unity/Tools/Fleet/parking.py`, each must match once: a new `return_bays()` before `def plan():`, and one call after the `hill_bays` line. Order:

```sh
python3 -I unity/Tools/Smichov/AndelReturn/install.py --apply      # #324 first
python3 -I unity/Tools/Smichov/ReturnParking/install.py --apply
python3 unity/Tools/Fleet/parking.py                               # expect 83 placements
python3 unity/Tools/Fleet/build.py                                 # shared rebake: integrator
```

The cars join the static parked pack in their own mesh section, so they have no per-frame code and nothing to record for F9 replay (same as the existing 72).

## Design values (not measurements)

Bay pitch 6.15 m and kerb inset 0.115 m (both from `Fleet/parking.py`), junction and zebra setback 5 m, join setback 12 m, minimum free lane 3.0 m, occupancy pattern `x.x` per area, body order hatch → saloon → estate → crossover.

## Not done or not verified

- Unity and the compiled `ParkingSafety` / `WalkModel` were not run; exits and remembered-parking rules are Python ports of the C# logic read at `6f03d24`. Moving traffic and residents (part of `ParkingSafety.Check`) were not included.
- Heights: `Bay.suspend()` used main's ground, not the #336 regrade. Rerun after the ground rebake.
- No street-side signs, parking machines, kerb paint or real kerb positions were checked; the row follows the #324 road polygon, not the real kerb.
- No render or plan image.
- Driveways and garage entrances are only excluded if mapped as `highway=service` (none near the route) or present in the production exclusion set.

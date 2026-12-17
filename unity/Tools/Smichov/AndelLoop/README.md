# Na Bělidle to Lidická through Staropramenná (tasks 407–409)

![Plan: new road dark, cobble brown, footway light, shipped paving grey, building outlines red, replay A green, replay B blue](plan.png)

A prototype that joins two open ends of the playable network east of Anděl. Na Bělidle, cut at (145.02, −38.02), continues 79.7 m east to Staropramenná, 62.2 m north to Lidická, and the two Lidická carriageways, cut at (147.52, 26.16) and (146.95, 29.42), continue 70.7–70.8 m east to the same junction. New files only; nothing is installed, baked or run in Unity.

## Why this connection

Both ends named in the task were read from [DriveLinks/dead-ends.csv](../DriveLinks/dead-ends.csv) and an OSM API extract (retrieved 2026-12-17 07:27 UTC).

- **náměstí 14. října** (cut at (83.33, 124.66)) is way 4641269, `oneway=yes` eastbound out of the network. It continues east as 4890144, also eastbound. The only street meeting it within the extract, Preslova 4415016, is one-way **into** the square from the south. No legal return to a drivable street exists within about 300 m, so this end stays an exit.
- **Na Bělidle** (cut at (145.02, −38.02)) is way 608944896, `oneway=yes`, node order west → east, `surface=sett`. Note: the shipped [roads.json](../data/roads.json) stores this piece east → west; the README there warns that merged tile geometry can reverse directions. The OSM way is the reference here.
- **Staropramenná** 4415017 between the two junctions has no `oneway` tag (two-way), `surface=asphalt`, `maxspeed=30`.
- **Lidická** east of the old ends: eastbound 992638336 is `highway=service`, `access=destination`, shared with the tram; westbound 992638337 is `highway=busway`, `access=no`. The shipped game already drives both west of the old ends.
- No turn restriction relation in the extract uses either junction node (25675223, 4696980789).

**Legality, stated plainly:** each leg is a mapped public street, and Na Bělidle east → Staropramenná north → Lidická is legal. Closing the loop back to Anděl needs one leg that is not legal for private cars in either direction: west on the Lidická busway (`access=no`), or west on Na Bělidle against `oneway=yes`. The game already treats the Lidická busway as drivable west of the old end, so replay A uses that. This was the shortest evidenced connection; a fully legal loop would need streets further east, outside the task's short-loop scope.

## Run

Python 3 with NumPy, Shapely 2.1+ and Pillow (plan only). From the repository root:

```sh
python3 -B unity/Tools/Smichov/AndelLoop/loop.py --out /tmp     # loop.json, junctions.csv, /tmp/AndelLoop.bytes
python3 -B unity/Tools/Smichov/AndelLoop/loop.py --check
python3 -B unity/Tools/Smichov/AndelLoop/replay.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/AndelLoop -p 'test_*.py'
python3 -B unity/Tools/Smichov/AndelLoop/plan.py
```

Refresh inputs (optional): `fetch_osm.py map.osm` clips a raw API download to `osm-snapshot.json` (12 highway ways, 67 building outlines, 605 nodes; tags limited to an allowlist, no contributor or changeset fields). `loop.py --lidar PRAH72.zip` refreshes `profile.csv`; it also needs laspy, lazrs, pyproj and scipy. The PRAH72 archive used (https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH72.zip) had SHA-256 `884f80733b65019264ac5499a33235a18dbde016f47508fad0e02a6cfef8907c`.

## What it builds (`loop.json`)

| | Value | Kind |
| --- | ---: | --- |
| New road / cobble / footway area | 1,432.1 / 488.0 / 618.2 m² | from OSM lines and the `surfaces.width()` rule |
| Half-widths | Na Bělidle 2.90, Staropramenná 3.15, Lidická 2.12 each plus a 1.43 m tram ribbon | design (same rule as the shipped street) |
| Junction corners | filled with a 4 m closing radius | design |
| Footway | 1.38 m raised strip (+0.14 m), stopped 0.258 m from mapped walls | design, as DriveLinks |
| Mesh | 263 asphalt, 166 cobble, 747 footway triangles; PG01 pack 16,202 B | generated |
| Collision | 22 oriented boxes around building outlines within 6 m of the paving | from OSM outlines (minimum rotated rectangles, conservative) |
| Road to nearest building outline | 1.593 m; overlap 0 m² | measured on OSM outlines |
| Road to nearest shipped Ground.bytes obstacle | 1.732 m (219 boxes within 30 m) | measured |

Grades from the lidar profile, smoothed over 15 m and tilted so every leg meets the shipped pavement at the three old ends and the other legs at each junction (largest tilt 0.321 m):

| Leg | Length | Rise | Max grade |
| --- | ---: | ---: | ---: |
| Na Bělidle | 79.67 m | −1.163 m | 2.43 % |
| Staropramenná | 62.17 m | +1.802 m | 3.75 % |
| Lidická eastbound | 70.72 m | +0.300 m | 1.66 % |
| Lidická westbound | 70.80 m | −0.404 m | 1.64 % |

Junction heights are in [junctions.csv](junctions.csv). The design profile sits 0.79–1.78 m (mean per leg) and up to 2.03 m below the shipped district grade (`geometry.elevation`) along these legs (`design_minus_district_grade_m`).

## Replay (`replay.json`)

A kinematic replay, **not** the production DriveModel: rear-axle bicycle with pure-pursuit steering, the DriveModel wheelbases (GT 2.48 m, crossover 2.372 m), its speed-dependent full lock (`DriveModel.cs:187`) and the 2.04 × 4.24 m body-with-mirrors box from DriveLinks/Replay. Speed up to 30 km/h (mapped `maxspeed`), slowed for curvature at 3 m/s². Each route starts and ends 12 m inside the shipped street. Two-way Staropramenná is driven 1.5 m right of the centreline.

- **A** in at Na Bělidle, north on Staropramenná, west on the Lidická busway: 237.6 m.
- **B** in at Lidická eastbound, south on Staropramenná, west on Na Bělidle (against its one-way): 232.5 m.

All 12 runs (2 routes × 2 cars × 30/60/144 Hz) finish with 0 m² of body off the paving. Smallest body-to-paving-edge margin: A 0.081–0.109 m (the left turn onto Lidická), B 0.448–0.453 m. Smallest body-to-building-box margin: A 2.04 m, B 3.60 m. Peak steering used: A 54 % of available lock, B 92 % (the right turn into Na Bělidle).

## Integration (`install.py`, not applied)

One anchored edit in `Smichov/surfaces.py` chains `AndelLoop.loop.extend()` after the DriveLinks extension. Dry run by default; the anchor must match exactly once; CRLF and a second install are refused. On a scratch copy of `73f4963` it applied, `git diff --check` passed and `surfaces.py` gave road 135,126 m² (main 133,746), stone 1,122 m² (main 634), sidewalk 175,334 m² (main 174,780), all valid, 0 m of route uncovered.

Still needed before shipping:

- Heights: `street.py` meshes with `geometry.elevation()`, which is up to 2 m above the design profile here. Carry `profile.csv` into the terrain the way DriveLinks/terrain.py did, then rebake Ground, street and everything after it in the [bake order](../README.md). The standalone `AndelLoop.bytes` already uses the design heights.
- Production replay: run the compiled drive model through both ends (DriveLinks/Replay pattern) after the rebake.
- Join at Na Bělidle: OSM says `sett` from the old end onward, while the shipped end is asphalt, so the surface changes at the old cap.
- Buildings, walls, gates, parked cars, tram overhead poles, lamp posts and signs along the new legs are not modelled; collision boxes are building outlines only.

## Unverified

- Signs, turn restrictions on the ground, clearances, kerb heights, footway widths and parking were not surveyed; only OSM tags were read.
- Whether the Lidická busway section has a physical barrier.
- DMR 5G has 133–291 ground points per leg within the 30 m margin (urban gaps), so the profile is coarse.

No Unity editor or player run.

## Sources and licences

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `osm-snapshot.json` and everything derived from it (`loop.json`, `junctions.csv`, `replay.json`, `plan.png`, the pack).
- Terrain: ČÚZK DMR 5G, sheet PRAH72 (Atom feed, sheet updated 2026-01-19): `profile.csv`.

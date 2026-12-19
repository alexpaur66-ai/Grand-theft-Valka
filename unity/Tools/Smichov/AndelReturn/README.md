# Legal car return from Na Bělidle (tasks 449–451)

![Plan: grey shipped streets, green best legal return, blue and orange alternatives, black dot the Na Bělidle cut, squares sign marks, red rings the two illegal short joins on Lidická](plan.png)

A routing and access study for the Na Bělidle open end east of Anděl, and a plan prototype of the shortest legal way back into the playable network. It follows #314 (`agent/407-andel-loop`, pinned head `ee658863a4630197b5897e8faf58e9cee360ff59`), which joined Na Bělidle to Lidická but could only close the loop over the Lidická busway or against Na Bělidle's one-way. #314 is not edited; this folder only reads its README. New files only; nothing is installed, baked or run in Unity.

## Result

From the Na Bělidle cut (145.02, −38.02), with busways, `access=no/private` and destination-only ways excluded for through travel, and all 13 turn restrictions in the extract applied:

| Rank | New road | Route (OSM way) | Rejoins shipped street at | New junctions | Lidar max grade |
| ---: | ---: | --- | --- | ---: | ---: |
| 1 | 652.3 m | Na Bělidle east 79.7 (608944896) → Staropramenná south 69.7 (106483723) → Vrázova east 113.7 (27112458) → Svornosti south 66.9 (27889955) → Jindřicha Plachty west 270.4 (25919746) → Nádražní north 6.7 + 45.3 (1122408692, 57403672) | Nádražní stub (72.68, −131.81) | 7 | 3.22 % |
| 2 | 720.8 m | same to Jindřicha Plachty, then Bozděchova west 134.3 (92678455) | Bozděchova (−29.79, −198.98) | 6 | 3.20 % |
| 3 | 985.2 m | same to Jindřicha Plachty, then Nádražní south and Za Ženskými domovy west | Za Ženskými domovy (22.13, −413.47) | 15 | 3.21 % |

Allowing destination-only ways gives the same three routes. Ground along route 1 (DMR 5G, 2 m stations, 15 m smoothing): 191.92 m at the cut, 190.59–194.62 m, 194.16 m at the join.

Why the short returns fail (`routes.json` → `rejected`, each relaxing one rule only):

- **Lidická busway west** (992638337, `highway=busway`, `access=no`): 214.6 m via Staropramenná north. Not legal for a private car.
- **Lidická service way west** (992638336, `oneway=yes` eastbound, `access=destination`): 211.8 m. Against the one-way.
- **Turn restrictions** change nothing; relaxing them gives route 1 again.
- **Staropramenná straight south** to Jindřicha Plachty is blocked: way 27889956 between Jindřicha Plachty and Vrázova is `oneway=yes` northbound, which is why route 1 goes round the Vrázova–Svornosti block.
- **náměstí 14. října** was already ruled out in #314 (one-way out of the network).

So a short legal connection is not available in the mapped data. Route 1 is the measured alternative: legal, through public residential streets and one secondary street (Svornosti), entering the shipped Nádražní stub northbound in the direction of its own one-way.

## Cost of route 1 (`study.json`)

| | Value | Kind |
| --- | ---: | --- |
| New road / of it stone / footway | 3,850.5 / 461.9 / 1,797.3 m² | OSM lines with the `surfaces.width()` rule; stone where OSM says `surface=sett` (Na Bělidle) |
| Share inside the 150 m district corridor | 0.0 | measured against `data/route.csv` |
| Shipped houses touched or within 1 m | 0 | `data/buildings.json` |
| Shipped houses within 15 m | 3 | only at the two ends |
| Join at Na Bělidle | gap 0.055 m, axis 0.0°, overlap 6.3 m² | measured against the shipped line |
| Join at Nádražní | gap 0.608 m, axis 0.1°, overlap 3.9 m² | measured against the shipped line |

The whole stretch lies outside the district the game builds (corridor share 0.0), so there are no shipped houses, terrain detail or collisions along it today. That is the main cost: about 650 m of new street frontage on four blocks, not just paving.

The new junctions (OSM nodes where another mapped road meets) are listed with coordinates in `study.json`; the last one, at (88.52, −181.03), also meets a busway and Bozděchova. `street_samples` names the nearest shipped street of the same OSM class for each leg as a look to copy; Svornosti's nearest secondary sample is Ostrovského, 417 m away.

## Marks (`marks.csv`)

One-way entry points for each one-way leg of route 1, and at the Staropramenná–Lidická corner (node 4696980789, (217.50, 36.37)) a busway no-cars mark for 992638337 and a destination-only mark for 992638336. Sign types and placement are design suggestions from the tags, not a survey of the real signs.

## Run

Python 3 with NumPy and Shapely 2.x; Pillow for the plan. From the repository root:

```sh
python3 -B unity/Tools/Smichov/AndelReturn/route.py --check
python3 -B unity/Tools/Smichov/AndelReturn/study.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/AndelReturn -p 'test_*.py'
python3 -B unity/Tools/Smichov/AndelReturn/plan.py
python3 -B unity/Tools/Smichov/AndelReturn/contract.py --check
python3 -B unity/Tools/Smichov/AndelReturn/partition.py
```

Refresh inputs (optional): download the two API boxes named in `fetch_osm.py`, then `python3 -I fetch_osm.py south.osm north.osm` (keeps 241 highway ways, 13 restriction relations and 831 nodes; tags limited to an allowlist, no contributor or changeset fields). `study.py --lidar PRAH72.zip` refreshes `profile.csv` and needs laspy, lazrs, pyproj and scipy. The PRAH72 archive used had SHA-256 `884f80733b65019264ac5499a33235a18dbde016f47508fad0e02a6cfef8907c` (same file as #314).

## Graph rules (`route.py`)

- Car access: `highway=busway` is closed unless a car tag opens it; `access`/`vehicle`/`motor_vehicle`/`motorcar` of `no`, `private`, `delivery` and similar close a way; `destination` marks it destination-only; `service=driveway/parking_aisle` is skipped.
- Direction: `oneway=yes/true/1`, `-1`, and roundabouts.
- Turns: `no_*` and `only_*` relations with a single via node; an `except` that names `motorcar` or `motor_vehicle` exempts cars. No U-turn on the spot.
- Re-entry: a legal edge whose last ≥4 m lie within 1.5 m of a drivable `roads.json` line (same filter as DriveLinks `dead_ends()`), at least 6 m past the cut. Re-entries within 15 m of each other count as one place.

## Route contract (`contract.json`)

`contract.py` writes the pinned route for the 452–472 groups: centreline, per leg the OSM way, stations, end points, carriageway half-width (shipped width rule), footway shoulder 1.38 m, kerb rise 0.14 m, lidar height range and the largest 15 m-smoothed grade; per junction the OSM node, station and the extent (bounds) of new carriageway within 15 m of it; both joins; the street tiles and kerb groups the bake cuts from the extension; the bake envelope; source credits and SHA-256 of every pinned input. Frame: game metres from Anděl, +X east, +Z north, +Y up; `lidar_m` is height above sea level (Bpv). Read it rather than copying values. `python3 -B contract.py --check` (also a unit test) fails if any pinned file changes.

**The bake envelope cuts the route.** `street.py` only tiles `surfaces.OUTER` = (−432, −2160, 336, 192). Svornosti and the Vrázova and Jindřicha Plachty corners reach x = 359.12, so 627.5 m² of road and 252.8 m² of footway lie east of x = 336. `study.extend()` clips to the envelope so the partition and the area audit stay valid, which leaves the carriageway open at x = 336 between Vrázova and Jindřicha Plachty. Closing it needs OUTER (a shared constant read by `street.py`, `atlas.py`, `lightmap.py` and `fixtures.py`) moved to at least x = 528 (the next 192 m tile) plus terrain there; that is the integrator's and 452's call, not done here.

## Surface partition (`partition.py`, `partition.json`)

Review case 2 (Codex, `study.py:328`): the old `extend()` kept all of the shipped asphalt while adding the Na Bělidle setts, so 12.967 m² was asphalt and stone at once around the old end cap. Now the new setts are cut out of the old asphalt as well as the new carriageway, and the slivers that snapping two differences leaves (0.111 m² of carriageway with no material) go to the asphalt. Against the shipped layers (`surfaces.district()` plus the DriveLinks corridor): no pair of the five materials gains any overlap, road = asphalt ∪ stone exactly, and no covered area is lost (`partition.json`).

## Street bake (`install.py`, not applied; `bake.json`)

Review case 1 (Codex, `install.py:23`): `street.py` cut only the two DriveLinks tiles at Z −1392 from the extended layers, so none of the return was triangulated; reproduced on a scratch copy with the `9ee85cd` installer: the area audit stops with `ValueError: asphalt`. The installer now makes one edit in `surfaces.py` (as before, either main's line or #314's) and five one-line edits in `street.py`, each of which must match exactly once or nothing is written:

| `street.py` anchor (exact line) | becomes |
| --- | --- |
| `from DriveLinks import corridor, planting` | same, plus `from AndelReturn import study as andel_return` |
| `local = layers if corridor.active(tile) else original` | `local = andel_return.tile_layers(tile, layers, original, corridor.active(tile))` |
| `if (group in (-108, -107)) != connector:` | `if not andel_return.kerb_drawn(group, connector):` |
| `kerbs(meshes,layers['road'],openings,connector=True)` | the same call on `andel_return.base_layers(layers)['road']`, then `kerbs(meshes,layers['road'],openings,connector=andel_return.kerb_groups())` |
| `add_markings(meshes,ground[:street_groups],layers)` | `add_markings(meshes,ground[:street_groups],andel_return.base_layers(layers))` |

Tiles whose box touches the new road or footway, including tiles that only share a seam with it (0.05 m), are cut from the extended layers: (−48, −240), (144, −240), (−48, −48), (144, −48). These are exactly the tiles whose layers change. DriveLinks tiles, the −108/−107 kerbs and the markings keep the layers `extend()` was given, so they stay as shipped. Kerb groups −1 and 99 are drawn from the extended road, which removes the old kerb across the Na Bělidle cap.

Run on two scratch copies of this branch (one without, one with the installer), `python3 -B unity/Tools/Smichov/street.py`, then `python3 -B bake_compare.py BASE/unity/Assets/PragueDrive/Resources/Smichov INST/...` (`bake.json`). The run without the installer reproduced the committed `Street.bytes` and `Ground.bytes` byte for byte. With it:

- Area audit passes: asphalt 135,850 m², stone 1,096 m², sidewalk 176,247 m², grass 1,489,997 m²; discrepancies 0.28 / −0.06 / 0.42 / −0.48 m² (tolerance ≥ 1 m²).
- Street.bytes 244 → 248 batches, 439,722 → 448,901 triangles. Added: `asphalt 144 -240`, `sidewalk 144 -240`, `stone 144 -48`, `Granite 99`. Changed: the tile batches of the four tiles above, `Granite -1` and `Rail -1` (the rails lying on a changed ground tile take its normals; same positions). 37 Paint/Rail batches and `Andel zebra` hold the same triangles in a different order (the projection tree is built over the new ground list). Every other batch is byte-identical, including `Granite -108` and the Z −1392 tiles.
- Ground.bytes 153 → 156 groups (144 unchanged), 164,119 → 165,966 triangles, obstacles byte-identical.
- Seams inside the four tiles: no vertical step between coincident open-edge vertices other than the 0.14 m kerb rise is larger than on main (worst 0.108 m at (6.0, −10.7), the same point and value without the installer).

Composes with 452–454: its `ReturnGrade/install.py` (branch `agent/452-return-grade`) edits only `geometry.py`, which this installer does not touch, so they apply in either order. The bake needs scipy (DriveLinks terrain); I used one installed outside the repository.

Still needed before shipping: the OUTER decision above; terrain, houses and collisions for the four blocks outside the district; heights carried from `profile.csv` into the terrain (452); a production drive replay through both ends after the rebake; and a call on whether #314's Lidická apron stays drivable without navigation. #314's own installer has the same tile-selection gap (its tiles are not selected either).

## Unverified, field checks needed

- Real signs, the Lidická busway's physical barriers, kerb heights, footway widths, parking, lane markings and the Na Bělidle surface change at the old cap. Only OSM tags were read.
- Whether the turn into Nádražní northbound at (88.52, −181.03) is signed as allowed; OSM has no restriction there.
- Widths are the shipped width rule, not measured.

No Unity editor or player run. No production drive replay.

## Sources and licences

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `osm-snapshot.json` and everything derived from it (`routes.json`, `study.json`, `marks.csv`, `prototype.geojson`, `plan.png`). Retrieved from the OSM API on 2026-12-17 07:47 UTC.
- Terrain: ČÚZK DMR 5G, sheet PRAH72 (Atom feed, sheet updated 2026-01-19): `profile.csv`. The feed's rights statement reads "žádné podmínky neplatí" (no conditions apply); credit ČÚZK.
- Use of the geometry in the game: the road, footway and stone polygons derive from the OSM snapshot and so stay under ODbL 1.0 with the OpenStreetMap credit, like the rest of the district (`data/SOURCES.md`); heights from DMR 5G carry no conditions per the feed.
- Shipped district data (`data/roads.json`, `data/buildings.json`, `data/route.csv`) is read, not changed.

# Edge houses: footprints past the edge of the refined hill streets

Packet 11 of the studio plan. Saša approved Na Konvářce 1/1753 and 2/1732 on 2026-12-19 15:35 and gave the standing rule that houses just past the edge of a refined street are added without asking.

**State:** baked. `apply` ran, and Houses, Ground, Distance, Foliage, SouthGardens and the Na Konvářce frontage tables were rebaked from it (see [What was baked](#what-was-baked)). Foliage, Terminal and gardens are the places where it is not fully consistent; the list is below.

## What the survey found

18 OSM building ways within 120 m of Pod Závěrkou or Na Konvářce are not in `Smichov/data/buildings.json`. They are not all missing from the game: 11 of them are already drawn as low-detail outer blocks (`Architecture/distance-sites.json`, built by `Architecture/distance.py`), which is how Na Konvářce 1 and 2 are in the game today. [targets.csv](targets.csv) gives the action and the reason per way.

| Action | Count | Meaning |
| --- | --- | --- |
| promote | 5 | Outer block today, becomes a full house: Na Konvářce 1/1753 (50215347), 2/1732 (50215353), the garage 6 m from Na Konvářce 3 (50215343), a house 60 m east (50215352), a garage (1375645468) |
| new | 3 | In no pack today: garages 50215351, 380929339, 1375645469 (east cluster) |
| hold | 5 | Not made here, reason in targets.csv: 1575348257 and 1575348258 (new 2026 garages, 28–30 % of each lies on game paving of Pod Děvínem), 1575468787 (a plant stands in it and the foliage generator then fails), 28568820 (7,873 m², unknown what it is), 50215296 (see below) |
| stay | 5 | South of the ground edge at z −2160, remain outer blocks: 50215345, 50215340, 50215341, 50215354, 50215355 |

That is 8 records in [edge-houses.json](edge-houses.json), in the exact shape of `buildings.json` (id = 2^45 + OSM way, counter-clockwise open ring, 1 mm). Two notes:

- **50215296** (a 336 m² block of 9 flats, 76 m east of the street) is held, though it is the easy case for the generator. Its pad would move the terrain by up to 2.75 m over about 2,800 m² and the sample points of Křížová and one sidewalk by 1.3–1.4 m. Whether the road mesh follows that terrain is unknown, so it needs a road-grade decision. Change its action to `promote` in targets.csv to take it.
- **50215343** (garage by Na Konvářce 3) becomes a house record, but its measured top is skipped: the 5.8 m model top sits on a loose outline (IoU 0.70) and the generator refuses it ("1 storeys of 5.80 m").

## Heights

[edge-tops.csv](edge-tops.csv) comes from `edge_tops.py`, the HillHeights method (Budovy 3D sheet 7-3 over lidar sheet PRAH73) on the 8 records: 4 leads (2 high, 2 medium), 4 held. `--check` reproduces it. Three leads are in `model-heights.csv`, in the same format as batches 1 to 3:

| House | Top / eave above median ground | Confidence | Tile height before |
| --- | --- | --- | --- |
| Na Konvářce 1/1753 (way 50215347) | 13.1 / 8.6 m | high | 5.0 m |
| Na Konvářce 2/1732 (way 50215353) | 15.0 / 11.1 m | high | 5.0 m |
| way 50215352 | 11.1 / 6.9 m | medium (loose outline) | 5.0 m |

[Heights batch 3 (#379)](../../HillHeights/) measures 50215347 and 50215353 as outer blocks: 12.9 / 8.5 m and 15.0 / 11.2 m, medium. This table differs by 0.2 m, because it uses the full OSM outline instead of the outer block's recessed one. Held garages (no model building, low roof cover, roof under 2 m) keep the generator's garage height. The measured heights need the terrain pad: without it Na Konvářce 1 fails the generator's storey rule ("2 storeys of 4.62 m"), because the lidar ground sits about 2 m from the radar surface there. All measured heights are leads, not verified houses.

## Commands

```sh
python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py check --clearance
python3 -I -m unittest discover -s unity/Tools/Smichov/EdgeHouses -p 'test_*.py'
python3 -I unity/Tools/Smichov/EdgeHouses/edge_tops.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check
```

`check` rebuilds the records from `osm-ways.json` and compares them byte for byte, then tests the rules: ids not yet in buildings.json (or all of them after apply), counter-clockwise valid outlines inside the ground rectangle, promote rows really are outer blocks with an outline within 1 m, stay rows really cross or lie outside the edge, no overlap. `--clearance` also reads `Ground.bytes` and tests paving, houses, fixture and foliage boxes (the test the outer blocks passed). To refresh the OSM data delete `osm-ways.json` and run `fetch` (network), then `build`.

## What was baked

`apply` appends the 8 records to the end of `data/buildings.json`, adds the 3 rows to `data/model-heights.csv`, and does not touch `distance-sites.json`. Two things are deliberate and both come from tests that pin the order of Ground rows by index (`check_route_heights.py`, `DriveLinks/Verge/check.py`, `LinkFurniture`):

- The house walls are the last rows of `Ground.bytes` (`street.py`, `EDGE_HOUSES`), not among the building walls, so no earlier row moves.
- The five promoted blocks stay in `Architecture/distance-sites.json`, so their wall rows in `distance-collisions.json` stay. `promoted.json` lists them; `distance.py` does not draw them and `distance_map.py` skips the "no house there" test for them. Removing them (the first try) renumbered every later row.

Then, on main with #379, #384, #395 merged:

```sh
python3 unity/Tools/Smichov/EdgeHouses/edge_houses.py apply
python3 unity/Tools/Smichov/buildings.py --mesh-only      # Houses.bytes
python3 unity/Tools/Smichov/street.py                     # Ground.bytes, Street.bytes
python3 unity/Tools/Architecture/distance.py --linked     # Distance.bytes
python3 unity/Tools/Smichov/foliage.py                    # Foliage.bytes, foliage-collisions.json (2 trunks removed, 3 added near z -2100 to -2140)
python3 unity/Tools/Smichov/SouthGardens/build.py         # SouthGardens.bytes and report
python3 unity/Tools/Smichov/Konvarce/frontage.py          # gaps.csv, samples.csv
python3 unity/Tools/Smichov/street.py && python3 unity/Tools/Architecture/distance.py --linked
```

Why more than Houses: `data/buildings.json` also feeds `geometry.elevation()`, which flattens terrain around a footprint on a steep site. With the final 8 records the terrain changes by up to 2.04 m, on 1,213 cells (about 4,850 m²) by more than 1 cm: 1.98 m at Na Konvářce 1, 2.04 m at Na Konvářce 2, 1.92 m at way 50215352. The garages change nothing.

| Result | main before | after |
| --- | --- | --- |
| Footprints in the Houses bake | 631 | 639 |
| Houses.bytes | 627,528 triangles, 124 batches | 628,493 triangles, 127 batches |
| Distance.bytes | 190,851 triangles | 190,303 triangles (five blocks not drawn) |
| foliage-collisions rows | 2,216 | 2,217 |

## Checks, compared with a rebaked main

Same commands on main (with Ground rebaked there, since main's Ground.bytes is stale after #395) and on this branch. They match except as listed.

- Pass here and on main: `buildings.py --check --mesh-only`, `check_massing.py`, `check_model_heights.py`, `check_ground_seams.py`, `check_garden_frontages.py`, `distance.py --check --linked`, `foliage.py --check-ground`, `grading.py --check`, `banks.py --check`, `Fleet/check.py`, `Konvarce/layer.py --check --report`, `Konvarce/frontage.py --check`, `SouthGardens/build.py --check`, `check_hill_footway.py`, `check_wire_seams.py`, Domovy checks, `probe_positions.py`, `check_survey.py`, the Konvarce, SouthCourt, DomovyLife, HillFurniture and MotorPool unit tests, and this folder's 12 tests.
- **Fail on main as well, unchanged here:** `check_route_heights.py` (the pinned prefix at row 13,106 moves with #395's two locker rows; all earlier pins pass here), `gardens.py --check-ground`, `details.py --check`, `fixtures.py --check` (needs the DejaVu font), `Terminal/build.py --check`, the SouthGardens unit tests.
- **Fails only here: `check_konvarce_grade.py`** (one assertion, the garden-tree stem against the ground under it). The terrain under four Terminal objects at the road end beside Na Konvářce 1 and 2 moved by 0.5–1.0 m and `Terminal.bytes` was baked on the old terrain. Rebaking Terminal here also changes `terminal-collisions.json` (154 → 142 rows, because main's Terminal check already fails) and breaks the pinned prefix, so I left Terminal alone. It needs its own pass; until then up to four objects there can sit about 1 m off the ground.
- Not run: `fixtures.py` (font), `gardens.py`, `details.py`, the Domovy and later bakes of the README list; not compiled in Unity.

## Not done

- The ten ways marked hold or stay are not modelled.
- No façade survey of these houses: the generator invents doors, windows and roofs from its seeded rules. A few have open photos (see street-survey/na-konvarce.md); none of that is used here.
- Not compiled in Unity.

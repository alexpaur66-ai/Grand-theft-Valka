# Edge houses: footprints past the edge of the refined hill streets

Packet 11 of the studio plan. Saša approved Na Konvářce 1/1753 and 2/1732 on 2026-12-19 15:35 and gave the standing rule that houses just past the edge of a refined street are added without asking.

**State:** data and generator step are ready and tested here. Nothing in `data/`, `Architecture/` or `Resources/` is changed by this pull request. The bake waits for the Houses queue (#379) and the Ground queue (#384), see [After apply](#after-apply).

## What the survey found

18 OSM building ways within 120 m of Pod Závěrkou or Na Konvářce are not in `Smichov/data/buildings.json`. They are not all missing from the game: 11 of them are already drawn as low-detail outer blocks (`Architecture/distance-sites.json`, built by `Architecture/distance.py`), which is how Na Konvářce 1 and 2 are in the game today. [targets.csv](targets.csv) gives the action and the reason per way.

| Action | Count | Meaning |
| --- | --- | --- |
| promote | 5 | Outer block today, becomes a full house: Na Konvářce 1/1753 (50215347), 2/1732 (50215353), the garage 6 m from Na Konvářce 3 (50215343), a house 60 m east (50215352), a garage (1375645468) |
| new | 4 | In no pack today: garages 50215351, 380929339, 1375645469 (east cluster) and 1575468787 |
| hold | 4 | Not made here, reason in targets.csv: 1575348257 and 1575348258 (new 2026 garages, 28–30 % of each lies on game paving of Pod Děvínem), 28568820 (7,873 m², unknown what it is), 50215296 (see below) |
| stay | 5 | South of the ground edge at z −2160, remain outer blocks: 50215345, 50215340, 50215341, 50215354, 50215355 |

That is 9 records in [edge-houses.json](edge-houses.json), in the exact shape of `buildings.json` (id = 2^45 + OSM way, counter-clockwise open ring, 1 mm). Two notes:

- **50215296** (a 336 m² block of 9 flats, 76 m east of the street) is held, though it is the easy case for the generator. Its pad would move the terrain by up to 2.75 m over about 2,800 m² and the sample points of Křížová and one sidewalk by 1.3–1.4 m. Whether the road mesh follows that terrain is unknown, so it needs a road-grade decision. Change its action to `promote` in targets.csv to take it.
- **50215343** (garage by Na Konvářce 3) becomes a house record, but its measured top is skipped: the 5.8 m model top sits on a loose outline (IoU 0.70) and the generator refuses it ("1 storeys of 5.80 m").

## Heights

[edge-tops.csv](edge-tops.csv) comes from `edge_tops.py`, the HillHeights method (Budovy 3D sheet 7-3 over lidar sheet PRAH73) on the 9 records: 5 leads (3 high, 2 medium), 4 held. `--check` reproduces it. Four leads are offered to `model-heights.csv` by `apply`, in the same format as batches 1 to 3:

| House | Top / eave above median ground | Confidence | Tile height before |
| --- | --- | --- | --- |
| Na Konvářce 1/1753 (way 50215347) | 13.1 / 8.6 m | high | 5.0 m |
| Na Konvářce 2/1732 (way 50215353) | 15.0 / 11.1 m | high | 5.0 m |
| way 50215352 | 11.1 / 6.9 m | medium (loose outline) | 5.0 m |
| garage 1575468787 | 4.2 / 4.2 m | high | 0 (none mapped) |

[Heights batch 3 (#379)](../../HillHeights/) measures 50215347 and 50215353 as outer blocks: 12.9 / 8.5 m and 15.0 / 11.2 m, medium. This table differs by 0.2 m, because it uses the full OSM outline instead of the outer block's recessed one. Held garages (no model building, low roof cover, roof under 2 m) keep the generator's garage height. All measured heights are leads, not verified houses.

## Commands

```sh
python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py check --clearance
python3 -I -m unittest discover -s unity/Tools/Smichov/EdgeHouses -p 'test_*.py'
python3 -I unity/Tools/Smichov/EdgeHouses/edge_tops.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check
```

`check` rebuilds the records from `osm-ways.json` and compares them byte for byte, then tests the rules: ids not yet in buildings.json (or all of them after apply), counter-clockwise valid outlines inside the ground rectangle, promote rows really are outer blocks with an outline within 1 m, stay rows really cross or lie outside the edge, no overlap. `--clearance` also reads `Ground.bytes` and tests paving, houses, fixture and foliage boxes (the test the outer blocks passed). To refresh the OSM data delete `osm-ways.json` and run `fetch` (network), then `build`.

## After apply

Run when the Houses queue is free (#379 merged) and the Ground queue is free (#384 merged). `apply` is the one command that touches data outside this folder:

```sh
python3 -I unity/Tools/Smichov/EdgeHouses/edge_houses.py apply
```

It adds the 9 records to `data/buildings.json` (sorted by id), removes the 5 promoted blocks from `Architecture/distance-sites.json`, adds the 4 rows to `data/model-heights.csv`, and regenerates `data/distance-collisions.json`. It refuses to run twice. Then, in the order of [Smichov/README.md](../README.md#rebuild-affected-assets), at least:

```sh
python3 unity/Tools/Smichov/buildings.py            # Houses.bytes
python3 unity/Tools/Smichov/street.py               # Ground.bytes (terrain pads, collision walls), Street.bytes
python3 unity/Tools/Architecture/distance.py --linked   # Distance.bytes without the promoted blocks
python3 unity/Tools/Smichov/check_massing.py && python3 unity/Tools/Smichov/check_model_heights.py
```

The chain is bigger than the Houses queue, for one reason: `data/buildings.json` also feeds `geometry.elevation()`, which flattens the terrain around any footprint on a steep site. Measured on main (811e079) with the final 9 records, on a 2 m grid: the terrain changes by up to 2.04 m, on 1,213 cells (about 4,850 m²) by more than 1 cm. Per house the maximum is 1.98 m (Na Konvářce 1), 2.04 m (Na Konvářce 2) and 1.92 m (way 50215352). The six garages change nothing. No existing house outline moves by more than 5 cm and no road sample by more than 5 mm. `Ground.bytes` therefore has to be rebaked, and foliage, fixtures and the later items of that list follow the new ground, so after the bake above also run the rest of the list or let the officer decide which are affected.

## Dry run on main 811e079 (scratch copy, nothing pushed)

`apply`, then `buildings.py --mesh-only`, `street.py`, `distance.py --linked`:

| Result | Before | After |
| --- | --- | --- |
| Footprints in the Houses bake | 631 | 640 |
| Houses.bytes | 625,943 triangles, 124 batches | 626,982 triangles, 127 batches |
| Outer blocks (Distance sites) | 1,283 | 1,278 |
| Raised pads | 34 | 37 |
| Checks | | `buildings.py --check --mesh-only` matches, `check_massing.py` OK, `check_model_heights.py` OK, `check_ground_seams.py` PASS, `distance.py --check --linked` OK |

The dry run did not run foliage, fixtures, gardens, banks, details or anything after `street.py` in that list, and it did not compile or open Unity. Houses.bytes on main reproduces byte for byte here. #379 and #384 change the same generators, so repeat the dry run after they merge before trusting these numbers.

## Not done

- The nine ways marked hold or stay are not modelled.
- No façade survey of these houses: the generator invents doors, windows and roofs from its seeded rules. A few have open photos (see street-survey/na-konvarce.md); none of that is used here.
- Not compiled in Unity.

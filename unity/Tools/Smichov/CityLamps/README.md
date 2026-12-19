# City lamps and traffic lights from IPR data (packet W9)

Prepares IPR city-data lamps and signals for the Fixtures bake. Nothing here changes a game resource yet.

Credit: Datový podklad © IPR Praha (CC BY). See [SOURCE.md](SOURCE.md).

## Files

| File | What |
| --- | --- |
| `convert.py` | Projects the IPR points into game metres (`data/projection.py`) and classifies each against everything the repo places today. Writes `placements.json` and `report.md`. |
| `dump_existing.py` | Runs the current `fixtures.py` placement and writes `existing-fixtures.json` (96 infill lamps, 19 OSM lamps, 30 signals, 6 walk-signal poles). |
| `test_citylamps.py` | Source ids, counts, dedupe distance, stacking, and triangle budget. |

## Result (main f30888f, measured by the scripts)

| | Count |
| --- | ---: |
| IPR lamps (606560) in the play area | 760 |
| already covered by an existing lamp within 8 m (incl. #384 hill lamps) | 65 |
| inside a building outline (dropped) | 3 |
| second head on one mast (within 1 m, merged) | 6 |
| **new lamps** | **686** |
| IPR signals (605250) | 115 |
| already covered by an existing signal within 12 m | 46 |
| **new signals** | **69** |

Not placed: 114 poles (606010; 110 have no lamp point within 2 m and their use is not stated), 56 festive plinth lights, 108 wall brackets. Sensitivity: see report.md new lamps at a 5 / 8 / 12 m dedupe radius.

## Bake (done on main 736882b + this branch; `python3 fixtures.py --font <ttf> --keep-atlas`)

- `fixtures.py` gains `Scene.lite_lamp`, `Scene.lite_signal` and `Placement.city_lamps`, run after the hill packs, so every earlier fixture keeps its order. Batches go in a separate `City` cell scene (500 m cells).
- 684 of 686 new lamps and all 69 new signals found a verge spot with the generator's own rules (road, building, tree, route clearance); 2 lamps had no space.
- Cost: the full lamp model (344 triangles) would not fit. Lite lamp 42 triangles, lite signal head (post, housing, three lenses, no visors) about 100. Before: 137,588 triangles in 80 batches. After: **176,804 triangles in 100 batches**, caps 200,000 and 120.
- Signals alternate red/green by row: IPR gives no phase or direction. Static, like the existing 30.
- `FixtureSigns.png` is unchanged (no new tiles). `data/fixture-collisions.json` gained 753 collision rows.
- `LampField` keeps eight active light slots, so these lamps are meshes, not new light sources. Lamp heights and arm shape are design; IPR gives no height or type.
- **Not done:** `street.py` (Ground bake) reads the collision rows; it is in the Ground queue, not run here.

## Open before the bake

1. Done: rebased on main after #384 and #395; dedupe now reads their lamps from `existing-fixtures.json`.
2. Signals: the 69 new ones are static heads like the existing 30 (no phases). Orientation toward approaching traffic is not decided; the 605250 points carry no direction.
3. The IPR data is the 2024 archive state. Check a few lamps against photos on the PC build before claiming they match today.
4. Batch count is 100 of 120; the next Fixtures change has 20 left.

## Commands run

```sh
python3 CityLamps/dump_existing.py <ttf>
python3 CityLamps/convert.py
python3 -m unittest discover -s CityLamps -p 'test_*.py'   # 5 tests OK
```

## Placement keep-outs (follow-up, found by checks after the first bake)

`fixtures.py city_lamps` now rejects a lamp spot that is within 0.45 m of a distance site (`Architecture/distance-sites.json`, needed by `distance.py --check --linked`) or within 0.66 m of a resident walk sample (`resident-walk-points.csv`, 15,744 points on a 0.15 m grid, snapshot of what `unity/Checks/Crowd` Pavement walks on main c5c36fa; walker 0.43 m + lamp 0.147 m). A lamp that cannot be placed there searches outward as before, so most move aside instead of dropping; the bake placed 684 lamps before, 682 now (2 had no free spot). If the crowd's walks change, regenerate the CSV from that check.

FootRoute: a lamp at (37.29, -82.41) on the Anděl tram-end walk made `Checks/FootRoute` fail ("Tram end → saloon" 5.69 m from its reference, route longer). `city_lamps` now keeps lamps 2.4 m off that walk (33.7,-88 → 32.8,-67.4); the lamp moved to (36.62, -85.10), row 909, no other row changed. Verified with a scratch `street.py` bake: FootRoute and Crowd no FAIL.

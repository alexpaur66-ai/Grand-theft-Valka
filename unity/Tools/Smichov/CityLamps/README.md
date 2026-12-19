# City lamps and traffic lights from IPR data (packet W9)

Prepares IPR city-data lamps and signals for the Fixtures bake. Nothing here changes a game resource yet.

Credit: Datový podklad © IPR Praha (CC BY). See [SOURCE.md](SOURCE.md).

## Files

| File | What |
| --- | --- |
| `convert.py` | Projects the IPR points into game metres (`data/projection.py`) and classifies each against everything the repo places today. Writes `placements.json` and `report.md`. |
| `dump_existing.py` | Runs the current `fixtures.py` placement and writes `existing-fixtures.json` (96 infill lamps, 19 OSM lamps, 30 signals, 6 walk-signal poles). |
| `fit_check.py` | Dry run of the generator's own verge search for each new lamp and its triangle cost. Writes `fit.json`. |
| `test_citylamps.py` | Source ids, counts, dedupe distance, stacking, and triangle budget. |

## Result (main f30888f, measured by the scripts)

| | Count |
| --- | ---: |
| IPR lamps (606560) in the play area | 760 |
| already covered by an existing lamp within 8 m | 57 |
| already covered by a PR #384 hill lamp within 8 m | 3 |
| inside a building outline (dropped) | 3 |
| second head on one mast (within 1 m, merged) | 6 |
| **new lamps** | **691** |
| IPR signals (605250) | 115 |
| already covered by an existing signal within 12 m | 46 |
| **new signals** | **69** |

Not placed: 114 poles (606010; 110 have no lamp point within 2 m and their use is not stated), 56 festive plinth lights, 108 wall brackets. Sensitivity: 709 / 691 / 654 new lamps at a 5 / 8 / 12 m dedupe radius.

## Fit and cost (fit_check.py, not compiled in Unity)

- 689 of 691 lamps find a verge spot with the generator's own rules (road, building, tree, route clearance); median move 0.0 m, max 5.17 m. Two have no space and are listed in `fit.json`.
- The existing lamp model costs 344 triangles, so 689 of them add 237k and break the 200k fixtures cap (now 124,222). A lite design lamp (7.3 m mast, one arm, one head, 6-sided) costs 42 triangles: +28.9k, total about 153k. The bake step must use the lite model or cap the count.
- `LampField` keeps eight active light slots, so these lamps are meshes, not new light sources. Lamp heights and arm shape are design; IPR gives no height or type.

## Open before the bake

1. Wait for #384 then #395 (Fixtures queue). Re-run `dump_existing.py` and `convert.py` on the merged main; the pending-384 file then becomes redundant.
2. Signals: the 69 new ones are static heads like the existing 30 (no phases). Orientation toward approaching traffic is not decided; the 605250 points carry no direction.
3. The IPR data is the 2024 archive state. Check a few lamps against photos on the PC build before claiming they match today.
4. Batch count: new lamps may add batches per route section (cap 120, now 63). Check when wiring `fixtures.py`.

## Commands run

```sh
python3 CityLamps/dump_existing.py <ttf>
python3 CityLamps/convert.py
python3 CityLamps/fit_check.py <ttf>
python3 -m unittest discover -s CityLamps -p 'test_*.py'   # 5 tests OK
```

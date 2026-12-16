# Inspect hillside elevations offline

This diagnostic compares mapped outlines with a second, older 3D model. It writes a private CSV for review. Keep that CSV and all downloaded files outside the repository and the game. A match supports a comparison of two models. It cannot verify a façade, an antenna-free building height, the number of street-facing floors or the present-day condition of a property.

## Run

Use Python 3.12 with NumPy 2.3.5, Shapely 2.2.0 and pyproj 3.8.0. The [survey checkout](https://github.com/alexpaur66-ai/Grand-theft-Valka/tree/dd8df83f181ec2f5fcbec5e06f4d338b8e4b6f66/unity/Tools) supplies the five files listed in `PROJECT`. The script checks file hashes, including on newer checkouts.

Review the [source credits](https://github.com/filipnavara/semmering-demo/blob/f1e128db5f67c71db1dc5c1314ea739bdf249f38/README.md#L64-L83). To reproduce the private comparison, download just [world.bin](https://raw.githubusercontent.com/filipnavara/semmering-demo/f1e128db5f67c71db1dc5c1314ea739bdf249f38/public/world.bin) and [city.bin](https://raw.githubusercontent.com/filipnavara/semmering-demo/f1e128db5f67c71db1dc5c1314ea739bdf249f38/public/city.bin) into an empty local folder outside the checkout. Add [land.bin](https://raw.githubusercontent.com/filipnavara/semmering-demo/f1e128db5f67c71db1dc5c1314ea739bdf249f38/public/land.bin) for the optional `--terrain` comparison. Leave each file compressed. The tools read no network resources and run no code from the source projects.

From this directory, substitute local paths and choose a new output filename.

```sh
python3 test_hill_model.py -v
python3 hill_model.py --repo /path/to/Grand-theft-Valka --inputs /path/to/local-data --terrain --out /path/to/local-data/inspection.csv
```

Omit `--terrain` for the two-file version. The script checks the compressed SHA-256 and expected lengths listed in `EXTERNAL` before processing. It refuses to overwrite an existing output.

## What the rows mean

* Every survey ID gets a row. A `hold` carries diagnostic flags and no elevations. A `model_lead` is a geometry candidate. Keep the ID as text. `tile_hint_m` is the map tile's existing estimate when present.
* `base_min_m` and `roof_peak_m` are the lowest and highest vertices in the selected shell, including any attached features. `shell_span_m` is their difference. A flat base can extend underground on a slope. A roof peak can include a projection.
* `road_dmr_m` is the terrain height at the nearest station along the project route, interpolated from its 4 m profile and documented endpoint. `peak_minus_road_m` indicates skyline elevation relative to that point. `gap_m` is the horizontal distance to the outline.
* With `--terrain`, the last two columns sample the demo ground grid at the mapped wall point nearest the road and subtract that sample from the shell peak. This grid has roughly 4 m spacing. The point can fall on either side of a retaining wall. The code reports agreement with the route terrain over common hillside stations. The two models may share inputs.
* All lengths are in metres. Two decimal places preserve the encoded vertex resolution. The absolute datum of the derived mesh was not independently verified against the project's Bpv ground heights. Treat cross-source differences as estimates.

The matcher projects the map into the demo's transverse Mercator coordinates. It joins triangles only along identical 3D edges within one chunk, ignores colour bytes and unions plan projections of at least two triangles per group. Groups below 1 m² are omitted. `chunk_index` and `triangle_index` are zero-based locators in this specific encoding. They are independent of any city building identifier.

The review thresholds are conservative choices. The leading intersection over union (IoU) must reach 0.85, the runner-up must stay at or below 0.10, and at most 5% of the shell may overlap other outlines among all 633. The script rejects deleted ways, duplicate winners, disconnected plans, edges with incidence other than two, clipped coordinates and spans outside 2–120 m. Projected faces touching within 0.10 m of the highest or lowest vertex must cover at least 10% of the plan at each extreme. This removes some small rooftop features. It cannot certify the roof type. Finally the same shell must win after all eight translations using −0.5, 0 or +0.5 m per horizontal axis, excluding zero movement. `min_offset_iou` records the lowest translated score. Only the ranking is retested after translation.

## Sources and reuse

* **datový podklad © IPR Praha**. [IPR 3D model](https://geoportalpraha.cz/en/data-and-services/7e6316e95cfe4f36ae06bbfb687bf34b) via [Streets of Prague](https://github.com/jonasjancarik/streets-of-prague/blob/8b7d762e354aecc97874d3989bea0bf1e775a5ac/README.md#L74-L103) and [Prague Semmering](https://github.com/filipnavara/semmering-demo/tree/f1e128db5f67c71db1dc5c1314ea739bdf249f38). Both projects credit CC BY. [CityJSON's catalogue](https://github.com/cityjson/city3d-stac-registry/blob/4aeb4f86d4c8959ee574cc0058f5cc5372501534/collections/prague-ipr.yaml) gives [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The exact licence version for the source sheet and terms for republishing this joined table remain unconfirmed.
* The [CityGML conversion](https://github.com/jonasjancarik/streets-of-prague/blob/8b7d762e354aecc97874d3989bea0bf1e775a5ac/pipeline/ipr_buildings.py#L367-L453) triangulates surfaces, may add decorative details and encodes centimetres above 180 m. The [railway conversion](https://github.com/filipnavara/semmering-demo/blob/f1e128db5f67c71db1dc5c1314ea739bdf249f38/bake.py#L244-L338) filters triangles and omits semantic IDs. The optional [terrain](https://github.com/filipnavara/semmering-demo/blob/f1e128db5f67c71db1dc5c1314ea739bdf249f38/bake.py#L38-L57) includes local grading. Sheet and capture dates for each surviving shell are unknown.
* © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via Protomaps and the survey's way tags, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). **ČÚZK, 2026**, DMR 5G, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [metadata and modifications](https://github.com/alexpaur66-ai/Grand-theft-Valka/blob/dd8df83f181ec2f5fcbec5e06f4d338b8e4b6f66/unity/Tools/TerrainEvidence/README.md). The comparison aligns mapped outlines, calculates model elevations and interpolates terrain. No photographs, source meshes or personal data are exported.

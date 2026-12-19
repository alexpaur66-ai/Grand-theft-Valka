# Na Konvářce picks from the roof survey

Tasks 71–73 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7776713890). An offline audit of the 28 targets in zone A, route 2,068–2,427 m, compares the measured roofs in [heights.csv](heights.csv) with the house that `Smichov/buildings.py` builds today. It picks four houses where the two differ by 3 m or more. [picks.csv](picks.csv) has one row per target with the reason for every skip.

The audit builds the tile-height house, without the measured tops in `Smichov/data/model-heights.csv`, so its record stays reproducible after the import.

**Not production heights.** Nothing here changes `Survey/facades.json`, the generator, the scene or the bake. Using a row is still the separate geometry decision described in the [README](README.md).

```
python3 -I unity/Tools/HillHeights/picks.py --check      # offline; exit 1 if picks.csv is stale
python3 -I unity/Tools/HillHeights/picks.py              # offline; rewrite picks.csv
python3 -I unity/Tools/HillHeights/picks.py --fetch      # network; refresh osm-ways.json
python3 -I -m unittest discover -s unity/Tools/HillHeights -p 'test_*.py'
```

The offline modes need NumPy, Shapely and Pillow, because they import the house generator. They do not need the source archives. `picks.csv` records the SHA-256 of `heights.csv` from its column header onward, so a change to the comment lines does not invalidate it.

## Method

1. **Generated height.** For each target the script builds the generator's `Building` object without baking it. `generated_m` is its final height above the median scene ground on the outline. This includes the roof-storey raise for mapped attics and mansards. It can differ from the tile height `tile_m`, which is 3 m × `building:levels` + 2 (inferred).
2. **Measured height.** `top_m` and `eave_m` are copied from `heights.csv`. Both are measured above median lidar ground on the outline. The top is the highest retained roof point. The eave estimate is the area-weighted median of roof-piece minima and can describe a mansard break.
3. **Ground.** The scene ground is the generator's terrain sampled every 2.5 m along the outline. The lidar ground is `ground_bpv_m` with `ground_low_m` and `ground_high_m`. The two use different datums. The reference offset is the median lidar-minus-scene difference over the 15 leads on this street, 193.62 m. `ground_mismatch_m` is the largest difference at the low point, median and high point after removing that offset.
4. **Current OSM.** [osm-ways.json](osm-ways.json) holds the version, timestamp, five building tags and node positions of the 28 ways, read from the OSM API 0.6 on 2026-12-16 at 16:15 UTC. No user, changeset or address data is kept. `osm_outline_iou` compares the current way with the game outline. All 28 are between 0.94 and 0.99.
5. **Exclusions**, in this order. A row with a hold, a garage (in `Survey/garages.csv`, tagged as one, or built as one) or a non-residential `building` tag stops there. Otherwise:
   - `shared_block`: the model building also covers another outline, or the outline is within 5 cm of another outline.
   - `disputed_footprint`: `confidence` is not high in `heights.csv`, or the snapshot lacks a matching live way with an outline IoU of at least 0.80.
   - `ground_mismatch`: more than 2.0 m.
   - `small_difference`: the measured top is within 3.0 m of the generated height.
6. **Picks.** Up to five remaining rows, by the size of the difference. Four rows remain.
7. **Consequences.** The script builds each lead again with `height_m` set to `top_m`, as `Survey/facades.json` would. It records the resulting style, storey count and eave. It also checks whether the door bays, which set the paths and garden openings, keep the same positions and sills (`doors_kept`). This check covers bay positions and sills only. For example, the generated door height at `35184422304213` changes from 2.19 to 2.63 m. `raised_pad` describes the original pad. `steps_m` and `path_m` give the distance to the nearest mapped steps and other footway in `Smichov/data/roads.json`.
8. **Eye.** For a pick, the driver's eye comes from the method in [Survey/Views](../Survey/Views/README.md). It sits on the drive line at the station that frames the house best, on the baked pavement plus 1.085 m. `base_above_eye_m` is the scene base of the house above that eye. The two angles aim at the outline's centroid, at the generated and the measured top. The highest roof point is not located, so the angles are approximate. The seat view covers ±34° vertically when looking level. On a level car the default camera points 8° down. Looking level requires the full upward look adjustment.

The 3.0 m, 2.0 m and 0.80 limits are choices. All values are in `picks.csv`, so a reviewer can apply stricter ones.

## Result

| Target | Route m, side | Measured top / eave | Generated | Difference | Ground mismatch | OSM now |
| --- | --- | --- | --- | --- | --- | --- |
| `35184422304311` | 2,309.9, right | 16.0 / 11.2 m | 5.0 m, villa, 1 storey | **+11.0** | 0.5 m | house, levels 1, flats 5, v3 2017-06-16 |
| `35184422304275` | 2,332.0, right | 13.9 / 10.0 m | 17.5 m, flats, 5 storeys, mansard | **−3.6** | 0.6 m | residential, levels 5, flats 8, mansard, v3 2025-04-03 |
| `35184422304309` | 2,326.2, left | 14.3 / 10.0 m | 11.0 m, villa, 3 storeys, hip | **+3.3** | 0.6 m | house, levels 3, flats 2, hipped, roof levels 0, v4 2025-04-03 |
| `35184422304213` | 2,276.5, right | 13.6 / 9.8 m | 16.7 m, flats, 4 storeys, hip | **−3.1** | 1.1 m | residential, levels 4, flats 11, hipped, roof levels 2, v6 2025-04-03 |

All four have one model building on one outline, and no other outline shares it. They have an `iou` of 0.92–0.96, roof cover of 0.98–1.00 and passed the eight outline moves in `heights.csv`. Each is at least 2 m from any other outline. The model buildings were last updated in August 2009 (`model_month` 200908). The ground is the January 2026 DMR 5G release.

**Skipped with a large difference.** `35184422304426` (+10.2 m) and `35184422304310` (+10.0 m) have median scene ground 6.3 m and 4.0 m higher, respectively, than the lidar medians adjusted by the street offset. The game's terrain under them differs from the lidar by 6.4 m and 5.4 m, so the generator's base is not the ground the measurement uses. `35184422304310` also has `loose_outline` (iou 0.79). `35184422304426` is tagged `building:levels=1` and `building:flats=1`, which does not fit an 11.2 m eave. Its row needs a ground and a level check before any use. `35185747734297` (−3.3 m) is a mapped garage. `35184422304434` (+2.5 m) has two model buildings and is under 3 m.

## Each pick

Measured values come from the city model and lidar. Generated values come from the repository's generator and are exact for the current code. Everything about real appearance is unknown. No photograph was compared.

### `35184422304311`, +11.0 m

- **Evidence.** The model's roof is 16.0 m above the median ground, with an eave at 11.2 m. The game builds one 5.0 m storey from the tile height, because OSM says `building:levels=1`. That tag is already listed in [Survey/NOTES.md](../Survey/NOTES.md) as a doubtful cadastral level, because the same way records five flats. The measured eave fits several storeys. That count is inferred, not measured.
- **Uncertainty.** The roof is from 2009. The way was last edited on 2017-06-16 (v3) and its outline matches the game's at 0.99. A later demolition or rebuild would not show in either. The model's height system is not stated (README, Limits).
- **Eye.** Station 2,304 m, eye (−82.12, 45.31, −1858.63), looking 242.3°, 35.1° right of the uphill heading, within the seat's look range. The nearest wall is 21.0 m away. The house stands 5.8 m above the eye. Its top rises from about 20.5° to about 37.0° above level, which is past the 34° half-height of the seat view.
- **Risks.** With `height_m` 16.0 the generator switches from `villa` to `flats` and from 1 to 4 storeys. The eave becomes 12.8 m, not the measured 11.2 m, because the generator limits the roof rise. The three door bays and their sills stay the same. The pad stays where it is. The nearest mapped steps are 28 m away. The wall would stand about 8.9 m taller about 18 m from the road. The ridge would rise by 11 m. Check shade and sight lines in the scene before use.

### `35184422304275`, −3.6 m

- **Evidence.** The model's roof is 13.9 m, eave 10.0 m. OSM tags 5 levels and a mansard. The generator builds 17.0 m from the tile and then raises the roof for the mansard (3.45 m rise) to 17.5 m. The measured roof is lower than both.
- **Uncertainty.** The 5 levels may count the mansard storey. A 10.0 m eave fits three or four full storeys (inferred). The mansard is outside the `facades.json` contract (Survey/NOTES.md), so `height_m` would be the only lever.
- **Eye.** Station 2,316 m, eye (−81.38, 46.42, −1869.83), looking 189.9°, 30.1° right, within range. Nearest wall 23.9 m. The base is 7.7 m above the eye. The top would drop from about 32.8° to 28.9°.
- **Risks.** With `height_m` 13.9 the mapped level count no longer fits. The generator drops from 5 to 3 storeys with taller floors and an 11.0 m eave. The door bay and sill stay the same. Fewer window rows changes the seeded façade. The nearest mapped steps are 34 m away.

### `35184422304309`, +3.3 m

- **Evidence.** The model's roof is 14.3 m, eave 10.0 m. OSM tags 3 levels, hipped, `roof:levels=0`. The generator builds 11.0 m from the tile, with an 8.9 m eave.
- **Uncertainty.** The difference is only 0.3 m above the 3 m line. The model's base sits 0.6 m below the lowest lidar ground, within the spread the README reports. A small datum offset could move the row in either direction.
- **Eye.** The best station is 2,290 m, eye (−70.61, 44.01, −1852.12), looking 153.2°. That is 100.5° left of the uphill heading, outside the seat's look range. The house is seen across the bend behind the driver. The nearest wall is 13.2 m away and the base is 0.2 m above the eye. The top rises from about 31.8° to 38.8°.
- **Risks.** With `height_m` 14.3 the style changes from `villa` to `flats`. It keeps 3 storeys, but they become 4.05 m tall, with an eave at 12.2 m rather than the measured 10.0 m. Adding `floors` 3 does not lower it. A cleaner match needs a decision on the roof rise. The three door bays and their sills stay the same. A garage outline (`35184422304211`) is 2.1 m away and a sidewalk is 6.4 m away. The nearest mapped steps are 14 m away.

### `35184422304213`, −3.1 m

- **Evidence.** The model's roof is 13.6 m, eave 9.8 m. OSM tags 4 levels, hipped, `roof:levels=2`. The tile height is 14.0 m. The generator raises it to 16.7 m for the two roof storeys (5.6 m rise). The measured roof agrees with the tile height. The difference comes from the generator's roof-storey raise.
- **Uncertainty.** This is the smallest qualifying difference, 0.1 m over the line. The lowest lidar ground on the outline is 4.1 m below its median, against 2.5 m in the scene. The ground mismatch is 1.1 m, the largest among the picks.
- **Eye.** Station 2,244 m, eye (−25.12, 39.70, −1850.13), looking 319.6°, 38.5° right, near the edge of the look range. Nearest wall 17.9 m. The base is 7.3 m above the eye. The top would drop from about 40.3° to 36.4°. Both are above the seat view's top edge when looking level.
- **Risks.** With `height_m` 13.6 it stays `flats` with 4 storeys. The eave drops from 11.1 to 10.7 m. The roof rise falls from 5.6 to 2.9 m, below the 5.6 m the generator otherwise reserves for two roof storeys. With that shorter rise the lower dormers can cover the upper rooflights. The door bay sits on the downhill side, 2.5 m below the base. A sidewalk is 7.5 m away and steps are 11.7 m away. Grade changes here need the downhill side checked.

## Unknown

- The real present-day houses. No photograph or site visit was used. The model is from 2009.
- The model's height system, and which ČÚZK licence statement governs (README, Limits).
- Floor counts. Every storey count above is inferred from heights or copied from OSM tags.
- Whether a taller wall at `35184422304311` hides anything the route needs. The eye check uses ground plans and ignores heights of other buildings.
- The Unity scene. Neither the editor, the player nor a rebake was run.

## Licence

Measured columns are adapted from IPR Praha Budovy 3D (data base © IPR Praha. IPR Prague data source. Datový podklad © IPR Praha) and ČÚZK DMR 5G (ČÚZK, 2026), both CC BY 4.0, through `heights.csv`. `osm-ways.json` and the OSM columns are © OpenStreetMap contributors under ODbL 1.0. The derived tables `picks.csv` and `osm-ways.json` are available under ODbL 1.0.

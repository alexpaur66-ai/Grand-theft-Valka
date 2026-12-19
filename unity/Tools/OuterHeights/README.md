# Outer heights from Budovy 3D

The ring of mapped buildings around the playable rectangle (1,283 outlines in [distance-sites.json](../Architecture/distance-sites.json), drawn by `Architecture/distance.py` into `Distance.bytes`) uses the height from the map tile, which is low or missing for most of them. This folder holds the roof heights measured from IPR Praha Budovy 3D, the rule that turns them into a proposal, and an importer. **It changes no bake input and no bake output.** The next Houses/Distance bake applies it.

## Result (measured, not drawn yet)

| Rows | Count | What |
| --- | ---: | --- |
| Outlines | 1,283 | one row each in [outer-heights.csv](outer-heights.csv) |
| Measured (`lead`) | 1,171 | a model building covers at least 60 % of the outline with roof faces |
| No measurement | 110 | 83 no model building, 26 low roof cover, 1 implausible top |
| Surveyed elsewhere | 2 | Na Konvářce 1/1753 and 2/1732, measured by `HillHeights/street_tops.py` (#379) |
| **Proposed raise** | 845 | measured median roof top more than 1 m above the tile height (median +7.4 m) |
| **Proposed fill** | 198 | the tile has no height; measured median 5.8 m |
| Held, lower than the tile | 52 | measured more than 1 m below the tile (median −2.4 m). The model is mostly from 2009; the tile may be newer. Review, not imported |
| Held, tall on a small footprint | 1 | 47.6 m on 33 m², tile 1 m: a mast or chimney, not a house? |
| Unchanged | 75 | within 1 m |

The tile heights cluster on 14, 17, 5, 11 and 8 m (277, 161, 156, 114, 62 of the raised rows). Whether the tile derived them from storey counts is unknown.

## Dry run with the checked-out generator

`python3 unity/Tools/OuterHeights/apply.py` builds the Distance pack in memory, once as it is and once with the proposals:

- 51 batches, 190,805 triangles now; 53 batches, 207,221 triangles after (+16,416, about +8.6 %). `distance.validate` passes. No "ground intersects a roof" error.
- 1,107 heights the generator uses change: 1,042 measured plus 65 estimates that follow their measured neighbours (`District.height` takes the median of the seven nearest outlines with a height).
- By distance from the route, outlines changed: 140–300 m 382 (median 14.0 → 18.6 m), 300–500 m 555 (14.0 → 21.3 m), over 500 m 170 (8.0 → 12.9 m).

Full per-outline list: `/mnt/project-files/studio/outer-heights/dry-run-diff.csv`.

## What a height means here

`record["height"]` in distance-sites.json is the roof top above the median ground under the outline; `distance.py` takes the pitch rise off it for pitched roofs (`eave = grade + height − rise`). The proposal is therefore the **area-weighted median roof-piece top** above the model base slab, not the single highest point, so a block with one tower is not stretched to the tower. `bd3_max_top_m`, `bd3_eave_m` and `spread_m` are in the table for review. 39 measured outlines have a highest piece more than 4 m above the median (21 of them among the raises).

The base is the median of the model's base-slab points, the same convention as `Architecture/FarBand`. The game's outer terrain is smoothed SRTM, not the real slope, so the height above the base is kept, not the altitude. Outline and model footprints agree to 0.09 m east and 0.01 m south over 974 clean pairs, so no shift is applied.

## Limits

- The model is photogrammetric and mostly from August 2009. A building built, raised or demolished since keeps its old roof, and a footprint match does not prove which building it is.
- A measured roof is a lead for the outer scenery. It is not a survey and it changes no house in the playable rectangle.
- Window rows, colours and roof finishes on the outer ring stay artistic (`distance.py` draws them from a random seed per outline id).
- The 110 outlines without a measurement keep today's tile height or neighbour estimate.

## Use

```sh
# measure again (needs the six BD3_Prah_*_shp.zip, see SOURCE.md)
python3 -I unity/Tools/OuterHeights/measure.py <folder with the zips> [--check]
# dry run, no writes (needs shapely, numpy, pyproj, scipy)
python3 unity/Tools/OuterHeights/apply.py [--diff diff.csv]
# at the Houses/Distance bake: write the heights, then bake
python3 unity/Tools/OuterHeights/apply.py --write
python3 unity/Tools/Architecture/distance.py
python3 -I -B -m unittest discover -s unity/Tools/OuterHeights -p 'test_*.py'
```

`--write` changes only the `height` values in `distance-sites.json`; it needs no edit to `distance.py`. It does not touch the two plots that #379 measures. The outer terrain does not change, so FarBand is unaffected. After the bake, rerun `check_massing.py` and `check_model_heights.py` on the combined result with #379.

`distance.py` without `--check` also rewrites `distance-collisions.json`; its content is identical because the outlines do not change.

# City trees (packet W10)

`citytrees.py` turns the IPR greenery points into tree placements for the Foliage bake. Nothing in `Foliage.bytes` or `foliage.py` is changed yet: that bake waits for #384 in the bake queue.

```sh
python3 -I unity/Tools/Smichov/CityTrees/citytrees.py          # rewrite placements.csv and report.json (~3 s)
python3 -I unity/Tools/Smichov/CityTrees/citytrees.py --check  # fail if stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/CityTrees
```

Needs NumPy and Shapely, like `foliage.py`. Source, licence and credit: [SOURCE.md](SOURCE.md).

## Rules for a point
1. Only `kod_vp` 71 (tree). Codes 51 and 101 are skipped because their meaning is not known.
2. Inside the game outline.
3. Within 2 m of an OSM tree: skipped as a duplicate (OSM keeps priority).
4. Must lie on sidewalk or grass, outside road (+0.38 m), gravel, walls (+1.1 m, which also keeps door fronts clear), fixtures (+1 m), fixture collision boxes and parked cars (+1 m). Blocked points are nudged in 0.2 m steps up to 1 m, then dropped.
5. Trunks at least 1.95 m apart from each other and from OSM trees.

## Result (see `report.json`, `placements.csv`)
Of 1,822 points: 1,573 placed (1,476 exactly, 97 nudged), 222 skipped (66 undecoded codes, 3 outside the outline, 129 duplicates of OSM trees, 24 within 3 m of an OSM tree), 27 dropped by the clearance rules. 676 placed trees are within 150 m of the route.

## Merge rule with the current bake (packet F7)
The current bake holds 2,136 trunks: 188 OSM trees (recorded positions) and 1,948 procedural ones. None comes from a survey. Of the 1,597 placements first computed, 166 were within 3 m of a baked tree. Now, for every pair within `MERGE` = 3 m:
- **Baked tree is an OSM tree (24 pairs):** the OSM tree stays and the IPR point is left out (`within 3 m of OSM tree`). Both positions are recorded, and the OSM tree was already there.
- **Baked tree is procedural (142 pairs):** the IPR tree stays and the procedural one is dropped. Its position is listed in `placements.csv` column `drop_procedural_trunks` (`x,z`). Several IPR points can share one procedural trunk, so this removes **110** procedural trunks, not 142.
- Dry run (`test_no_pair_within_3_m_after_the_merge`): after dropping those 110 trunks, no placed IPR tree has any remaining tree within 3 m. Final count: 1,573 IPR + 188 OSM + 1,838 procedural.

The bake (`foliage.py`, after #384) has to read `drop_procedural_trunks` before its planting pass, so the seeded sequence does not shift the other procedural trees. That step is not done here.

## Not decided yet (for the bake)
- Species and size are `design`. The bake should pick them with the `foliage.py` rules, not invent a species per row.
- Applying the merge inside `foliage.py` (locked by #384): this folder only lists what to drop.
- No point was compared with photographs, and the data's date is not stated in the layer.

## Bake (done after #384)
`python3 foliage.py --baseline` writes `baseline-trunks.json` (the solid trunks before city trees, with their zone) and `citytrees.py` reads it. Rerun both if the procedural planting changes. 1,568 city trees, 104 procedural trunks removed, 188 OSM trees kept. Foliage went from 477,913 to 562,517 triangles, so `BUDGET` is raised to 570,000 (design choice). City trees closer than 80 m to the route are drawn but add no collision box (the `SOFT_REACH` rule), so `foliage-collisions.json` gained only the far ones.
`foliage.py --check-ground` now fails: `Ground.bytes` lacks the new trunk boxes. The street and ground rebake (`street.py`) in the bake queue closes that.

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
Of 1,822 points: 1,597 placed (1,500 exactly, 97 nudged), 129 duplicates of OSM trees, 198 skipped (66 undecoded codes, 3 outside the outline, 129 duplicates of OSM trees), 27 dropped by the clearance rules. 700 placed trees are within 150 m of the route. 166 of them lie within 3 m of a tree already in the current bake.

## Not decided yet (for the bake)
- Species and size are `design`. The bake should pick them with the `foliage.py` rules, not invent a species per row.
- How to merge with the 1,948 procedural trees: the 166 near-overlaps suggest IPR points should replace nearby procedural ones. `foliage.py` is locked by #384, so this is left to the bake step.
- No point was compared with photographs, and the data's date is not stated in the layer.

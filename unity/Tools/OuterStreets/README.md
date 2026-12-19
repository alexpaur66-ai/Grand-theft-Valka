# Outer streets and trees

[Outer.bytes](../../Assets/PragueDrive/Resources/Architecture/Outer.bytes) draws what read as missing beyond the playable rectangle: mapped streets, pavements, footpaths, squares and trees on the outer terrain, out to the camera's 780 m reach. Before it, the game drew 0 km of street and no trees there; the outer terrain was one lawn with blocks on it.

The pack is scenery only. It adds no collisions, paths or drivable ground, and the district does not grow. Nothing lies inside the playable rectangle (`surfaces.OUTER`, X −432 to 336 m, Z −2,160 to 192 m), so it never overlaps the Ground tiles of `Smichov/Street.bytes`, which belong to the street and ground bake. `Runtime/PragueGame.Outer.cs` loads it by itself once loading step 5 has placed `Distance` and `FarBand`. It is skipped in Smoke and batch runs. `PragueGame.OuterStreets.Enabled = false` keeps it out. It is not in `MeshCatalog.Required` (that file was outside this change's lock list), so a build does not yet fail if the pack goes missing; the loader logs one warning instead.

Top-down coverage and offline before/after views: `/mnt/project-files/studio/outer-streets/` in the project files (not in Git). Unity has not rendered the pack yet.

## What is in it

Counts inside the zone: the outer terrain within 780 m of the route, outside `OUTER`, minus water (3.15 km²).

| Band from the route | Streets drawn | Trees |
| --- | ---: | ---: |
| 150–300 m | 6.2 km | 492 |
| 300–500 m | 19.8 km | 1,979 |
| 500–780 m | 28.6 km | 2,607 |

Footpaths and steps: 81.8 km. Surfaces: 32.5 ha asphalt, 14.3 ha pavement, 11.3 ha paths and squares. Trees by source: 2,561 from the city tree register, 34 from OpenStreetMap, 2,483 scattered inside mapped woods. 201,006 triangles in 125 batches (budget 260,000, checked), 6.2 MB.

| Item | Measured or estimated |
| --- | --- |
| Street and path centrelines, kinds, names | Mapped (OpenStreetMap via the pinned map archive) |
| Carriageway and path widths | **Estimate** by kind: `CARRIAGEWAY` and `PATHS` in `extract.py` (e.g. secondary 10 m, residential 6.5 m, footway 2 m). OSM width and lanes are not in the tiles |
| Pavements | **Estimate**: 2.5 m on both sides of every street except motorways, links of trunks, service roads, tracks and busways |
| Squares | Mapped `landuse=pedestrian` areas |
| Register and OSM tree positions | Mapped. An OSM tree within 2.5 m of a register tree counts as the same tree |
| Wood trees | **Design**: one per 7.5 m cell, randomly placed, inside OSM `forest` and `wood` areas |
| Tree height and crown | **Design**: 7.5–14 m (register and OSM), 9–18 m (woods), crown radius 0.27–0.36 of height. The register has no size fields |
| Heights | Laid on the outer terrain of `Distance.bytes`: smoothed, clamped SRTM, not the real slope. Streets are cut along its triangles and lifted 8–16 cm |

Left out: 116 tunnel pieces, 49 bridge pieces (no decks; they would lie on the ground or the river), 7 piers, 9 platforms, rails and tram tracks, kerbs, markings, lamps. Trees are dropped on buildings (any OSM outline), on carriageways, within 1.2 m of geometry that other packs already draw outside `OUTER`, and within 10 m of `OUTER` so crowns stay out of the rectangle.

## Limits and what is next

- From road eye level most of this is hidden by nearer houses and the near hill, as with FarBand. It shows from the edges of the rectangle, from chase and hill views, and where streets open towards the edge. Offline views: the woods west of Pod Děvínem and streets east and north of the edge show; the seam spot at x −240, z −1146 barely changes, because it is inside the rectangle.
- **Inside the rectangle but beyond the 150 m road corridor** the Ground tiles are still lawn: 16.0 km of mapped street, 26.1 km of paths and 924 register trees are not drawn there. That needs the Ground and Foliage bakes (queue held by #384) and is the next step for the seam-spot view.
- Streets end where they meet the rectangle edge if the Ground tiles have no road there.
- Tree sizes and wood placement are not measured. IPR's surface model could give real tree heights.

## Rebuild

```sh
python3 -I unity/Tools/OuterStreets/bake.py            # rewrite Outer.bytes from outer-streets.json
python3 -I unity/Tools/OuterStreets/bake.py --check    # compare without writing
python3 -I -B -m unittest discover -s unity/Tools/OuterStreets -p 'test_*.py'
dotnet run -c Release --project unity/Checks/OuterStreets
python3 -I unity/Tools/OuterStreets/fetch_trees.py ipr-trees.csv
python3 -I unity/Tools/OuterStreets/extract.py prague.pmtiles ipr-trees.csv [--check]
```

Python packages as in [SURROUNDINGS.md](../Smichov/data/SURROUNDINGS.md). `bake.py` needs only the repository. `extract.py` also needs the map archive (download link in SURROUNDINGS.md) and the tree snapshot, both pinned in [sha256.txt](sha256.txt). The tree layer is live, so a new download changes the pin; the snapshot of 2026-12-19 is in the project files. `extract.py` reads every world-placed pack to keep clear of geometry already drawn outside `OUTER`, so rerun it and `bake.py` when `Distance.bytes` changes its outer terrain or another pack adds scenery out there. The tests fail if the pack no longer matches.

Sources and credit lines: [SOURCE.md](SOURCE.md).

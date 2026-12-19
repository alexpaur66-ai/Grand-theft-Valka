# Trees and gardens in Smíchov

Start on Plzeňská at 40 m and look right at the Anděl shops. The nearest lindens have high forks to keep the signs visible. Cast iron grates surround the trunks in the mosaic pavement. On the way up the hill, look for garden fronts and entrances around 2.25 km and 2.87 km. The higher lawns mix grass and small flowers, clipped hedges, broadleaf crowns and narrow conifers.

## What comes from the map

The [building, tree and land cover extracts](data/SURROUNDINGS.md), [road geometry](data/ROADS.md) and [route](data/SOURCES.md) are derived from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, including data via [Protomaps](https://protomaps.com/). The spatial data, including [foliage-collisions.json](data/foliage-collisions.json), are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and access to the derived data with distributed builds. The street grade follows the [elevation model](data/ELEVATION.md).

The generator retains all 188 tree points in the extract. Of these, 154 use the supplied coordinates and 34 move by up to 1.60 m for clearance around the modelled street, gravel, buildings, furniture and neighbouring trees. Species, ages, sizes, pruning and grates are artistic estimates. Actual vegetation can differ, especially in private gardens.

| Planting | Count | Placement |
| --- | ---: | --- |
| Mapped trees | 188 | Original points or the nearest available spot found by a radial search. |
| City trees | 1,568 | Placed at the City of Prague greenery points (`kod_vp` 71) after every other pass, 104 procedural trunks within 3 m removed. Position is data, species and size are design. See [CityTrees](CityTrees/README.md). Data: „Datový podklad © IPR Praha“ (CC BY). |
| Additional trees | 1,948 (1,844 after the city trees) | Inferred from land cover and unpaved ground within 140 m of the route. Forest is denser than garden, meadow or residential land. |
| Shrubs and understorey | 2,450 | Inferred clumps in open ground, parks and woods. Four shrubs are excluded by the south parking court at Ženské domovy. |
| Surround planting | 415 | Pod Závěrkou and Na Konvářce, see below. Evergreen crowns from the 2025 aerial, re-formed garden trees, scrub and wood past the corridor, one weeping birch. |
| Hedge plants | 1,535 | Short runs following the grass boundary near homes. The setback allows for inferred doors, footpaths and drives. |
| Grass tufts | 18,020 | Small patches on unpaved verges and lawns, including 1,402 flowering tufts. The new Radlická pavement excludes two tufts after seeding. |

The [Na Konvářce gate](HillGates/README.md) replaces seven generic hedge plants and seven grass tufts with two planted strips behind the wall. To rebuild just that 80 m canopy section, use `python3 foliage.py --hill-frontage`.

## Pod Závěrkou and Na Konvářce planting

The photos show dense conifers (pine, cedar, spruce), ivy walls, garden trees and hedges, and the March 2025 leaf-off orthophoto shows where evergreen crowns stand (they stay dark blue-green while the other trees are bare). `surround_planting()` in `foliage.py` runs after every seeded pass with its own random sequence, so no earlier tree moves. Its inputs are in [data/trees-surround.json](data/trees-surround.json), made by [TreeSurround/survey.py](TreeSurround/README.md). Observed, design and unknown parts:

| Part | Count | Basis |
| --- | ---: | --- |
| Evergreen crowns on existing trees or new trunks (`evergreen`) | 171 | Observed: position and crown radius, from the aerial. Design: the form (spruce below 2 m crown radius, otherwise pine or cedar), height, trunk and tier. 256 dark crowns were detected. The other 85 fall on roofs, roads, close to the route, the gate or the South Gardens and are dropped. |
| Garden trees re-formed (`garden`) | 70 | Design. Existing generated trees within 45 m of either street become pine, cedar or spruce in the proportion the photos suggest. Trunk, collision box and position stay. |
| Scrub and wood past the corridor (`edge-scrub`, `edge-wood`) | 173 | OSM outlines (ways 1023590382, 1023590383, 1023590381, 374405582, 374405576, 1575468786, 1575468800 and others within 150 m of the streets). Tree points and species are design. |
| Weeping birch beside Na Konvářce 20 | 1 | Photo c17 and the survey sheet record it. The spot is placed by design 3 to 5 m from the footprint, away from the street. |

Forms: `pine` has a long bare stem and a few flat clumps of needles on side limbs. `cedar` is a spruce with broad, nearly level decks and blue-grey needles. `weeping` birch has a pale stem and long hanging strands. All three reuse the existing bough and leaf cells, so `LeafCanopy.png` is unchanged. Trees that this pass adds within 80 m of the driven route have no collision box (`SOFT_REACH`), so the hill frontage, gate and garden layers fitted to the existing boxes stay valid. The 80 solid new boxes are further out. The pass keeps clear of the route line (4.9 m), the HillGates cluster and the South Gardens box. Detail tiers follow the route as before, with tier 1 also within 22 m of either street. The triangle budget rose from 450,000 to 485,000. The baked pack went from 449,223 to 477,917 triangles.

## Shape and placement

- The tree mix includes 1,122 lindens, 731 black locusts, 431 spruces, 139 pines, 49 cedars and one weeping birch. Seeded drawing and modelling code generates all bark, branches, leaves, needles, grass, flowers and metalwork. Ground cover uses a separate random sequence after the trees and hedges so a change to the grass leaves their positions intact.
- Detail depends on distance from the reference route at bake time. The 202 trees within 20 m have flared roots and bending trunks. Linden and locust branches fork into smaller limbs with curved leaf clusters. Spruces grow irregular tiers of drooping boughs. A further 564 trees within 53 m use fewer branches. The 1,370 distant trees use simpler crossed crowns. Branches are static. Close inspection on a side road can reveal the flat leaf geometry.
- On Na Konvářce, lindens and black locusts in the 20–95 m bands use an upright crown with staggered side sprays. Shorter sprays branch from different heights and the sprays at limb tips vary in reach. The bake uses a separate seed for those changes and caps the area of each card at its original size. The closest trees retain their detailed branches and curved sprays. All tiers are baked in place, so moving the camera creates no tree transitions. [Crown study and comparisons](TreeStudy/README.md).
- The 74 iron grates fit only where a mapped trunk has enough clear pavement around it. Each grate follows the surrounding pavement triangles, with a 12 mm rim above the paving and a dark soil centre. The grates are decorative and share the pavement's driving surface.
- The corridor seed uses the original road and land cover layers. Na Knížecí and the southern extension have their own planting pass. Corridor plants and grates follow the current street triangles, including changes to the terrain caused by those extensions. Low plants follow the local slope. The minimum distance from a trunk collision box to the route line is 4.77 m. Only tree trunks block the car. A row in the collision file gives east X, north Z, half-width, half-length and yaw in degrees. Each upright trunk uses its radius for both horizontal half-extents.

## Geometry and materials

The packed mesh contains 562,517 triangles in 82 batches (477,917 before the city trees, 449,223 before the surround planting). Bark and leaves are grouped in 80 m route sections and grates in 400 m sections. The largest batch has 20,434 vertices.

| sRGB texture | Size | Use |
| --- | --- | --- |
| `LeafBark.png` | 512 × 1024 | Repeating fissured bark and lichen |
| `LeafCanopy.png` | 2048 × 2048 | 16 padded cells of cutout foliage, drawn on both sides with an alpha cutoff of 0.47 |
| `TreePits.png` | 512 × 512 | Grate ribs, slots, bolt heads, rust and the soil around the trunk |

UV V starts at the bottom. Keep the alpha channel of the foliage atlas intact.

## Breeze

The shared `LeafCanopy` material enables `PRAGUE_BREEZE` in the forward, depth and shadow passes. Keep the two vertex rows of each spray in the lower and upper halves of its atlas cell respectively. The shader pins the lower row to the stem or ground. Two waves move the tips horizontally by up to 36 mm on trees and tall shoots, 17 mm on shrubs and 11 mm on grass and flowers. Bark, grates and collisions stay fixed. The same rules apply to the [planted banks](Banks.md).

`_PragueBreezeTime` follows driving and walking time. Open the map or enter photo mode near a grassy verge to check that the tips and shadows stop together. The initial pose and static reflection captures use the original mesh.

## Rebuild and verify

Use Python 3.11 or newer with NumPy 2.3.5, Shapely 2.2.0 and Pillow 13.0.0 from this directory. The fixture generator also needs its [font](fixtures-design.md). All source layers are local. If the street or building entrances change, regenerate foliage before fixtures and the street so the final driving surface contains the latest trunk boxes.

```sh
python3 foliage.py
python3 fixtures.py
python3 street.py
python3 foliage.py --check-ground
```

Use `python3 foliage.py --geometry-only` for the first step to reuse existing PNGs. If a rebuilt street changes only the triangulation or heights under the same plants, run that geometry-only bake and the ground check against the new street. Both commands work without Pillow.

The generator checks trunk footprints, route clearance, unit normals, winding, triangle area, batch size and the 485,000 triangle budget. The read-only ground check compares the 2,216 trunk boxes, 24,141 roots and 2,221 grate surface vertices against the installed driving surface. The allowable vertical error is 1 mm. Rebuild the visible mesh after changing the script. Check leaf shadows, distant aliasing and cockpit sightlines in Unity on the target hardware.

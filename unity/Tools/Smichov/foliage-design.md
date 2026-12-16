# Trees and gardens in Smíchov

The row of street trees beside the Anděl shops has taller, pruned trunks to leave the signs visible. On the way up the hill, check the garden fronts and entrances around 2.18 km and 2.79 km. The higher lawns mix open grass, clipped hedges, broadleaf crowns and narrower conifers.

## What comes from the map

The [building, tree and land cover extracts](data/SURROUNDINGS.md), [road geometry](data/ROADS.md) and [route](data/SOURCES.md) are derived from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, including data via [Protomaps](https://protomaps.com/). The spatial data, including [foliage-collisions.json](data/foliage-collisions.json), are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and access to the derived data with distributed builds. The street grade follows the [elevation model](data/ELEVATION.md).

The generator retains all 188 tree points in the extract. Of these, 154 use the supplied coordinates and 34 move by up to 1.60 m for clearance around the modelled street, gravel, buildings, furniture and neighbouring trees. Tree species, ages, sizes and pruning are artistic estimates. Actual vegetation can differ, especially in private gardens.

| Planting | Count | Placement |
| --- | ---: | --- |
| Mapped trees | 188 | Original points or the nearest available spot found by a radial search. |
| Additional trees | 1,948 | Inferred from land cover and unpaved ground within 140 m of the route. Forest is denser than garden, meadow or residential land. |
| Shrubs and understorey | 2,454 | Inferred clumps in open ground, parks and woods. |
| Hedge plants | 1,542 | Short runs following the grass boundary near homes. The setback allows for inferred doors, footpaths and drives. |

## Shape and placement

- The tree mix includes 1,061 lindens, 709 black locusts and 366 spruces. Bark, branch geometry, leaves, needles and grass are generated from seeded drawing and modelling code.
- Detail depends on distance from the reference route at bake time. The 202 trees within 20 m have flared trunks, tapered forks and folded leaf clusters. A further 564 trees within 53 m use fewer branches. The 1,370 distant trees use simpler crossed crowns. Close inspection on a side road can reveal the flat leaf geometry. Branches are static.
- Each plant samples the actual street triangles. Low plants follow the local slope. The minimum distance from a trunk collision box to the route line is 4.77 m. Only tree trunks block the car. A row in the collision file gives east X, north Z, half-width, half-length and yaw in degrees. Each upright trunk uses its radius for both horizontal half-extents.
- The mesh pack contains 284,238 triangles in 80 batches grouped by material and 80 m route sections. The two sRGB textures are a repeating 512 × 1024 bark tile and a 2048 × 2048 foliage atlas with 16 padded cells. The foliage material renders both faces with an alpha cutoff of 0.47. UV V starts at the bottom.

## Rebuild and verify

Use Python 3 with NumPy 2.3.5, Shapely 2.2.0 and Pillow 13.0.0 from this directory. The fixture generator also needs its [font](fixtures-design.md). All source layers are local. If the street or building entrances change, regenerate foliage before fixtures and the street so the final driving surface contains the latest trunk boxes.

```sh
python3 foliage.py
python3 fixtures.py
python3 street.py
python3 foliage.py --check-ground
```

Use `python3 foliage.py --geometry-only` for the first step to reuse the existing PNGs. Both geometry-only mode and the ground check work without Pillow.

The generator checks trunk footprints, route clearance, unit normals, winding, triangle area, batch size and the 320,000 triangle budget. The read-only ground check compares all trunk boxes and 6,132 plant roots to the installed driving surface, allowing 1 mm vertical error. It checks placement data, so rebuild the visible mesh whenever changing the script. The packed geometry was inspected separately in WebGL. Check leaf shadows, distant aliasing and cockpit sightlines again in Unity on the target hardware.

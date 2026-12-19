# Mapped surroundings in Smíchov

The four files here describe the area around the Anděl to Pod Děvínem game route. Coordinates are in metres, with positive X east and positive Z north. The WGS 84 tangent plane starts at 14.403841° E, 50.072006° N, the same origin as the route table.

| File | Records | Meaning |
| --- | ---: | --- |
| `buildings.json` | 633 | Ground outlines. Seven interior rings describe courtyards or openings. |
| `parts.json` | 36 | Roof and building sections. Many overlap deliberately at different heights. |
| `landuse.json` | 112 | Areas including grass, parks, forest, residential blocks, platforms and pedestrian plazas. Areas may overlap. |
| `furniture.json` | 668 | Point features including 188 trees, 76 benches, 56 street lamps and 38 traffic signal locations. The extract holds 645. [HillFurniture](../HillFurniture/README.md) adds 23 mapped nodes by ID (OSM node plus 2^44): 17 street lamps, 3 recycling points, 1 waste basket and 2 bus stops. Re-running `extract_surroundings.py` drops them; run `HillFurniture/hill.py --furniture` afterwards. |

## What the data establishes

- Each polygon has `id`, `kind`, `height`, `minHeight`, `outline` and `holes`. Each ring is a flat list of alternating X and Z values. Closure is implicit. Exterior rings run counterclockwise in the X–Z plane. Hole rings run clockwise. Each point has `id`, `kind`, `x` and `z`. Treat IDs as strings from this tile release. They can include a suffix when clipping divides a polygon.
- A zero height marks an absent value. Of the 633 building outlines, 432 have a nonzero tile height and 201 lack height data. [Protomaps may infer a height](https://github.com/protomaps/basemaps/blob/11da474f32ed3328f68225639e7372ed77a69789/tiles/src/main/java/com/protomaps/basemap/layers/Buildings.java#L69-L79) of three metres per floor plus two metres. The tile does not distinguish an inferred value from an explicit height tag. Neither should be treated as a survey measurement.
- The two footprints at Zlatý Anděl are `35184402725535` and `35184402725536`. The northern tip has five stepped sections with tile heights of 14, 17, 20, 23 and 26 metres. Each section height measures the total above ground. Adding overlapping heights would exaggerate the building.
- A traffic signal or crossing may be placed on the road centreline in the source. Use it as a cue for the intersection. Check roadside clearance before adding any pole or physical obstacle. Mapped points are incomplete. Street widths, exact wall finishes, curb details and the age of individual features are unknown.
- The outline data describes modern Prague. All 633 ground polygons cleared the raw route line in the original extraction. The nearest edge is approximately 3.05 m from the line on Pod Děvínem around distance 2,786 m. Simulated bends, driveable widths, vehicle clearance and entrances still require separate testing.

## Source and licence

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/)**. These spatial extracts are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution visible and link to an accessible copy of the derived database when distributing a map or game based on these data. ODbL applies to the spatial data separately from the game's original code, art and sounds.

The input was a [Prague extract](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/public/maps/prague.pmtiles) from the 7 October 2026 Protomaps daily build, basemap 4.15.2. Its OSM replication timestamp is 2026-10-07T04:00:00Z. See the [provider's source and licence note](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/LICENSES.md#L43). Only the OSM layers were used. No online map, third-party application assets or live tile requests are needed to play.

## Rebuild

Use a Python 3.12 virtual environment. Download the [original map file](https://raw.githubusercontent.com/karelmartinek-a11y/GUEST_WEB/40613577f543f878644d7070faae09d9fe1677f2/public/maps/prague.pmtiles) once as `prague.pmtiles`. Its SHA-256 must be `e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae`. Both versions of the route CSV work because extraction uses only X and Z.

```sh
python3 -m pip install pmtiles==3.8.2 mapbox-vector-tile==2.3.0 shapely==2.2.0 numpy==2.3.5 protobuf==7.37.0 pyclipper==1.4.0
python3 extract_surroundings.py prague.pmtiles route-elevated.csv rebuilt
```

The script selects eight zoom-15 tiles, columns 17694–17695 and rows 11102–11105. It joins buffered copies by ID and kind on the native tile grid, simplifies by 0.75 tile units, then converts from Web Mercator into the local tangent plane. A tile unit here represents approximately 19 cm. Millimetre rounding in the output is for coordinate arithmetic. It does not imply millimetre positional accuracy.

The script keeps whole building polygons and selected street points within 140 m of the route line. For large land-use areas it tests each source outline against the same distance, then clips it to the local rectangle X −470 to 400, Z −2,210 to 245. This can leave separate parts of the same selected area. Polygons under 1 m² are omitted. No household addresses, phone numbers or shop names are exported.

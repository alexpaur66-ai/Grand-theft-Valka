# Street furniture in Smíchov

At Anděl, look west from the tram junction for the red Plzeňská plate, the two stop flags and the small lanterns on the plaza. On Radlická the streetlights carry some of the tram suspension wires. The shelter on Křížová near 1.77 km has a timber bench and an original Smíchov poster. The first uphill bends have lower lamps. Watch for the Pod Děvínem plate at about 2.43 km.

## What comes from the map

The [street alignment](data/SOURCES.md), [track lines](data/ROADS.md), [buildings and furniture](data/SURROUNDINGS.md) are derived from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, including the October 2026 [Protomaps](https://protomaps.com/) extract. The spatial extracts and the derived fixture locations in [fixture-collisions.json](data/fixture-collisions.json) are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and access to the data with public builds. Ground heights follow the [smoothed radar terrain](data/ELEVATION.md).

The generator starts with mapped points for benches, traffic signals, lights, metro entrances, stops, shelters, bins, post boxes, bike parking and parking entrances. It searches nearby for usable space. A symbol in a road can refer to an entire crossing. The visual pole can move several metres to reach the verge. The search prefers pavement on the original side and skips crowded sites. The positions shown in the game are design choices. Building fronts, slope and lane width are approximate.

The nearest matching label within 50 m supplies the transit stop name. The reference is the [December 2016 Prague GTFS archive](https://github.com/scabodi/thesis/tree/dc0eec23a778821f9c2af440c0dc43a0c8ddd5b8/data/prague) by Rainer Kujala, Christoffer Weckström and Richard Darst, [CC0 1.0](https://github.com/scabodi/thesis/blob/dc0eec23a778821f9c2af440c0dc43a0c8ddd5b8/data/prague/license.txt). The flags on the tram platform at Anděl show trams. The E6 entrance inside Zlatý Anděl belongs to the architecture mesh. Two free-standing signs point out the other mapped entrances. Stop types, street plate placement, sign design and schedules are illustrative. No live service or traffic information is displayed.

## What the game adds

| Feature | Count | Design choices |
| --- | ---: | --- |
| Streetlights | 153 | 19 near mapped points, 96 additional lamps along the drive and nine [hill lamps](LinkFurniture/README.md) on the return street. A further 29 come from the [hill furniture pass](HillFurniture/README.md): 17 mapped lamps west of Na Konvářce and 12 on Pod Závěrkou. The separate [station pack](Terminal/README.md) adds 12 by the terminal and Ženské domovy, 6 on Na Konvářce and 7 lights under bus platform roofs. |
| Entrance light | 1 | An inferred downlight fits in the 55 mm recess above the [Ženské domovy door](Domovy/README.md). Together with the street and station lights, 150 sources share eight active slots. |
| Tram suspension | 69 spans | Approximately 4.48 km of individual track lines, including both directions and branches. The contact wires sit about 5.55 m above the road. There are 142 drops, 108 separate masts and 30 attachments to lamps. Span positions and heights are estimates. |
| Traffic signals | 30 | Static lights. The aspect follows alignment with the game route. No signal phases, right of way or traffic control are simulated. |
| Street names | 14 | Original red enamel designs with the mapped Czech names. The plates stand on posts so they remain visible at estimated building setbacks. |
| Transit | 18 | Five tram flags, eight bus flags, two exterior metro signs and three glazed shelters. |
| Other furniture | 125 | 38 benches, 45 bollards, nine groups of bicycle stands, 19 bins, three post boxes, four parking signs and seven crossing signs. |
| Hill furniture | 13 | Five sign poles (two give-way, one parking, bend and slippery triangles, truck ban), three recycling bell rows, two bins, two Pod Děvínem stop flags and a shelter. See [HillFurniture](HillFurniture/README.md) for which positions are mapped and which are designed. |

All models and the poster were drawn procedurally for this project. The letters use rasterized [DejaVu Sans Condensed Bold](https://dejavu-fonts.github.io/License.html). No font files, photographs or transit agency assets are bundled.

## Two Radlická contact wire joins

Two pairs of tile ends left 4 cm and 25 cm gaps above the running track. The [16 December 2026 OpenStreetMap extract](../OverheadEvidence/osm-overhead-extract.json) puts the first pair within 10 cm of a single continuous tram way [1201211346](https://www.openstreetmap.org/way/1201211346) and the second within 10 cm of [464921460](https://www.openstreetmap.org/way/464921460). Both ways carry `electrified=contact_line`. These tags support a continuous track with overhead power. Actual wire routing, supports and section boundaries remain unverified. See [the source limits and ODbL attribution](../OverheadEvidence/README.md).

The generator adds four faces between each pair of existing open rings after placing the suspension. It preserves pole positions, hanger geometry, lamp colours and the ground obstacle list. The [join check](check_wire_seams.py) verifies both track associations and all eight edge connections per join in the final mesh. It covers only these two gaps.

## Rebuild and check

From this directory use Python 3, the same NumPy and Shapely versions as the street generator, Pillow and the DejaVu Sans Condensed Bold TrueType font. The package was checked with NumPy 2.3.5, Shapely 2.2.0 and Pillow 13.0.0. If the font cannot be located by name, pass `--font /path/to/DejaVuSansCondensed-Bold.ttf`. Without the DejaVu face, add `--keep-atlas` so older tiles keep their committed pixels. Generate the foliage collision file first for the complete tree exclusion test. The next step uses `street.py` to include the new solids in the driving surface data.

```sh
python3 fixtures.py --check
python3 fixtures.py
python3 check_wire_seams.py
python3 -m unittest discover -s Domovy -p test_portal.py
python3 street.py
```

- `Fixtures.bytes` is a PD01 mesh pack. The current build has 79 spatial and material batches and 137,532 triangles: the 63 original batches, then the 16 `Furniture Hill` batches of the [hill pass](HillFurniture/README.md). Its single sRGB atlas is `FixtureSigns.png`. UV V starts at the bottom. The atlas pads each edge to reduce colour bleed.
- Collision rows are `[x, z, halfWidth, halfLength, yawDegrees]` in metres. Facing north is 0° and east is 90°. Only solid objects take space. Shelter side walls, rear glass and seating are separate boxes so the front stays open. Overhead wires, sign faces and lamp arms have no separate ground collision.
- The generator rejects inverted and degenerate triangles after float32 conversion. It checks the original 442 boxes (and the 52 hill boxes appended after them) against the roadway, tree trunks, mapped crossings, nearby buildings and a 3.4 m buffer around the route. The closest box in this build is about 3.53 m from the line. The [return street placement checks](LinkFurniture/HOOKS.md) cover the ten additional boxes. This measures clearance to the reference polyline. Steering, suspended signs, kerb contact and the full car body still need a driving test.
- The written mesh and sign atlas were also inspected in a separate WebGL test renderer. Check signs from both sides in Unity, look for gaps beneath feet on steep pavement, and drive the two tight bends in each direction. The WebGL check cannot establish Unity performance or final material appearance.

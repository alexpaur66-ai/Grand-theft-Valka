# Street and tram detail

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**. The spatial extracts and route tables use the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The [archived Prague vector extract](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/public/maps/prague.pmtiles) comes from the Protomaps daily build of 7 October 2026, [credited in the archive](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/LICENSES.md#L43). The OSM replication timestamp is 2026-10-07T04:00:00Z.

## Coverage

The level-15 road layer contains 984 line features within 150 metres of the game's route. The extract includes road edges represented as separate carriageways, minor streets, 215 sidewalk lines, 68 crossings, 57 flights or sections of steps, and 75 pieces of tram track centreline. A continuous road or track may be split into several features. The source does not identify lane counts, widths, surfacing or track gauge.

- `roads.json` contains all 984 geometries. `tram.json` contains just its 75 tram sections.
- Each `features` entry contains a vector tile ID, street name when present, `kind`, `detail`, `access`, `bridge`, `tunnel`, `onewayTag`, `oneway` and an array of points named `xz`. Each point is [east, north] in metres, relative to 14.403841° E and 50.072006° N on the WGS 84 tangent plane. The ID is a vector feature identifier and can recur across parts. An empty attribute indicates the source supplied no value. `oneway` is true only for an explicit `yes` tag.
- `segments.csv` reports the nearest matching road of the same name at each of the 182 consecutive segment midpoints. The median distance to that second representation was 0.058 m and the largest was 0.268 m. Both representations use OSM and share the same underlying observations. This measures consistency, not physical accuracy. Road directions in merged tile geometry may differ from the original ways.

The first 95 m on Plzeňská are tagged as pedestrian. The approach to Radlická follows one side of the street. There are two tram tracks south on Radlická shown in the 2026 data. They turn west near Křížová. Some nearby streets pass underneath the route. The Mrázovka tunnel crosses near 1.08 and 1.31 km. Metro B crosses under the climb. None of the matched route sections is itself tagged as a bridge or tunnel.

The hill streets carry one-way tags. Driving the full free-play line in either direction takes liberties with accessibility, traffic directions and turn restrictions. Do not use the game as navigation.

## Outside the corridor

[terminal.json](terminal.json) extends the same extract at two locations. Roads touching the 150 m cut use the exact endpoints of the original features. At Na Knížecí it adds seven street sections, fifteen service sections, fifteen footways, three crossings and two track sections. The data also include platform and roof outlines, an adjacent footprint and thirteen transit points. The southern Na Konvářce continuation includes the last full segment across the terrain edge. Its centreline agrees with [the local grade fit](../konvarce_grade.py). The surface generator joins the extensions after simplifying the original district.

The [station notes](../Terminal/README.md) distinguish source geometry from estimated design. The Protomaps IDs identify features in the archived vector data. They can span several disjoint lines. Run the extraction check from this directory with the [surroundings dependencies](SURROUNDINGS.md) installed.

```sh
python3 terminal.py prague.pmtiles --check
```

## Rebuild

Use Python 3, `pmtiles==3.8.2`, `mapbox-vector-tile==2.3.0` and `shapely==2.2.0`. Place `projection.py`, `roads.py` and the ordered `route.csv` together. The script checks the SHA-256 of the archived input before processing.

```sh
python3 roads.py prague.pmtiles --route route.csv
```

The script clips feature buffers at tile boundaries, projects to local metres, clips to the 150 m route corridor, rounds to centimetres, and merges matching, directed and contiguous sections. Short endpoint gaps can remain at tile boundaries due to quantization. No third-party game assets, imagery or tile styling are included. The raw vector archive has SHA-256 `e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae`.

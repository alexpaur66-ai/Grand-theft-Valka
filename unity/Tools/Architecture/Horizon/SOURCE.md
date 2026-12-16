# Na Konvářce beyond the terrain edge

`horizon.json` contains 17 line features, 103 points in the game's `roads.json` schema. The X,Z pairs are metres east and north in the WGS 84 tangent frame centred at 14.403841° E, 50.072006° N. Treat identifiers as Protomaps feature IDs. A single ID can represent disconnected lines.

## Source and reuse

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep attribution visible and make the derived spatial data available under ODbL when distributing the game. The archive is the [pinned Prague extract](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/public/maps/prague.pmtiles) ([provider's licence note](https://github.com/karelmartinek-a11y/GUEST_WEB/blob/40613577f543f878644d7070faae09d9fe1677f2/LICENSES.md#L43)), OSM replication 2026-10-07T04:00:00Z. SHA-256 `e15e6b2ba1bda5ab7122a6b8b712c7732fc954c957f17d7d6bc8fe8bd031deae`. Only the zoom 15 roads layer contributes, columns 17694–17695, row 11105. No imagery or styles are included.

## Reproduction

Use the repository's `unity/Tools/Smichov/data` directory and the dependencies in its `ROADS.md` (`pmtiles==3.8.2`, `mapbox-vector-tile==2.3.0`, `shapely==2.2.0`). Run from this directory, replacing the two paths as needed.

```sh
python3 extract_horizon.py /path/to/prague.pmtiles /path/to/unity/Tools/Smichov/data --check
```

Omit `--check` to regenerate the JSON alongside the script. Its SHA-256 is `ebbb4f52161114ed7e971b5becc22713b88f00615fa852327f9839e4d6f429f8`.

The main crop spans X −113.36 to 151, Z −2310 to −2160. It follows 150 m of scenery south of the seam. A narrower strip X −113.36 to 54, Z −2160 to −2098 connects the roads, rail, steps and sidewalk to the original 150 m route corridor. The extractor removes that corridor before clipping, then uses `roads.features` to preserve tile vertices, round to centimetres and join contiguous directed pieces. Cropped endpoints can be interpolated. The five matches to `roads.json` are exact. The Na Konvářce feature duplicates `terminal.json`'s entire south record for alignment. Draw it only once. The source tile grid resolves roughly 19 cm. A street's width, elevation, materials, bridge clearance and direction of travel cannot be inferred reliably from these lines. No additional road is implied at a crop edge.

## Topology

- Na Konvářce 35184408235286 crosses Z −2160 at X ≈ 47.589. It continues 12.42 m to the three-way junction [47.23, −2172.41]. Its mapped sidewalk finishes at [40.12, −2112.07].
- To the east, Nový Zlíchov 35184394180290 runs 80.65 m to [123.68, −2185.43]. A 47.48 m path 35184485467590 connects to the next residential segment at [134.44, −2228.73]. Keep this gap free of road asphalt.
- To the southwest, unnamed residential 35184398371630 crosses under the 7.03 m railway bridge 35184380174211 at [27.337, −2203.307]. The railway on either side is 35184376412150. Grade separation matters. The westward road continues at [−54.78, −2231.83] as 35184895083740, then bends north into U Dívčích hradů 35184376798310 at [−75.52, −2133.14].
- Another path 35184485467590 leaves the southwest branch at [20.91, −2206.51]. The return path endpoint [−0.99, −2230.45] lies about 7 cm off that line. The exported vertices retain the source offset. The independent track in the extreme southwest corner is tagged as a path.

## What is shown

The detailed view starts where the driving mesh ends. It follows the three-way junction, the nearby sections of both branches and the eastern footpath. The rail deck sits on the mapped bridge axis. The near bearing extends 0.39 m beyond the mapped endpoint to keep the road opening clear. The approach tracks follow the mapped alignment for 33 m each way. Both are scenic. The scene leaves the full rail and road network beyond this view for later.

The existing edge elevations anchor an estimated vertical profile through the road cutting. The floor at the rail crossing is about Y 60.20 m in game coordinates. We used 65.25 m for the running surface of the rails. The lowest steel clears the rendered ground by over 4.20 m across a 6.30 m strip. These are checks on the model. The real bridge dimensions, materials, road grade, lighting, sidewalk widths and planting were not measured.

The mapped sidewalk ends before the bend. We continue the in-game mosaic strips to the turn to match the playable street. On the playable side, two paths and a garage apron have inferred connections to the pavement. The two unverified garage faces high on the grass slope use the existing window texture. The real doors and window arrangement remain unverified.

[Four matched views and two inspection angles](../../../../docs/unity/Na-Konvarce-south.jpg) use an offline Vulkan harness and the game’s shaders. The lower pair shows the scenery from beyond the playable area. The other views come from the stretch before the walking boundary. See [rebuild and tests](../README.md#rebuild-the-outer-blocks).

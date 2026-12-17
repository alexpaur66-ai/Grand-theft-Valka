# Lighting and the stop bin on Franty Kocourka and Pod Kesnerkou

Nine original hill lamps and one stop bin stand in the turf along the [310.8 m street](../DriveLinks/README.md). The lamp positions are estimates. The nearby Franty Kocourka stop has a mapped bin and stays unlit.

[Daytime driving and walking views](day.jpg) · [Night lighting](night.jpg)

These are offline Vulkan views of the baked game geometry and shaders. The stop view is from the right-hand footway. The lamp view faces a new post near the masonry wall. No live traffic is shown.

## What the map says (OpenStreetMap API, read 2026-12-17)

[evidence.json](evidence.json) keeps every public feature node within 40 m and every way within 25 m of the link centreline ([fetch_osm.py](fetch_osm.py)). All `addr:*` tags, contributor names and changeset ids are dropped.

- **Street lamps:** no `highway=street_lamp` node within 40 m of the link, and the two link ways carry no `lit` tag. The adjacent footway way 1000785344 (`footway=sidewalk`, 2.9 m from the centreline) and steps ways 1000785340 and 198726908 carry `lit=yes`. So lighting exists nearby, but no lamp position on the link is mapped. Every lamp here is a design placement.
- **Stop:** node 2048043643, `highway=bus_stop`, "Franty Kocourka", `ref:PID=U121Z1P`, at link station 265.8, 2.85 m off the centreline, tagged `bin=yes`, `bench=no`, `shelter=no`, `lit=no`. The bin stands beside the stop. This group adds no flag, bench or shelter.
- **Gates:** nodes 9237862417 (station 27.8) and 9237862418 (station 256.1), `barrier=gate`, `foot=permissive`, `motor_vehicle=no`. Their paths to the carriageway are kept clear.
- **Steps and paths touching the link:** steps 1000785338, 1000785340, 194280539, 198726908, 126771800; footways 1000785344, 1361279138; cycleway 1361268398. Kept clear for 12 m from the link.
- **Crossing:** node 30930843 at station 0 (`crossing=uncontrolled`, `kerb=flush`). Kept clear.
- **Trees:** no `natural=tree` node. Forest way 25540256 (`leaf_type=mixed`) lies 2.8 m from the link. The planner keeps the [fitted bank planting](../DriveLinks/planting.py) clear.
- **Signs:** no `traffic_sign` node. None are modelled. Both ways are `oneway=yes` and `motor_vehicle=destination` in a 30 zone, which implies signs somewhere, but their positions are not mapped.
- **Houses:** 28 building outlines within 25 m (15 `house`, 8 `garage`, 5 `residential`); 26 of them within 20 m (14 house, 8 garage, 4 residential). No `entrance` node is mapped within 200 m.

## Placement and verification

- [Placements](placements.json) follow the district hill-light spacing of 32 m. Each candidate can move up to 8 m along the street. The fitted lamps lie at stations 18, 48, 84, 112, 144, 175, 212, 241 and 304 m. The [excluded site](rejections.csv) at 272 m would encroach on a footway, cycleway, inferred doorway or the reserved 15 m dark zone around the stop. The nearest lens is 24.76 m from the stop in plan, beyond the shader's 19.49 m range. The bin stands 2.00 m from the mapped stop point.
- The solver uses the actual wheel terrain, walls, carriageway and raised footways. It keeps the 10 m junction sight disc, mapped access routes, fitted house outlines, inferred doors and drives, and all planting clear. Both the root and corners of each base have grass support. The lamp box has a half-width of 182 mm to contain its pedestal. The bin box has 252 mm to cover the rim.
- The installed boxes clear asphalt by at least 1.625 m and pavement by over 0.24 m. The complete arm footprints stay over 0.25 m clear of asphalt. Every solid and lens vertex projects at least 5.1 m from the new shrubs and saplings. The buried bases have over 86 mm of cover even on the downhill side.
- The ten models reuse the hill lamp and bin in `fixtures.Scene` and add 3,392 triangles in four section/material batches. The existing 59 batches retain their exact geometry. All 150 district lights share the same eight shader slots. The CPU selector allocated zero bytes in a 20,000-selection headless check. This does not measure in-editor or GPU frame time.
- All 36 driving replays and six full footway walks passed with the posts installed. Walk-up checks at 30, 60 and 144 Hz stop against each model and return to the sidewalk.

See [the bake order and commands](HOOKS.md).

## Sources and limits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), including `evidence.json`, `fixture/`, `placements.json` and `rejections.csv`. Terrain © ČÚZK DMR 5G, via [DriveLinks](../DriveLinks/README.md). The street widths, door and drive corridors, exact bin location and all lamp positions are design estimates. No on-site survey was made.

# Link furniture: street life on the Franty Kocourka to Pod Kesnerkou link

Tasks 329–331. A standalone, bake-time placement module for the 311 m one-way link designed in #248 (`unity/Tools/Smichov/DriveLinks/`, branch `agent/296-drive-links` at `2d48e87`). That alignment is copied read only into [fixture/](fixture/) with its provenance; no corrected alignment had been pushed when this was written. Nothing shared is changed and nothing is baked into a pack.

## What the map says (OpenStreetMap API, read 2026-12-17)

[evidence.json](evidence.json) keeps every public feature node within 40 m and every way within 25 m of the link centreline ([fetch_osm.py](fetch_osm.py)). All `addr:*` tags, contributor names and changeset ids are dropped.

- **Street lamps:** no `highway=street_lamp` node within 40 m of the link, and the two link ways carry no `lit` tag. The adjacent footway way 1000785344 (`footway=sidewalk`, 2.9 m from the centreline) and steps ways 1000785340 and 198726908 carry `lit=yes`. So lighting exists nearby, but no lamp position on the link is mapped. Every lamp here is a design placement.
- **Stop:** node 2048043643, `highway=bus_stop`, "Franty Kocourka", `ref:PID=U121Z1P`, at link station 265.8, 2.85 m off the centreline, tagged `bin=yes`, `bench=no`, `shelter=no`, `lit=no`. This is the one mapped street feature the group models: a bin beside the stop. No flag, bench or shelter is added (the stop name would need the shared sign atlas, and the brief asked for bus-free features).
- **Gates:** nodes 9237862417 (station 27.8) and 9237862418 (station 256.1), `barrier=gate`, `foot=permissive`, `motor_vehicle=no`. Their paths to the carriageway are kept clear.
- **Steps and paths touching the link:** steps 1000785338, 1000785340, 194280539, 198726908, 126771800; footways 1000785344, 1361279138; cycleway 1361268398. Kept clear for 12 m from the link.
- **Crossing:** node 30930843 at station 0 (`crossing=uncontrolled`, `kerb=flush`). Kept clear.
- **Trees:** no `natural=tree` node. Forest way 25540256 (`leaf_type=mixed`) lies 2.8 m from the link. The existing foliage generator already seeds trees from land cover, so no trees are added here; see Handoff.
- **Signs:** no `traffic_sign` node. None are modelled. Both ways are `oneway=yes` and `motor_vehicle=destination` in a 30 zone, which implies signs somewhere, but their positions are not mapped.
- **Houses:** 28 building outlines within 25 m (15 `house`, 8 `garage`, 5 `residential`); 26 of them within 20 m (14 house, 8 garage, 4 residential). No `entrance` node is mapped within 200 m.

## Clip first, then place

`Planner(path, junction, ground, exclusions)` accepts any ground with `sample(x, z) -> y or None` and any list of `(kind, id, polygon)` exclusions. A footprint is rejected, with a named reason, when it:

1. reaches within 0.30 m of the 4.9 m carriageway or the 6 m junction apron;
2. touches the estimated 1.3 m walking line beside the carriageway edge;
3. lies outside a 1.1 m furniture strip behind that walking line (verge walls start beyond it);
4. touches any zone: 10 m junction sight disc at node 26781914; gate, steps, footway and cycleway access; the crossing; the stop pole (0.6 m); every mapped outline plus 1.0 m (room for the houses being fitted); an inferred 1.5 m door path from each outline within 20 m to the carriageway and a 3.0 m drive in front of each garage within 5 m (doors and drives are **inferred**, not mapped); mapped walls and fences plus 0.5 m; every existing collision box near the link (shipped `Ground.bytes` obstacles and the Smíchov fixture, foliage, distance, garden, fleet and terminal tables) plus 0.3 m;
5. has no ground, or more than 0.18 m ground spread under its corners (the `fixtures.place()` rule);
6. crowds another placement (0.46 m, as fixtures), or, for lamps, comes within 16 m of another lamp or within 15 m of a node mapped `lit=no`.

Lamps follow the hill infill rhythm of `fixtures.lighting()`: every 32 m, alternating sides, searched ±8 m along and 0.35–0.85 m into the strip, with the other side allowed after ±4 m.

## Result on the #248 scratch ground

[placements.json](placements.json), [rejections.csv](rejections.csv):

- **9 hill lamps** at stations 18, 48, 84, 112, 144, 175, 212, 241 and 304 (two on the left, seven on the right of the legal direction). Station 272 found no position: footway 1000785344, cycleway 1361268398, an inferred door path and the stop's `lit=no` all block it, so there is a 63 m gap past the stop.
- **1 bin** 1.4 m from the mapped stop node (station 264.6, right side).
- Closest footprint to the carriageway edge 1.466 m. 3,392 triangles in 2 batches (solid, unlit), using `fixtures.Scene.lamp(hill=True)` and `.bin()` unchanged, so the colours and shapes match the existing hill lamps and bins. Collision rows: lamps 0.147 m half size, bin 0.234 m, as in `fixtures.py`.
- Rejected candidate poses are tallied by reason in `placements.json` (a pose can count under several reasons); `mapped_lit_no` and footway access are the commonest.
- **Ground:** the heights are on `LinkGround`, the #248 lidar-shaped road extended level sideways plus the 0.14 m kerb. On the shipped radar hill the same points sit 1.8–10.8 m lower than the ground (`lift_above_shipped_m`), which is the hillside cut #248 already reports. Do not place them on the shipped ground.

## Checks

```sh
python3 unity/Tools/Smichov/LinkFurniture/link_furniture.py --check
python3 -m unittest discover -s unity/Tools/Smichov/LinkFurniture
python3 unity/Tools/Smichov/LinkFurniture/link_furniture.py --obj /tmp/link-furniture.obj   # scratch preview
python3 unity/Tools/metadata.py
```

The 11 tests cover: outputs current; every production footprint inside the strip and clear of every zone; lamp spacing and the `lit=no` rule; the bin within 4 m of the mapped stop; no address tags in the evidence; determinism; and, on synthetic grounds, a flat street, a steep verge (all rejected for footing), an exclusion that wins, road and walking-line clipping and a hole in the ground.

Not run: Unity, a render, a walk or drive past the group, and any check against the final cut ground, verge walls or the 15 fitted houses (not available yet).

## Sources and limits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `evidence.json`, `fixture/`, `placements.json`, `rejections.csv`. Terrain in the fixture: ČÚZK DMR 5G (via #248). Measured: OSM positions and tags, the #248 centreline. Estimated: carriageway width, walking-line width, strip width, door and drive corridors, lamp rhythm and every lamp position. Not checked: real kerbs, real lamp positions, signs, actual entrances.

See [HOOKS.md](HOOKS.md) for integration.

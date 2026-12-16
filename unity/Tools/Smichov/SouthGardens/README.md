# South gardens of Na Konvářce (tasks 59–61)

After the Pod Děvínem turn, the survey of task 35 left two long runs with nothing near the eye: **east 29–94 m** (66 samples, split once at 82 m) and **west 94–150 m** (57 samples). Stations start at the junction and run south along way 35184408235286 and its spur, as in [the survey](../Konvarce/README.md). East is the left of a southbound driver, the downhill side with the pavement. West is the uphill bank. This folder adds eight small pieces of residential edge in a separate pack, `Resources/Smichov/SouthGardens.bytes`. Its collision rows are proposals only. Nothing has been baked into the shared ground.

```sh
python3 -I unity/Tools/Smichov/SouthGardens/build.py            # write the pack, rows, passable.json, WalkSteps.csv, camera-tops.csv, report.json
python3 -I unity/Tools/Smichov/SouthGardens/build.py --check    # rebuild in a temporary folder and compare
python3 -I unity/Tools/Smichov/SouthGardens/evidence.py         # rewrite evidence.csv and print the map summary
python3 -I unity/Tools/Smichov/SouthGardens/views.py            # offline renders in views/ (before and after)
python3 -I -B -m unittest discover -s unity/Tools/Smichov/SouthGardens
python3 unity/Tools/metadata.py
```

The scripts need the pinned numpy, shapely, scipy and Pillow from the [Smíchov README](../README.md). A build takes about 10 s and the renders about 35 s. Every input is committed. The OSM extract was fetched once (see below).

## 59 · What is there now

| Source | East 29–94 m | West 94–150 m |
| --- | --- | --- |
| OSM houses and garages (today's API data, `osm-extract.json`) | Houses set back about 15 m (ways 50215585 and 50215293), garage 50215350 at 7.6 m with its turn | Houses 18–21 m up the bank (ways 50215349 and 50215346) |
| OSM walls, fences, gates, hedges, paths to the houses | none mapped | none mapped |
| OSM land use | residential (way 1067747531) | residential (way 1067747531). The nearest scrub (1023590383) is 27 m away |
| #111 | Two slab-walk links at 53 and 63 m. Garage apron on the far side at 43 m | none |
| Installed contacts and people | A resident walks the pavement at 65–95 m. One trunk at 82 m | Lamp posts at 85, 121 and 153 m, 5.45 m out. Trunks at 93, 114 and 142 m. A resident walks the road edge at 128–147 m |
| Existing soft art (Terminal.bytes) | Hedges, thickets and flower spikes from `Terminal/hillplots.py` at 29–72 m | Meadow tufts and scrub along the first 5–12 m of the bank |

The task-35 survey counts only footprints and collision boxes. Since then, `Terminal.bytes` has filled much of both windows with soft planting, so few stations are now empty. The problem is that nothing built stands at eye height. `evidence.csv` lists, for each station and side, the tallest geometry above the ground in the strip 3.5–16 m from the centre line, off the paving and outside houses. Planting and built parts (walls, fences, posts, furniture) are listed separately.

| Stations with built geometry ≥ 0.9 m above ground | Before | After |
| --- | ---: | ---: |
| East, 66 stations | 15 | 27 |
| West, 57 stations | 1 | 19 |
| Any geometry including planting ≥ 0.9 m (east / west) | 51 / 45 | 54 / 48 |

The game footprints overlap OSM building ways with IoU 0.95–0.99 (printed by `evidence.py`). That only confirms the outline. It does **not** match any real house appearance, garden or boundary.

## 60 · What was built

Each piece belongs to one existing house, garden or access. No piece repeats the beds, hedges or stone walls of `Konvarce`. No planting was added anywhere.

| Key | Side, stations, offset | What | Anchored on | Height above ground | Triangles |
| --- | --- | --- | --- | --- | ---: |
| E1 | east, 52.6–52.9 m, 6.3–6.5 m | Letterbox on a steel post | #111 link to the north slab walk | 1.31 m | 50 |
| E2 | east, 63.3–63.7 m, 6.3–6.7 m | Rendered pier with a built-in letterbox and a pyramid cap | #111 link to the south slab walk | 1.30 m | 64 |
| E3 | east, 72.6–84.2 m, 5.8–8.6 m | Rendered plinth with painted flat bars between clinker piers. Taller gate piers with letterbox and bell, gate standing open, slatted timber bin store with two bins, and a short side return. Stops 1.9 m short of the garage turn | House 35184422304125 below the pavement | piers 1.36–1.48 m plus caps, 1.69 m max | 2,034 |
| W1 | west, 89.2–91.4 m, 5.3–11.2 m | Concrete stair of 15 treads (0.166 m rise) up the bank between stepped gabion cheeks, galvanised handrail, letterbox at the foot | House 35184422304181 at the top of the bank | rises 2.5 m, rail 0.92 m over the treads | 590 |
| W4 | west, 94.9–98.1 m, 12.1–12.9 m | Two painted T-posts with four washing lines | Garden above W1 | 2.29 m | 80 |
| W3 | west, 112.9–123.1 m, 13.5–14.6 m | White picket fence along the top of the bank, arched timber gate standing open | House 35184422304178, 21 m back | pickets 1.0 m, arch 2.7 m | 1,314 |
| W2 | west, 134.5–137.5 m, 13.2–15.8 m | Timber summerhouse on a stone plinth with a tiled gable, uphill door and paired windows facing the street | Garden south of 35184422304178 | ridge 3.50 m above the low corner | 212 |
| W5 | west, 142.8–145.2 m, 14.3–15.4 m | Log store under a lean-to roof, stacked log ends facing the road | Same garden, further south | 2.25 m | 932 |

**Total 5,276 triangles** (budget 30,000), 8 opaque batches on `Smichov/FacadeLime` with vertex colours, 81 kB compressed. W1 ends about 2.6 m before the west window. It leads to the house at 87 m, and the bank inside the window is taken by tufts and trunks until 94 m.

Most of the vertical variation comes from the bank. The fence, gate arch, summerhouse and log store on the west stand 2.5–4 m above the road. That puts them in the driver's view through the side window instead of below the sill. On the east the ground falls away, so the piers, gate, letterboxes and bin store sit at eye height from the pavement.

**Measured, estimated and unverified.** The road, paving, house footprints, contacts, lamp posts, walkers and ground are measured or installed data. Every piece is an estimate: positions, sizes, materials and colours. No photograph, street imagery or survey of these gardens was used. No address, name or number appears anywhere. The letterbox name cards are blank.

## 61 · Collisions, openings and walking

`proposed-collisions.json` uses the same convention as `garden-collisions.json` and `Konvarce/proposed-collisions.json` (x, z, half width, half length, yaw in degrees clockwise from north, metres). It contains **hard parts only**:

- `stone`, 17 rows: plinth bays, clinker piers, the side return, both gabion cheeks of the stair and the summerhouse with its plinth.
- `garden`, 21 rows: letterbox post and pier fronts, the gate leaf of E3, the bin store, picket panels and posts, the arched gate leaf, washing-line posts and the log store.

Every row follows its mesh closely. The tests require that the vertices inside each row cover at least 70 % of it, and that each row reaches the ground to within 7 cm. Treads, the stair landing, the gate sill, the summerhouse roof overhang, the washing lines and both gate swings are **passable**. `passable.json` lists them with their corners. `camera-tops.csv` gives the highest point over each row, in the format of `Resources/Smichov/CameraTops.csv`, for a later camera merge. That file has not been edited here.

Clearances (all from `report.json`; the build fails below the limit):

| Rule | Limit | Least value |
| --- | ---: | ---: |
| New solid to any installed collision box (poles, trunks, plot edges) | 0.90 m | 1.25 m (W1 to the trunk at 93 m) |
| Any new geometry to paving triangles | 0.30 m | 0.34 m (E1) |
| To house footprints | 0.90 m | 5.62 m |
| To the walking lines of residents | 0.70 m | 1.31 m (E3, pavement walker) |
| To moving-car lanes | 2.40 m | 3.77 m |
| To #111 links and slab walks | 0.35 m | 0.45 m (E1) |
| Garage turn and door sight line kept by `Terminal/hillplots.py` | no overlap | 1.89 m |
| Vertices of other packs within 0.1 m of a new footprint | 0 | 0 |
| Between pieces | 0.90 m | 4.06 m |

Openings, the station ranges with no new geometry (`passable.json`):

| Side | Stations | Length |
| --- | --- | ---: |
| East | 29.0–52.6 (hillplots planting) | 23.6 m |
| East | 52.9–63.3 between the two letterboxes | 10.3 m |
| East | 63.7–72.6 | 8.9 m |
| East | 84.2–94.0, garage 35184422304182 and its turn | 9.8 m |
| West | 98.2–112.9 | 14.8 m |
| West | 123.1–134.5 | 11.5 m |
| West | 137.5–142.8 | 5.3 m |
| West | 145.2–150.0 | 4.8 m |

Both gates have 1.10 m between posts. Including open leaves and projecting caps, the tightest collision gaps are 0.953 m at E3 and 1.011 m at W3. The 1 m stair has 0.980 m clear between the gabion rows. The washing lines and projecting bars clear the bank by at least 1.90 m.

`Resources/Smichov/WalkSteps.csv` lists the 15 pedestrian support rectangles in order uphill. The first five fields use the same metre and yaw conventions as the solid rows. The last field gives the absolute Y of the visible tread in game metres. The final two treads span the 0.90 m landing. The tests compare the corners against the baked mesh and check both ends against the installed ground. Vehicle ground remains unchanged.

**Walking test.** A 0.1 m grid of the strip 22 m either side of the line marks every cell blocked by an installed box, a house or a new solid. Free cells keep 0.45 m, half the 0.9 m passage, from all of them. The test labels the region connected to the paving. Before and after, it reaches the area behind both gates, the top of the stair, the summerhouse door, the washing line, both #111 slab walks, the #111 garage apron, the apron of garage 35184422304182 and the sight line of door 35184422304126. **No cell reachable before is cut off afterwards**, apart from cells next to the new solids. Slopes are not considered. The bank is steeper than a real path in places.

## Views

`views/` holds offline painter's renders made with the renderer of `Konvarce/views.py`. They use the installed ground, houses, gardens, fixtures, Terminal and Foliage packs with vertex colours and one sun. Cutout planting is drawn as shrunken, green-tinted leaf cards, so the existing hedges and meadow show in both versions. These are **not Unity captures**: no textures, shadows, sky or post-processing.

- `east.jpg` / `east-before.jpg`: driver's eye (1.115 m over the lane), southbound and northbound on the east side.
- `west.jpg` / `west-before.jpg`: the same for the bank.
- `details.jpg` / `details-before.jpg`: standing eye (1.74 m) at the gate pier, the foot of the stair, the post letterbox and the summerhouse.

## For integration (Astra)

- The game does not load `SouthGardens.bytes` yet. Runtime loading, as `art.Load("Smichov/Konvarce", …)` in `PragueGame.cs` does for Konvarce, is left to the runtime owner, along with any LOD or camera handling.
- `proposed-collisions.json` needs to be read by `street.py` to add the rows to `Ground.bytes`. After that bake, the clearance test against installed boxes would also see these rows. `build.py` would then need an exclusion of its own previous rows, like `Konvarce.layer.neighbours`. That step is not implemented, because nothing is baked yet.
- `camera-tops.csv` can be appended to the shared `CameraTops.csv` if the chase-camera rule should apply to these edges.
- Rebuild order once integrated: street bake, then `build.py`, then `build.py --check`.

## Sources and licence

- Spatial data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Most inputs come from the committed Protomaps extract (see [SURROUNDINGS.md](../data/SURROUNDINGS.md)). `osm-extract.json` is a reduced copy of the OSM API 0.6 `map` call for bbox 14.4029,50.0525,14.4052,50.0547, downloaded 2026-12-16. It is projected with `data/projection.py` and keeps selected building, road, land use, natural, barrier, access and leisure attributes. The retained names identify streets. Addresses are dropped. `evidence.py --fetch FILE` rebuilds it from a saved response.
- Ground heights and stair levels use the installed `Ground.bytes`, adapted from ČÚZK, 2026, ZABAGED® DMR 5G ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)); see [ELEVATION.md](../data/ELEVATION.md).
- All geometry and colours are original work with no external art.

## Limits

- Not checked in a Unity editor or player. The `unity/Checks/Packs` decoder check was not run because no .NET SDK is available here. The tests repeat its winding rule in Python.
- The rows are not in `Ground.bytes`, so walkers and the car pass through the new pieces until the street bake.
- Walking on the treads requires the runtime to load `WalkSteps.csv` separately from the vehicle ground.
- None of the pieces is evidenced as real. If street-level references become available, check the E3 fence line and the W1 stair first, because they imply property access.

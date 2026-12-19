# Na Konvářce frontage survey (task 35)

The longest run of bare samples on the climb is **left at 2,145–2,200 m**. On the right it is **2,333–2,363 m**. These are candidates for the [task 35](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7770944195) driver’s-seat review. This tool checks the district in plan view. It produces no images and cannot establish what a driver sees.

```sh
python3 -I unity/Tools/Smichov/Konvarce/frontage.py           # rewrite gaps.csv and samples.csv
python3 -I unity/Tools/Smichov/Konvarce/frontage.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
```

The survey runs offline with the Python 3 standard library.

## Where to look

Coordinates are on the centre line in metres, +X east and +Z north. Left and right follow the drive uphill from Křížová to Pod Děvínem. The table shows the three longest runs per side.

| Side | Stations (m) | Bare samples | From X, Z | To X, Z | Grade | Mapped land cover | Building hits at 15–45 m |
| --- | --- | ---: | --- | --- | ---: | --- | --- |
| Left | 2,145–2,200 | 56 | 66.62, −1853.63 | 15.68, −1865.83 | 8.9% | residential | 35, nearest 18.0 m |
| Left | 2,109–2,143 | 35 | 85.37, −1823.36 | 68.15, −1852.33 | 8.6% | residential | 12, nearest 38.1 m |
| Left | 2,202–2,233 | 32 | 13.76, −1865.28 | −14.65, −1852.93 | 9.3% | residential | 20, nearest 18.5 m |
| Right | 2,333–2,363 | 31 | −73.15, −1884.73 | −57.76, −1910.47 | 9.5% | residential | 30, nearest 17.1 m |
| Right | 2,400–2,427 | 28 | −35.13, −1939.53 | −28.63, −1964.65 | 8.8% | residential | 0 |
| Right | 2,141–2,165 | 25 | 69.52, −1850.89 | 49.90, −1864.36 | 8.7% | forest | 0 |

Tree trunks about 11 m from the centre line at stations 2,144 and 2,201 separate those three left runs. The last column counts sample rays that reach a building footprint in a separate check using only buildings and extending the ray from 15 to 45 m. These hits do not affect the gap ranking.

The **south continuation** starts at station 0 at the junction, facing south. Longest left run (53 samples) at 29–81 m, from (−20.06, −1992.65) to (1.82, −2039.65). Longest right run (57 samples) at 94–150 m, from (8.55, −2050.77) to (34.91, −2100.04). Z near −2100 marks the original survey extent. The survey makes no claim about where the road ends or the frontage beyond this point.

| Stretch and side | Samples | Bare | Building | Garden | Tree trunk | Fixture |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Route left | 360 | 270 | 82 | 0 | 3 | 5 |
| Route right | 360 | 204 | 109 | 35 | 7 | 5 |
| South left | 151 | 123 | 27 | 0 | 1 | 0 |
| South right | 151 | 125 | 14 | 11 | 1 | 0 |

## How to read the CSVs

- [samples.csv](samples.csv) records both sides at whole metres, including 2,068 and 2,427 on the route and 0 through 150 on the original south way. At each station the survey tests the entire perpendicular segment from 3.5 to 15 m off the centre line. Contact at either end, grazing an edge or starting inside counts. Courtyard interiors are open. The closest hit wins before rounding `hit_d` to 0.1 m. `bare` means no footprint or garden, tree trunk or fixture collision intersects this segment. Parked cars are checked independently across the full segment. Land cover is sampled at its midpoint.
- [gaps.csv](gaps.csv) ranks runs of at least four consecutive bare samples on the same side. Both station endpoints count. `length_m` estimates coverage as sample count × 1 m, so 2,145–2,200 gives 56 samples with 55 m between the first and last. `parked_car_m` counts those samples with a car. `facing_deg` gives the compass bearing towards that side at the middle sample. `grade_pct` uses the route height difference divided by the station difference. The south way has no height profile here.

## Inputs and limits

| Committed file | Used for |
| --- | --- |
| [Route.csv](../../../Assets/PragueDrive/Resources/Smichov/Route.csv) | Drive line, stations and current fitted heights |
| [roads.json](../data/roads.json) | Original south continuation, way `35184408235286` |
| [buildings.json](../data/buildings.json), [landuse.json](../data/landuse.json) | Footprints with holes, mapped land cover |
| [garden-collisions.json](../data/garden-collisions.json), [foliage-collisions.json](../data/foliage-collisions.json), [fixture-collisions.json](../data/fixture-collisions.json) | Garden fences and beds, tree trunks, street fixtures |
| [fleet-collisions.json](../data/fleet-collisions.json) | Parked cars |

Spatial data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), including extracts via Protomaps. The survey CSVs are derived data under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [route](../data/SOURCES.md) and [surroundings](../data/SURROUNDINGS.md). Grades use the [fitted profile](../data/ELEVATION.md) derived from ČÚZK DMR 5G, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

Features can fall between stations. Terrain, banks, shrubs and canopies can fill a view despite a bare sample. Use the baked ground for fitting geometry.

The [garden boundaries](../Gardens.md) and much of the [planting](../foliage-design.md) are inferred artwork. A separate live OSM check reported on 2026-12-16 found two retaining walls and one gate in the area (14.4024, 50.0525 to 14.4062, 50.0562). The closest reported wall, way 542664297, approached the route before this stretch near station 2,056. That query is outside the committed inputs. Preserve forests, open ground and access routes. Neither a gap nor a residential land-cover label verifies a real property boundary.

## What the driver sees

![Six uphill views of Na Konvářce from the GT eye position](../../../../docs/unity/Na-Konvarce-survey.jpg)

The separate visual check at [c3862e6](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/c3862e63d69379423e7eb9c49dbf942d15f4e862) shows a garage and open grassy slope at 2,178 m, and a door high on the bank at 2,335 m. Retain the garage approach, tree trunks and access to that door. Consider short, stepped edges near the houses and space for planting either side of the entrance.

To match the [GT eye positions](../../Survey/Views/README.md), call `Route.eye` at the six labelled stations. In reading order the yaw offsets are −25°, −29°, −27°, −28°, +29° and +30°. Pitch is 2° above horizontal and vertical field of view is 68° at 16∶9. The offline Vulkan renderer uses the game's baked geometry, shaders and simulated walkers. It omits the cockpit, moving traffic, wind, interface and Unity post-processing. These views document the model and do not verify real-world appearances or Windows performance.

# Boundary layer `Smichov/Konvarce` (tasks 36–38, revised in 47–49)

The [garden comparison](../../../../docs/unity/Smichov-gardens.jpg) shows the street before and after planting. The survey above records the baseline. `layer.py` reads `gaps.csv` and places gardens on the left of the climb at 2,108–2,234 m and on the right at 2,332–2,364 m and 2,399–2,428 m. The existing woodland on the right at the lower end stays open.

The game loads `Resources/Smichov/Konvarce.bytes`. The street baker reads 74 solid edges from `proposed-collisions.json`. The foliage and openings in `passable.json` remain passable. Rebuilding the layer against the resulting ground excludes exactly one instance of each previous edge when testing neighbours. A duplicate still fails.

For the chase and photo cameras, `CameraTops.csv` bounds each solid by the highest triangle overlapping its footprint in the corresponding hard-surface batch. A rising camera arm can pass over that edge if the ray clears its top by more than 22 cm at first contact. The low camera, walker and vehicle retain normal contact. The photo checks cover the raised house at 2,335 m, a low view and a passing vehicle.

```sh
python3 -I unity/Tools/Smichov/Konvarce/layer.py            # rebuild the pack, proposed-collisions.json and passable.json
python3 unity/Tools/Smichov/street.py                       # include the hard edges in Ground.bytes
python3 -I unity/Tools/Smichov/Konvarce/layer.py --check    # rebuild in a temporary folder and compare byte for byte
python3 -I unity/Tools/Smichov/Konvarce/views.py            # offline renders in views/ (add --without for the before sheets)
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
python3 unity/Tools/metadata.py
```

Needs the pinned numpy, shapely and Pillow from the [Smíchov README](../README.md). The build takes about 10 s.

## Placement

- **Assumption, open with Astra:** no wall or fence is mapped here, so the boundary line is inferred. It runs 0.62 m behind the outer edge of the paved surfaces (road, pavement, paths, gravel), only inside residential land cover, only on the grass of the installed `Ground.bytes` and only within 9 m of the drive line. Forest, park, industrial and other non-residential cover stays open.
- **One row per side.** Where two candidate lines follow near-parallel edges (at 2,108–2,125 m a path runs beside the pavement), the line nearer the road is kept and the other is cut back 1 m clear of it. Checked at every 0.25 m: at most one row.
- **Individual gardens with lawn between.** Each boundary chain is split into plots. Plots next to a mapped path, the service drive or the garage approach on the left are short stone walls (3.2–4.6 m) whose piers frame the opening. The other plots follow a seeded cycle: a planted bed (4.5–9.5 m), a low clipped hedge (4–8 m) or open lawn (2.5–5 m). The cycle does not repeat a treatment in consecutive plots, but a hedge that does not fit falls back to a bed, so two beds can still follow each other. Every plot ends at 1.0–2.2 m of open lawn. Each plot has its own setback from the line (beds 0, 0.35, 0.7 or 1.1 m; hedges 0.25–0.9 m), bed depth (0.5–1.55 m), taper (one end 50–100 % of the other), edging and finish.
- **Openings at the trunks.** Nothing within 3 m (along the road) of the trunks at 2,144 and 2,201 m.
- Kept clear: the door and garage approaches that `gardens.py` infers by 0.35 m, mapped buildings by 0.9 m, every existing collision box by 0.6 m (any geometry) and **0.9 m (new solid boxes)**, paving triangles by at least 0.3 m, side carriageways by 5 m plus their half width for junction sight lines. A bed's corners must all project into its window, and its back corners onto the same stretch as its front (no wrapping round a bend).
- No addresses, names, numbers, cars or shop fronts.

## Solid and passable

`proposed-collisions.json` keeps its path and its two groups, now **solid parts only**, in the `garden-collisions.json` convention (x, z, half width, half length, yaw in degrees; metres):

- `stone`: wall panels with their coping, piers, rendered returns (half width at most 0.27 m).
- `garden`: the bed edging strip (half width 0.14 m), fence posts, gate posts, pots and the bird-box post.

The planting, soil and hedges have no box. `passable.json` lists each of them as `soft` with its side, stations and plan corners, and every opening per side with its station range and the clear distance between the geometry either side. The walking passage is 0.9 m: the player's 0.56 m body (Astra, issue #7) plus an estimated 0.17 m per shoulder for turning. Every new solid keeps 0.9 m from every installed collision box and from the solids of other plots.

| Opening kept (side, station) | Stations with no new geometry | Clear width |
| --- | --- | ---: |
| Left, trunk at 2,144 m | 2,141.0–2,147.2 | 7.55 m |
| Left, service drive 2,169 m and garage approach 2,178 m | 2,161.9–2,178.0 | 18.77 m |
| Left, trunk at 2,201 m | 2,198.0–2,204.0 | 6.04 m |
| Left, path gate 2,220 m | 2,218.5–2,221.8 | 3.30 m |
| Left, path and garage at the window end | 2,233.0–2,234 | to window end |
| Right, path to the door on the bank, 2,346 m | 2,344.1–2,348.2 | 4.16 m |
| Right, 2,108–2,234 m | all | forest to about 2,162 m, then houses close to the road |

The full list (22 openings) is in `passable.json`.

## Result (checked by `--check --report` and the tests)

| Check | Before (adb98cb) | After |
| --- | --- | --- |
| Left of the climb | 11 continuous stone runs, 121.6 m | 14 plots: 5 short stone walls (19.9 m, all at path, drive or garage openings), 6 beds, 3 hedges; 14 openings |
| Right of the descent | 7 bed runs, 44.5 m, whole-bed boxes | 6 bed plots with openings, edging-only boxes |
| Triangles | 7,070 stone + 7,928 garden = 14,998 | 984 stone + 6,310 garden + 7,140 planting = **14,434** (budget 60,000), 369 kB compressed |
| Batches | 2, opaque static, `Smichov/FacadeLime` with vertex colours | Two opaque batches and one two-sided `Smichov/LeafCanopy` cutout |
| Solid to installed solid | 0.605 m (bed box at 2,400 m) | **0.905 m** |
| Any geometry to installed boxes | 0.605 m | 0.797 m |
| Rows per station | 2 at 2,108–2,118 m | 1 |
| Furthest station of the last bed | 2,434.3 m (wrapped the junction) | 2,420.9 m (window ends 2,428 m) |
| Paving, drive line, buildings, approaches, side roads | 0.35, 4.95, 0.90, 0.36, 4.89 m | 0.35, 4.95, 1.38, 0.36, 4.89 m |
| Ground fit | no run end floats; footings at most 0.46 m below grass | no run end floats (max 0.000 m); lowest part 0.39 m (stone) and 0.21 m (garden) below grass; lowest top at a run end 0.16 m above grass |
| Winding | agrees with normals | `unity/Checks/Packs` validates the mesh normals. Fence wires face the street. Leaves and blossoms use the same material as the district foliage. |

Other packs: 0 vertices of Gardens, Bank, Fixtures or Houses inside the footprints buffered by 0.2 m; no overlap with any installed collision box. Every mesh vertex lies inside a solid box or a passable extent.

## Views

`views/` holds offline painter's renders made by `views.py` from the installed `Ground.bytes`, `Houses.bytes`, `Gardens.bytes` and this pack, with vertex colours and one fixed sun. They are **offline renders, not Unity captures**: no textures, foliage (so no trunks), banks, shadows or lighting from the game. Hedges look darker here than they will with the game's ambient light. `stone.jpg` (left of the climb) and `garden.jpg` (right of the descent) are at the driver's eye over the travel lane; `*-before.jpg` repeat them without the layer. `details.jpg` shows four views from the pavement.

## Limits and not modelled

- The boundary line, materials, heights and planting of the gardens are artwork that suggests residential scale. They do not reproduce any real boundary. No photograph or street imagery was used for them. The street walls below are the one exception: their types come from photographs and aerials.
- Hedging and planting are soft. Hard edging, fence posts and pots have collision. Pot bases and flower roots follow individual soil triangles on the slope.
- The south continuation gaps (66 m left and 57 m right) are not modelled.
- Not checked in a Unity editor or player.

## Street walls (`walls.py`)

![Four offline views of the street walls](views/walls.jpg)

`walls.py` adds the walls and fences seen in photographs and in the March 2025 IPR Praha aerials. It is called from `layer.write_all`, so they are one more batch (`Konvářce street walls`, opaque `Smichov/FacadeLime`, vertex colours) in `Konvarce.bytes`. `layer.py --check` therefore rebuilds and compares them with the pack. `walls-source.json` holds the OSM way geometry the module reads; every other input is already committed (Ground, buildings, collision layers). Run `python3 -I unity/Tools/Smichov/Konvarce/walls.py` for a report per run; `views.py --walls` rewrites `views/walls.jpg`; `test_walls.py` checks the contacts.

Each run follows the outer paving edge (0.6 m behind it) on one side of a mapped street, only on installed grass, and drops every piece within 0.45 m of an installed solid box, 0.6 m of a footprint, 0.25 m of paving or 0.35 m of an inferred door or garage approach, so access, drives and gates stay open. Every pier and panel steps with the grass triangles.

| Run | Type | Status | Result |
| --- | --- | --- | --- |
| Pod Závěrkou, bend by no. 2 | pale stucco wall, piers | type observed (3D view, aerial); stretch and heights by design | 46 m of line, 3 contacts |
| Pod Závěrkou, left going up, by no. 3 | buff brick plinth, piers, dark slat panels | type observed (photo c00, no coordinates); stretch by design | 27 m, 8 |
| Pod Závěrkou, in front of 3a–3e | retaining wall with light piers, 0.6–2.2 m on the street side | observed (3D view); height by design | 51 m, 23 |
| Na Konvářce, west of the climb to the top bend | black steel palisade on a low concrete wall, light pillars | type observed (photo c17); stretch by design | 239 m of line, 30 (most of the west side is taken by the garden layer) |
| Na Konvářce, east, upper part | brick pillars, brown timber boards | type observed (photo c17); stretch by design | 43 m, 19 |
| Na Konvářce, east, lower part | horizontal log retaining wall on grey steel posts | type observed (photo c17); stretch by design | 65 m, 16 |
| OSM way 542664297 | stone-faced retaining wall | line **measured** (411 m in OSM, 342 m of it within 75 m of the drive line, 129 contacts built); lower side faces the viewer, height and finish by design | up to 3.0 m visible |

The pack gains 8,892 triangles (one batch; the pack is 27,882 triangles, 618 kB compressed). Piers carry their own contacts; the slat, picket and board infill is solid in the contact boxes. The contacts are written to the new `walls` group of `proposed-collisions.json` (228 boxes with `walls_top_m` for `CameraTops.csv`). **`street.py` does not read this group yet** (it is outside this change), so until `Ground.bytes` is rebaked the walls are visible but not solid. `walls-street-patch.md` in the hand-off folder lists the two lines `street.py` needs. `neighbours()` already excludes the `walls` group from the garden layer's own clearance test after that bake.

Not done: ivy on the brick wall, the red guard rail and chain-link of photo c00, the grey construction fence of photo c01, the 215 m and 301 m walls and the gate on the far side (OSM 542664294, 1532977110, 1503643182) and the real stairs (see `STEPS-PLAN.md` in the hand-off folder).

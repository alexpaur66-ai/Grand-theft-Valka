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

# Boundary layer `Smichov/Konvarce` (tasks 36–38)

Render-only boundary artwork for three gaps found above. `layer.py` reads `gaps.csv` and dresses left ranks 1–3 (stations 2,109–2,233 m, merged into one window across the two tree trunks that split them) and right ranks 1 and 2 (2,333–2,363 m and 2,400–2,427 m), each padded by 1 m. It writes one optional PD01 pack, `unity/Assets/PragueDrive/Resources/Smichov/Konvarce.bytes`. The pack is not registered in the runtime: Astra does that and the combined bake.

```sh
python3 -I unity/Tools/Smichov/Konvarce/layer.py            # rebuild the pack and proposed-collisions.json, print the report
python3 -I unity/Tools/Smichov/Konvarce/layer.py --check    # rebuild in a temporary folder and compare byte for byte
python3 -I unity/Tools/Smichov/Konvarce/views.py            # offline renders in views/ (add --without for the before sheets)
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
python3 unity/Tools/metadata.py
```

Needs the pinned numpy, shapely and Pillow from the [Smíchov README](../README.md). The build takes about 15 s.

## Placement

- **Assumption, open with Astra:** no wall or fence is mapped here, so the boundary line is inferred. It runs 0.62 m behind the outer edge of the paved surfaces (road, pavement, paths, gravel), only inside residential land cover, only on the grass of the installed `Ground.bytes` and only within 9 m of the drive line. Forest, park, industrial and other non-residential cover stays open, including the forest on the right at 2,122–2,165 m.
- Kept clear: the door and garage approaches that `gardens.py` infers from the house generator by 0.35 m (this keeps the garage at 2,236 m and its approach open), mapped buildings by 0.9 m, every existing collision box (gardens, trees, shrubs, poles, signs, parked cars, distance scenery) by 0.6 m, paving triangles by at least 0.3 m, side carriageways by 5 m plus their half width for junction sight lines. Where a path or drive crosses the line the run stops a further 0.35 m short.
- Plots change at every opening and every 11–19 m (seeded by station), and each plot takes its own finish, age and colours. No addresses, names, numbers, cars or shop fronts.

## Left of the climb, 2,109–2,233 m (task 36)

Four related finishes on a wall 0.34 m thick: random rubble plinth with a cast coping, a low stone plinth with a rendered upper wall and tiled saddle coping, coursed ashlar blocks, and a plinth with a brick soldier course. Panels are about 2.35 m long. Each panel's coping sits a fixed height above the highest grass under it, so the top steps with the 10% climb, and each footing goes 0.12 m below the lowest grass. Stone piers mark panel joints. At the two mapped paths (about 2,220 and 2,232 m) and the start of the wedge the ends carry taller rendered piers with a cap and, where the grass allows, a 0.7–1.35 m rendered return that turns back into the plot to frame a recessed gate. No gate leaf is drawn. The service drive at about 2,169 m stays open over 18.8 m.

## Right of the descent, 2,333–2,363 m and 2,400–2,427 m (task 37)

Small garden edges instead of walls: brick-on-edge, old timber sleepers or irregular dry stone, 0.14–0.29 m high. Behind each edge a soil bed 0.5–1.25 m deep rises towards the plot and drops back to the lawn. The planting is mixed leaf clumps in four of eight greens, silver and purple, some flowering in two of six colours, and low clipped shrubs. The boundary details are modest: a leaning post-and-wire fence on some plots, timber gate posts without a leaf at the path, a pair of terracotta pots, and a bird box on a post. The short run by the existing garden fence at 2,361 m is too narrow for a bed and is left plain.

## Result (checked by `--check --report` and the tests)

| Check | Result |
| --- | --- |
| Batches | 2: `Konvářce stone frontage` and `Konvářce garden edges`, opaque, static, existing `Smichov/FacadeLime` texture with vertex colours |
| Triangles | 7,070 stone + 7,928 garden = 14,998 (budget 60,000), 309 kB compressed |
| Runs and plots | 11 stone runs, 121.6 m, 7 plots, all 4 finishes; 7 garden runs, 44.5 m, 4 plots, all 3 edgings. Neighbouring plots never share a finish |
| Clearance | paving 0.35 m, drive line 4.95 m, buildings 0.90 m, door and garage approaches 0.36 m, existing objects 0.605 m, side roads 4.89 m beyond the sight band |
| Other packs | 0 vertices of Gardens, Bank, Fixtures or Houses inside the footprints buffered by 0.2 m |
| Gates | path openings 3.30 m and 4.16 m between the nearest pieces; the drive 18.8 m |
| Ground fit | every vertex and both ends of each run sampled on the installed grass triangles; no end floats (max 0.000 m), lowest part at most 0.46 m below grass (buried footings), lowest top at a run end 0.18 m above grass |
| Winding | every triangle agrees with its normals, the rule in `unity/Checks/Packs` |

`proposed-collisions.json` lists the footprint rectangles in the `garden-collisions.json` convention. It is **not** read by `street.py` or the runtime, so cars and walkers pass through the layer until a collision plan is agreed. Every mesh vertex lies inside those rectangles.

## Views

`views/` holds offline painter's renders made by `views.py` from the installed `Ground.bytes`, `Houses.bytes`, `Gardens.bytes` and this pack, with vertex colours and one fixed sun. They are **offline renders, not Unity captures**: no textures, foliage, banks, shadows or lighting from the game. `stone.jpg` and `garden.jpg` show an approach and a close view in each direction from the driver's eye over the travel lane. `details.jpg` shows four views from the pavement. `*-before.jpg` repeat the driving views without the layer.

## Limits and not modelled

- The boundary line, materials, heights and planting are artwork that suggests residential scale. They do not reproduce any real boundary. No photograph or street imagery was used.
- The south continuation gaps (66 m left and 57 m right) are not modelled. Astra owns the road beyond the current cut near Z −2100.
- Not checked in Unity: no editor or player was available here, and `dotnet` was not installed, so `unity/Checks/Packs` did not run. The tests repeat its winding rule in Python.

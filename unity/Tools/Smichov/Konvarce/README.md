# Na Konvářce bare frontage survey (task 35)

Task 35 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7770944195). Find the longest bare frontage on each side of the drive between stations 2,068 m (turn from Křížová) and 2,427 m (Pod Děvínem), and check the south continuation of Na Konvářce separately. This folder only reads committed data. It adds no geometry and changes no runtime, collision or shared file.

```sh
python3 -I unity/Tools/Smichov/Konvarce/frontage.py           # rewrite gaps.csv and samples.csv
python3 -I unity/Tools/Smichov/Konvarce/frontage.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
```

Python 3 standard library only, under a second offline.

## Inputs, all already in the repository

| File | Used for |
| --- | --- |
| `unity/Tools/Smichov/data/route-elevated.csv` | Drive line, stations and heights for the grade |
| `unity/Tools/Smichov/data/roads.json` | South continuation, way `35184408235286`, from the Pod Děvínem junction to the cut near Z −2100 |
| `unity/Tools/Smichov/data/buildings.json` | Building footprints |
| `unity/Tools/Smichov/data/garden-collisions.json`, `foliage-collisions.json`, `fixture-collisions.json` | Existing garden walls and fences, trees and shrubs, poles and signs |
| `unity/Tools/Smichov/data/fleet-collisions.json` | Parked cars, reported but not counted as frontage |
| `unity/Tools/Smichov/data/landuse.json` | Mapped land cover at the middle of each sample ray |

All are © OpenStreetMap contributors via Protomaps, ODbL 1.0, as recorded in [SOURCES.md](../data/SOURCES.md) and [SURROUNDINGS.md](../data/SURROUNDINGS.md). The outputs are derived data under the same terms.

## Method

1. Step along the line every 1 m. Left and right are relative to the direction of travel: uphill from Křížová on the route, southward from the junction on the continuation.
2. Cast a ray square to the line from 3.5 m to 15 m off the centre line, in 0.5 m steps. A sample is **bare** if the ray meets no building, garden run, tree or shrub collision, or fixture. The first hit and its distance are kept in `samples.csv`.
3. Runs of at least 4 m of bare samples are listed in `gaps.csv`, ranked by length per side. Coordinates are metres, +X east, +Z north, on the centre line. `facing_deg` is the compass bearing from the road towards that side. `grade_pct` is the climb along the gap from the elevated route. The continuation has no height data, so its grade is blank.

## Result

Coverage of the 360 route samples per side: left 274 bare, 82 building, 3 fixture, 1 foliage. Right 207 bare, 110 building, 34 garden, 5 foliage, 4 fixture. The south continuation is mostly bare on both sides (124 and 125 of 151).

Worst gaps on the route:

| Side | Stations | Length | From X, Z | To X, Z | Grade | Land cover | Behind the 15 m band |
| --- | --- | ---: | --- | --- | ---: | --- | --- |
| left, facing about S | 2,109–2,233 | 125 m | 85.4, −1823.4 | −14.7, −1852.9 | 10.1% | residential | houses from 18 m back on 66 of 125 samples |
| left | 2,068–2,107 | 40 m | 107.6, −1789.5 | 86.2, −1821.5 | 6.8% | industrial, residential | buildings from 27.5 m |
| right, facing about SW | 2,333–2,363 | 31 m | −73.2, −1884.7 | −57.8, −1910.5 | 4.7% | residential | houses from 17.5 m on 30 of 31 samples |
| right | 2,400–2,427 | 28 m | −35.1, −1939.5 | −28.6, −1964.7 | 5.7% | residential | no building within 45 m |
| right | 2,141–2,165 | 25 m | 69.5, −1850.9 | 49.9, −1864.4 | 10.2% | forest | none within 45 m |

On the continuation the longest runs are 66 m on the left (chainage 29–94 m, −20.1, −1992.7 to 8.6, −2050.8) and 57 m on the right (94–150 m, 8.6, −2050.8 to 34.9, −2100.0), both residential.

## Limits

- Plan view only, not a road-level render. Heights, terrain, banks and render-only planting are ignored, so a sample can be bare in this survey yet show grass or a planted bank in the game. Look at each gap from the seat before modelling. The [reference view tool](../../Survey/Views/README.md) gives the seat eye convention.
- The band is measured from the centre line, not the baked kerb.
- "Forest" and the wide gaps with no building behind them may be genuine open space or woodland. The brief asks to keep those open, so they are listed but are not a recommendation to fill them.
- Existing barriers: the repository has no wall or fence extract for this stretch beyond its own garden runs. A live OpenStreetMap map query on 2026-12-16 for the area (bbox 14.4024, 50.0525 to 14.4062, 50.0562) found two retaining walls and one gate. The nearest, way 542664297, comes within 8.4 m of the line only at about station 2,056 m, before this stretch. None of that query was committed. Walls added by tasks 36 and 37 would therefore not sit on a mapped barrier and need a sourced reference or Astra's agreement.
- No photograph or street imagery was used. Nothing here claims what a real boundary looks like.

# Boundary layer `Smichov/Konvarce` (tasks 36–38)

Render-only boundary artwork for three gaps found above. `layer.py` reads `gaps.csv` and dresses left rank 1 (stations 2,109–2,233 m) and right ranks 1 and 2 (2,333–2,363 m and 2,400–2,427 m), each padded by 1 m. It writes one optional PD01 pack, `unity/Assets/PragueDrive/Resources/Smichov/Konvarce.bytes`. The pack is not registered in the runtime: Astra does that and the combined bake.

```sh
python3 -I unity/Tools/Smichov/Konvarce/layer.py            # rebuild the pack and proposed-collisions.json, print the report
python3 -I unity/Tools/Smichov/Konvarce/layer.py --check    # rebuild in a temporary folder and compare byte for byte
python3 -I unity/Tools/Smichov/Konvarce/views.py            # offline renders in views/ (add --without for the before sheets)
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
python3 unity/Tools/metadata.py
```

Needs the pinned numpy, shapely and Pillow from the [Smíchov README](../README.md). The build takes about 7 s.

## Placement

- **Assumption, open with Astra:** no wall or fence is mapped here, so the boundary line is inferred. It runs 0.62 m behind the outer edge of the paved surfaces (road, pavement, paths, gravel), only inside residential land cover, only on the grass of the installed `Ground.bytes` and only within 9 m of the drive line. Forest, park, industrial and other non-residential cover stays open, including the forest on the right at 2,122–2,165 m.
- Kept clear: mapped buildings by 0.9 m, every existing collision box (gardens, trees, shrubs, poles, signs, parked cars, distance scenery) by 0.6 m, paving triangles by at least 0.3 m, side carriageways by 5 m plus their half width for junction sight lines. Where a path or drive crosses the line the run stops a further 0.35 m short.
- Plots change at every opening and every 11–19 m (seeded by station), and each plot takes its own finish, age and colours. No addresses, names, numbers, cars or shop fronts.

## Left of the climb, 2,109–2,233 m (task 36)

Four related finishes on a wall 0.34 m thick: random rubble plinth with a cast coping, a low stone plinth with a rendered upper wall and tiled saddle coping, coursed ashlar blocks, and a plinth with a brick soldier course. Panels are about 2.35 m long. Each panel's coping sits a fixed height above the highest grass under it, so the top steps with the 10% climb, and each footing goes 0.12 m below the lowest grass. Stone piers mark panel joints. At the two mapped paths (about 2,220 and 2,232 m) and the start of the wedge the ends carry taller rendered piers with a cap and, where the grass allows, a 0.7–1.35 m rendered return that turns back into the plot to frame a recessed gate. No gate leaf is drawn. The service drive at about 2,169 m stays open over 18.8 m.

## Right of the descent, 2,333–2,363 m and 2,400–2,427 m (task 37)

Small garden edges instead of walls: brick-on-edge, old timber sleepers or irregular dry stone, 0.14–0.29 m high. Behind each edge a soil bed 0.5–1.25 m deep rises towards the plot and drops back to the lawn. The planting is mixed leaf clumps in four of eight greens, silver and purple, some flowering in two of six colours, and low clipped shrubs. The boundary details are modest: a leaning post-and-wire fence on some plots, timber gate posts without a leaf at the path, a pair of terracotta pots, and a bird box on a post. The short run by the existing garden fence at 2,361 m is too narrow for a bed and is left plain.

## Result (checked by `--check --report` and the tests)

| Check | Result |
| --- | --- |
| Batches | 2: `Konvářce stone frontage` and `Konvářce garden edges`, opaque, static, existing `Smichov/FacadeLime` texture with vertex colours |
| Triangles | 5,158 stone + 6,520 garden = 11,678 (budget 60,000), 264 kB compressed |
| Runs and plots | 11 stone runs, 122.3 m, 7 plots, all 4 finishes; 7 garden runs, 44.8 m, 4 plots, all 3 edgings |
| Clearance | paving 0.348 m, drive line 4.95 m, buildings 1.19 m, existing objects 0.605 m, side roads 4.89 m beyond the sight band |
| Other packs | 0 vertices of Gardens, Bank, Fixtures or Houses inside the footprints buffered by 0.2 m |
| Gates | path openings 3.02 m and 3.90 m between the nearest pieces; the drive 18.8 m |
| Ground fit | every vertex and both ends of each run sampled on the installed grass triangles; no end floats (max 0.000 m), lowest part at most 0.44 m below grass (buried footings), lowest top at a run end 0.22 m above grass |
| Winding | every triangle agrees with its normals, the rule in `unity/Checks/Packs` |

`proposed-collisions.json` lists the footprint rectangles in the `garden-collisions.json` convention. It is **not** read by `street.py` or the runtime, so cars and walkers pass through the layer until a collision plan is agreed. Every mesh vertex lies inside those rectangles.

## Views

`views/` holds offline painter's renders made by `views.py` from the installed `Ground.bytes`, `Houses.bytes`, `Gardens.bytes` and this pack, with vertex colours and one fixed sun. They are **offline renders, not Unity captures**: no textures, foliage, banks, shadows or lighting from the game. `stone.jpg` and `garden.jpg` show an approach and a close view in each direction from the driver's eye over the travel lane. `details.jpg` shows four views from the pavement. `*-before.jpg` repeat the driving views without the layer.

## Limits and not modelled

- The boundary line, materials, heights and planting are artwork that suggests residential scale. They do not reproduce any real boundary. No photograph or street imagery was used.
- The south continuation gaps (66 m left and 57 m right) are not modelled. Astra owns the road beyond the current cut near Z −2100.
- Not checked in Unity: no editor or player was available here, and `dotnet` was not installed, so `unity/Checks/Packs` did not run. The tests repeat its winding rule in Python.

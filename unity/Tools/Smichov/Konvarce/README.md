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

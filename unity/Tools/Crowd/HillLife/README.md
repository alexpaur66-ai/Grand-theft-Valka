# Hill life · residents on Na Konvářce and the way up (tasks 215–217)

Five residents use the hill's slopes, an overlook and a garden opening. The crowd generator appends `HillLife.csv` at indices 216–220, after the original 213 residents and the three Ženské domovy rows. The placement follows [tasks 215–217](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7792821152).

```sh
python3 -m pip install numpy shapely                       # as Tools/Smichov
python3 -I unity/Tools/Crowd/HillLife/hill_life.py          # regenerate the study
python3 -I unity/Tools/Crowd/routes.py                     # bake Promenades.csv
python3 -I unity/Tools/Crowd/HillLife/hill_life.py --check  # validate the study and production suffix
python3 -I -m unittest discover -s unity/Tools/Crowd/HillLife -v
python3 -I unity/Tools/Crowd/HillLife/hill_life.py --cost   # current resident pack
```

Placement uses the first 216 production rows, the installed ground and walk steps, the crowd generator's map layers and route samples, and `Konvarce/passable.json`. Rebuilding against the installed rows (221, or 223 with the two DomovyLife/Pavement bench-conversation rows after them) uses the same baseline, and `--check` compares only rows 216–220. `--cost` reads `Crowd/Residents.bytes`, or accepts a path to a different wardrobe pack.

## Where the hill is empty (215)

The hill area is the clear pavement (the same `routes.surroundings()` mask the crowd uses) within 49 m of the drive route from 2,075 m to its end, plus the south continuation box of Na Konvářce. A 2 m grid marks cells at least 15 m from every existing resident span. [`gaps.csv`](gaps.csv) groups them.

Finding: the hill is already fairly well covered by the 23 existing residents in that area. Along the route itself the nearest resident is usually 4–15 m away. Only six pockets of 24–72 m² pass the 15 m test. The largest are on the east side at the foot of the climb (route ≈ 2,093 m, 42 m from anyone) and at the west hairpin (route ≈ 2,675 m). No row was placed at the hairpin because no span there passed the grade, surface and spacing rules.

## The five hill residents

| Index | Role | Where | Routine | Evidence from the bake |
| ---: | --- | --- | --- | --- |
| 216 | walk | route ≈ 2,120 m, 88.89, −1824.74 → 79.70, −1844.29 | Walks down the rise and back up | 21.6 m span, 1.81 m height change, 8.4% grade, largest 25 cm ground step 2.1 cm |
| 217 | wait | route ≈ 3,165 m, −140.40, −1604.84, heading 160° | Overlook pause facing downhill | ground 3.4 m lower 25 m ahead, with an unobstructed 30 m plan ray |
| 218, 219 | chat pair | route ≈ 2,200 m, 14.34, −1869.19 and 13.15, −1868.85 | Two neighbours beside the opening on the left when facing uphill | 6.04 m gap between plots at stations 2,197.96–2,204.00 m, with a 1.34 m sampled aisle and a continuous 0.9 m passage |
| 220 | walk | route ≈ 3,178 m, −138.07, −1596.28 → −153.38, −1581.01 | A second climb, passing the overlook | 21.6 m span, 1.90 m height change, 8.8% grade, largest step 2.4 cm |

The pair uses the gap between generated planting plots in `Konvarce/passable.json`. The positions, routines and groupings are artistic choices. Both residents project into the same opening's station interval on the declared side of the route.

## Checks (217)

The placement test checks clear pavement, resident spacing above 0.98 m, at least 4 m from the garden flat arrival and 6 m from the parked GT space at route 2,542 m. Walkers stay within a 14% grade and a 6 cm ground step over 25 cm. Their bodies clear `WalkSteps.csv`. Each possible umbrella carrier has at least 0.55 m from a box. The garden pair leaves a continuous 0.9 m passage on the same sidewalk.

- The 240-second, 30 Hz scratch replay advances walkers at their own pace. The minimum body gap from a new resident to anyone outside the intentional chat pair is 7.08 m. Ground changes by at most 1.2 cm per 0.1 s. [Measurements](report.json)
- The Crowd check verifies production order, partner linkage, pavement, yielding and gait. The regression test independently projects each chatter onto the drive line and checks the published opening's side and interval. The FootTraffic and Umbrellas checks use the combined table.

## Draw cost

`StreetCrowd` uses one skinned renderer per resident. `--cost` reports the base, added and combined triangle totals for each level of detail using the actual mesh pack. Three hill residents are candidates for umbrellas. The [Umbrellas check](../../../Checks/Umbrellas) measures the deterministic subset and canopy geometry. These are mesh counts. GPU frame times require a player run.

Native play and canopy clearance against render-only tree foliage remain outside these checks.

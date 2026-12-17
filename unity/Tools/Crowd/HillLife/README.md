# Hill life · residents on Na Konvářce and the way up (tasks 215–217)

[Tasks 215–217](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7792821152) ask where the hill walks are still empty and for a small set of distinct routines that use the rise, an overlook or a garden entrance. This folder measures the gaps and proposes five extra rows. **The shared crowd is unchanged.** `HillLife.csv` uses the `Promenades.csv` format and is meant to be appended after the existing rows.

```sh
python3 -m pip install numpy shapely                       # as Tools/Smichov
python3 -I unity/Tools/Crowd/HillLife/hill_life.py          # rewrite gaps.csv, HillLife.csv, report.json
python3 -I unity/Tools/Crowd/HillLife/hill_life.py --check  # fail if any output is stale (about 7 s)
python3 -I -m unittest discover -s unity/Tools/Crowd/HillLife -v   # 7 tests
```

Inputs, all committed and read only: `Crowd/Promenades.csv`, `Crowd/Residents.bytes`, `Smichov/Ground.bytes`, `Smichov/WalkSteps.csv`, the map layers and route samples used by `Tools/Crowd/routes.py` (imported, not edited), and `Tools/Smichov/Konvarce/passable.json`.

## Where the hill is empty (215)

The hill area is the clear pavement (the same `routes.surroundings()` mask the crowd uses) within 49 m of the drive route from 2,075 m to its end, plus the south continuation box of Na Konvářce. A 2 m grid marks cells at least 15 m from every existing resident span. [`gaps.csv`](gaps.csv) groups them.

Finding: the hill is already fairly well covered by the 23 existing residents in that area. Along the route itself the nearest resident is usually 4–15 m away. Only six pockets of 24–72 m² pass the 15 m test. The largest are on the east side at the foot of the climb (route ≈ 2,093 m, 42 m from anyone) and at the west hairpin (route ≈ 2,675 m). No row was placed at the hairpin because no span there passed the grade, surface and spacing rules.

## The rows (216)

| Index | Role | Where | Routine | Evidence from the bake |
| ---: | --- | --- | --- | --- |
| 213 | walk | route ≈ 2,120 m, 88.89, −1824.74 → 79.70, −1844.29 | Uses the rise: starts at the top and walks down, then back up | 21.6 m span, 1.81 m height change, 8.4% grade, largest 25 cm ground step 2.1 cm |
| 214 | wait | route ≈ 3,165 m, −140.40, −1604.84, heading 160° | Overlook pause facing downhill | ground 3.4 m lower 25 m ahead; a 30 m plan ray is clear of every obstacle box |
| 215, 216 | chat pair | route ≈ 2,200 m, 16.32, −1862.27 and 15.13, −1861.93 | Two neighbours by a garden opening | beside a 6.04 m opening between plots in `passable.json`; pavement 2.2 m wide across the pair |
| 217 | walk | route ≈ 3,178 m, −138.07, −1596.28 → −153.38, −1581.01 | A second climb, passing the overlook | 21.6 m span, 1.90 m height change, 8.8% grade, largest step 2.4 cm |

Five different wardrobe styles are used. The "garden opening" is a gap between the generated planting plots of the Konvářce layer, not a surveyed gate. Positions, routines and groupings are artistic choices, like the rest of the crowd. Indices assume the 213-row file on `main`. If another change appends rows first (for example the three Ženské domovy rows in #197, which are about 1.5 km away), append these after them and rerun the tool: it re-checks spacing against whatever base it reads.

## Checks (217)

Each row must: lie inside the clear pavement mask; stay more than 0.98 m from every other resident span (the `routes.py` rule); stay at least 4 m from the garden flat arrival point (21.80, −2068.60) and 6 m from the parked GT space at route 2,542 m; keep a 0.23 m body off every `WalkSteps.csv` tread; and, for walkers, stay on baked pavement (never asphalt or a hole) with no 25 cm step above 6 cm and no grade above 14%. People who carry an umbrella when wet (roles 0 and 1) must be at least 0.55 m from every obstacle box, the 0.50 m canopy plus 5 cm. The pair leaves at least 0.9 m of passage beside it. All are in `report.json`.

- **Scratch replay** (in `hill_life.py`): 240 s at 30 Hz, walkers ping-pong at their own pace without yielding, which is the worst case. The new people and the 11 existing residents within 60 m never come within 0.80 m of another body (gap after two 0.23 m radii). Walkers' ground height changes by at most 1.2 cm per 0.1 s, so no floating or snapping on the slope.
- **Real crowd check with the rows appended** (scratch, not committed): `dotnet run --project unity/Checks/Crowd -c Release` passes every line, before and after.

  | Line | main (213) | with HillLife (218) |
  | --- | --- | --- |
  | clear of roads and obstacles | 15,425 points | 15,651 points |
  | visible at six starts | 101, min spacing 1.14 m | 106, min spacing 1.14 m |
  | GT approaches, yielding poses | 1,065 / 123,770, 142 occlusion fallbacks | 1,090 / 127,139, 144 occlusion fallbacks |
  | live walking stances, slide p95 after correction, 60 Hz | 249, 10.8 cm | 265, 12.3 cm |
  | same at 10 Hz | 243, 8.6 cm | 258, 10.3 cm |

  The slide p95 rises 1.5–1.7 cm with the two sloped walks. It still passes, but watch it on the hill.

## Draw cost

One `SkinnedMeshRenderer` per resident, so five more renderers. All five in the detailed range (within 20 m) is 95,382 triangles; all five far is 9,918. When wet, three umbrellas add about 2,550 triangles each near and 136 far (from the umbrella section of `Crowd/README.md`). The rows form two groups about 1 km apart along the route (about 320 m in plan), so at most three are in the detailed range at once. GPU time was not measured.

## Not checked

- No Unity editor or player run; no rendering of the rows.
- The replay does not run `StreetLife` yielding; the Crowd check above does.
- Hill benches: the [bench study](../../BenchStudy/README.md) finds no free seat on the hill (KO01–KO36 are all rejected), so there is no bench access to protect there. If a new hill bench lands, rerun with it in `Promenades.csv`.
- Overhanging tree canopies are not tested against umbrellas beyond the obstacle boxes.

## Integration

Append the five data rows of `HillLife.csv` to `unity/Assets/PragueDrive/Resources/Crowd/Promenades.csv`, or add the same five calls at the very end of `routes.place()`, after the locker customer, if the generator should own them (the integrator's choice). Adding them earlier would shift existing indices. Then run the Crowd, FootTraffic and Umbrellas checks.

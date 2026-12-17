# Ženské domovy · more life at the court and the E2 stairs (tasks 185–187)

[Tasks 185–187](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791859183) ask for a few individual routines at the north court, the metro openings or the cycle stands, using the existing crowd roles. This folder measures where the current crowd leaves Ženské domovy empty, proposes three rows for `Crowd/Promenades.csv` and tests them in a scratch replay. Tasks 224–226 added them to the production table, see Integration below.

```sh
python3 -m pip install numpy shapely     # as Tools/Smichov
python3 -I unity/Tools/Crowd/DomovyLife/domovy_life.py           # print coverage, rewrite rows.csv (about 5 s)
python3 -I unity/Tools/Crowd/DomovyLife/domovy_life.py --check   # fail if rows.csv is stale
python3 -I -m unittest discover -s unity/Tools/Crowd/DomovyLife -v
dotnet run -c Release --project unity/Tools/Crowd/DomovyLife/Replay
sh unity/Tools/Crowd/DomovyLife/scratch_checks.sh /tmp/domovylife   # Crowd, FootTraffic, Umbrellas on the merged table
```

The generator first rebuilds the 213 production rows with `Tools/Crowd/routes.py` and stops if they differ from the committed `Promenades.csv`. All spacing checks therefore run against current data.

## 185 · Measured coverage

Coverage is the distance from a mapped point to the nearest resident's span or standing point, and the number of residents within 10 m. The zone figure is the largest distance from any 0.5 m cell of clear pavement (the `routes.py` walkable area) to a resident. Mapped points are from [`DomovyEdge/sources.json`](../../Smichov/DomovyEdge/sources.json) and [DomovyStudy](../../Smichov/DomovyStudy/README.md).

| Place | Before: nearest, within 10 m | After |
| --- | --- | --- |
| Main entrance, node 3808331000 | 2.71 m, 3 | 1.04 m, 4 |
| E1 metro opening (−34.05, −361.77) | 3.20 m, 3 | unchanged |
| **E2 metro opening (−38.60, −420.79)** | **15.99 m, 0** | 3.37 m, 2 |
| Cycle stands, node 2499135997 | 1.72 m, 4 | unchanged |
| Lift gate, node 338726882 | 8.41 m, 1 | unchanged |

| Zone, largest gap | Before | After |
| --- | --- | --- |
| **Court central path**, footway 377460101 | **11.34 m** | 1.73 m |
| E2 surroundings, box x −50…−25, z −432…−405 | 21.00 m | 15.07 m |

The two underused places are the E2 stair mouth and the central court path to the main door. The cycle stands already have one person pausing beside the bicycle and a conversation 5 m east, so nothing was added there. The remaining E2-box gap is on the strip west of the mouth towards Za Ženskými domovy.

## 186 · The three rows

[`rows.csv`](rows.csv) has the same columns as `Promenades.csv`. Sizes, build and phase use the `routes.py` formulas with their own seed (185), so the existing rows are not reshuffled.

| Row (0-based after the 213) | Style, role | Where | Notes |
| --- | --- | --- | --- |
| 213 · court-entrance walker | 9, walk at 1.24 m/s | (−80.26, −353.41) → (−76.76, −372.85), on footway 377460101 | Walks to within 1.04 m of the main entrance node and back to Ostrovského. 19.75 m span. |
| 214 · E2 metro walker | 10, walk at 1.31 m/s | (−28.39, −414.68) → (−41.00, −417.52), on sidewalk 141693320 | Passes the north wall of the E2 stairhead and turns back at its north-west corner, beside the mouth. 12.93 m span. |
| 215 · E2 metro wait | 7, wait | (−41.30, −422.80), heading 53.3° | Stands south-west of the mouth, facing the opening as if meeting someone. |

The places, poses and timings are artistic choices. Nothing records that people wait at E2 or walk this path at a particular time.

Each row must pass, against the current data:

- inside the `routes.py` clear pavement (0.48 m in from the pavement edge, 0.67 m from every building and PG01 obstacle box, which includes the stairhead walls, cycle stands and gate);
- more than 0.98 m from every other resident's span (the `routes.py` rule). The nearest are 2.17, 6.71 and 5.29 m;
- outside both stairwells and a 2.0 m apron in front of each mouth, the full mouth width wide (1.73 and 1.07 m clear at E2);
- more than 1.0 m from every `WalkSteps.csv` tread and from both Ženské domovy bench seats and stand points in `Benches.csv`, including ZD02 (63–67 m away).

## 187 · Scratch replay

`Replay/` builds `StreetLife` with the production table plus `rows.csv`. With the GT left at Anděl:

- All 3 rows parse (216 residents). Every new span is on pavement and at least 0.96 m from any obstacle box (the Crowd check needs 0.43 m).
- An observer stands at (−62, −395) for 150 s at 10, 60 and 144 Hz. Both walkers cover their whole span, all three stay visible, and the closest other person is 2.17 m away. Two of the three carry an umbrella in rain (`Umbrellas.Eligible`). The closest other umbrella carrier is 5.29 m away, well over the 1.0 m canopy width.
- A player on foot walks both mapped approaches at 1.4 m/s at 10, 60 and 144 Hz: Ostrovského along footway 377460101 to the main door, and the Stroupežnického sidewalk 141693320 round the west end of E2 and into the stair mouth. No visible person comes within 0.10 m of the player square. The new residents give way when the player is close (185 and 290 frames at 60 Hz).

`scratch_checks.sh` runs the existing Crowd, FootTraffic and Umbrellas checks with the merged 216-row table in a scratch folder. All pass. The Crowd pavement check reports 15,593 clear points (15,425 before). FootTraffic's bench test still finds 28 public seats at 10, 60 and 144 Hz, and Crowd still reports the three seated residents. The Umbrellas check samples the six drive starts, which are far from Ženské domovy. It reports the same 39 carriers and 3.27 m canopy spacing, so the replay's own carrier spacing above is the test for the new rows.

No Unity editor or player ran. The renderer, animation, the real camera and sound were not checked.

## Integration (tasks 224–226)

The rows are now in the game. `Tools/Crowd/routes.py` appends them as literal rows after the locker customer, so the random sequence and the first 213 rows are unchanged and `Promenades.csv` gains lines 215–217. Existing residents keep their indices (0–212), including the locker customer (212, role 5) and the three seated residents, so the walking measurements keep their baseline.

- `Checks/Crowd` (`DomovyRows`) fails if the header plus first 213 rows no longer hash to the pre-integration SHA-256 `ec4ad0a6…705b251`, if rows 213–215 move or change style or role, if resident 212 is not the locker customer, or if any span comes within 1.0 m of the main door node 3808331000 (currently 1.04 m).
- `domovy_life.py` and its tests now treat the first 213 routes.py rows as the baseline and fail if the appended rows differ from the ones derived here. The replay and `scratch_checks.sh` append `rows.csv` only when the production table does not already end with it.
- With the integrated table: Crowd (216 residents, 15,593 clear points, 3 seated), FootTraffic (28 public seats at 10/60/144 Hz, both flats' doors, enter/exit and return to the GT), SideStreets (both walks from Ostrovského to the main entrance), Umbrellas (94 carriers in the pause test, 92 before; the six drive starts still see 39), Sound, Packs and this replay all pass. `python3 unity/Tools/metadata.py` reports no new assets.

To change a row, edit it in `routes.py`, rerun `routes.py`, then `domovy_life.py` (it rewrites `rows.csv` and the coverage table) and update the hash in `Checks/Crowd` only if the original rows were meant to change.

**Open points for review.** The crowd README says the central court path was left open for the main door. Row 213 now uses it. Residents step aside for the player, and the approach replay passes, but please judge it in the player. The E2 waiting person stands on the 1.7 m pavement round the west end. Row 215 is the one to drop if it feels in the way.

## Sources

Mapped points and ways are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via `DomovyEdge/sources.json`. No photographs or recordings were used.

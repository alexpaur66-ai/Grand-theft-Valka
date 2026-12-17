# Ženské domovy · more life at the court and the E2 stairs (tasks 185–187)

[Tasks 185–187](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791859183) ask for a few individual routines at the north court, the metro openings or the cycle stands, using the existing crowd roles. This folder measures where the current crowd leaves Ženské domovy empty, proposes three rows for `Crowd/Promenades.csv` and tests them in a scratch replay. The production crowd table and every shared file are unchanged.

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

## Integration

The rows only need to be appended. Existing residents keep their indices (0–212), so every identifier other checks use stays the same, including the locker customer (last row, role 5) and the three seated residents.

1. In `Tools/Crowd/routes.py`, at the end of `place()` just before `return rows`, after the locker customer row, add:

   ```python
       # Ženské domovy, Tools/Crowd/DomovyLife (tasks 185–187): the central
       # court path to the main door and the E2 stair mouth.
       rows.append([9, 0, .9892, .9527, 1.24, .35, -80.2623, -353.4084, -76.7587, -372.8479, 0, .1517])
       rows.append([10, 0, 1.0094, 1.0363, 1.31, .6, -28.3878, -414.6797, -40.9983, -417.5155, 0, .4761])
       rows.append([7, 1, .9983, .8981, 0, 0, -41.3, -422.8, -41.3, -422.8, 53.3344, .5815])
   ```

   Literal rows keep the existing random sequence and the new values exactly. Then run `python3 unity/Tools/Crowd/routes.py`; `Promenades.csv` gains lines 215–217.
2. Run Packs, Crowd, FootTraffic, Umbrellas and Sound as in [the crowd README](../README.md#rebuilding). After the merge this folder's generator and tests no longer apply, because they expect 213 production rows and would find the new rows already present.
3. Update the counts in `Tools/Crowd/README.md` (213 → 216 residents, 138 → 140 walkers).

**Open points for review.** The crowd README says the central court path was left open for the main door. Row 213 now uses it. Residents step aside for the player, and the approach replay passes, but please judge it in the player. The E2 waiting person stands on the 1.7 m pavement round the west end. Row 215 is the one to drop if it feels in the way.

## Sources

Mapped points and ways are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via `DomovyEdge/sources.json`. No photographs or recordings were used.

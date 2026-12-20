# Return walks · residents on the Anděl return (tasks 467–469)

Thirteen residents for the pavements of the 652 m legal return from the Na Bělidle cut to the Nádražní stub ([#324](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/324), route 1). They are rows in the production `Promenades.csv` format, appended after the 221 shipped residents at indices 221–233, so every earlier index, row and trajectory stays as it is. Brief: [issue #7, 467–469](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7799140695).

Nothing here is installed. Unity was not run.

## Inputs

| Input | Identity | Use |
| --- | --- | --- |
| #324 route contract | commit `9ee85cdb84f1da1e83e0dce709e3aa67d7d9913d`, `prototype.geojson`, `profile.csv`, `study.json` read with `git show` (SHA-256 in `placement.json`) | carriageway, 1.38 m footway, centreline, lidar ground, new junction nodes |
| OSM buildings, shops, entrances, stops, parking | `osm-buildings.json`, clipped by `fetch_osm.py` from the same two API boxes as #324, retrieved 2026-12-17 08:11 UTC; names, addresses and contributor fields dropped | walls, shop to face, doors to keep clear |
| Production crowd | `Resources/Crowd/Promenades.csv` at main `cdf4b6a` (221 rows) | spacing and the identity proof |

The pinned head may be fast-forwarded by the #324 join fix. The footway is read only from the pinned commit; re-run `return_walks.py` against the new head (change `PIN`) once Astra locks the contract.

## The residents

| Index | Routine | Station on route 1 | Notes |
| ---: | --- | ---: | --- |
| 221–230 | through walks, 18 m straight spans, both sides | 9.7, 61.8, 114.2, 165.2, 211.6, 291.1, 356.7, 410.7, 464.9, 518.9 | ≥45 m apart along the route, speeds 1.12–1.45 m/s |
| 231 | shop pause | 457.8 | faces OSM node 14235833559 (`shop=trade`), 4.67 m away; umbrella carrier under the production rule |
| 232, 233 | chat pair, 1.2 m apart | 427.6 | building side of the widest footway that leaves a 0.9 m passage, 1.67 m from the wall |

**About "sheltered".** No canopy, arcade, shelter or covered stop is mapped within reach of the path (`placement.json`: 0 stops, 0 parking within 20 m). On the shipped 1.38 m footway rule a pair fits with a 0.9 m passage beside it at only a few widenings (6 candidate placements on a 0.5 m grid, outside the 5 m junction rule); the pair takes the one nearest a wall. It is not under cover.

Placement rules (all measured in `placement.json`):

- **Umbrellas clear of the kerb:** every span keeps 0.55 m (canopy radius 0.50 + 0.05) from the carriageway and from walls. Measured: walkers 0.849–0.85 m from the carriageway, waiting people 1.15 m; walls ≥1.666 m. Six rows carry an umbrella in rain (221, 224–227, 231). `umbrella_eligible()` ports `Umbrellas.Eligible`; the C# check prints the same six.
- **Doors:** walker spans ≥1.0 m from a mapped entrance (12 mapped within the clip; nearest 78.7 m).
- **Corners:** nobody within 5 m of a new junction node, to keep turning sightlines open (nearest 7.82 m). This is my reading of "sightlines"; no view-cone test was run.
- **Spacing:** ≥6 m between new residents (7.80 m minimum, chat pair excepted), and ≥0.98 m from every shipped span (nearest shipped resident 144 m away).
- **Grade:** walker spans ≤14 % on the #324 lidar profile; the steepest is 2.7 %.
- **Transfers and parking:** none mapped along the path, so nothing to keep clear.

## Checks

```sh
python3 -I unity/Tools/Crowd/ReturnWalks/return_walks.py --check      # ~15 s; needs the pinned commit fetched
python3 -I -B -m unittest discover -s unity/Tools/Crowd/ReturnWalks -p 'test_*.py'
dotnet run -c Release --project unity/Tools/Crowd/ReturnWalks/Check -- /tmp/traj.csv
python3 -I unity/Tools/Crowd/ReturnWalks/return_walks.py --verify /tmp/traj.csv
```

The .NET check compiles the production `StreetLife.cs`, `Umbrellas.cs`, simulation and geography code and runs the production table with and without the 13 rows. Result, [`check-output.txt`](check-output.txt): 16 passed, 0 failed.

- **Identity order:** style, role, start and phase of rows 0–220 unchanged.
- **Production trajectories byte-identical** (SHA-256 of every position and facing of rows 0–220, every frame, 30 Hz) in four runs: car parked at Anděl 240 s, car parked at the route midpoint 240 s, car driving the return at 8 m/s there and back 240 s, player on foot (0.28 m square) walking resident 221's span 120 s. Each run repeated gives the same hash and trajectory.
- **Movement:** each of the 10 walkers reaches both ends of its span within 240 s with the car parked beside it.
- **Allocation:** 0 B over 3,000 warm steps. Step time at the route midpoint 1.45–2.05 µs production vs 1.47–2.96 µs combined over five runs in a noisy shared container; not a frame-time measurement.
- **Trajectory** ([`verify.json`](verify.json)): with the car parked or driving, all 6,240 sampled positions per run stay on the #324 footway, ≥0.849 m from the carriageway and ≥1.666 m from walls; new residents never come closer than 7.80 m to each other apart from the chat pair.
- [`trajectory.csv`](trajectory.csv) is the parked run at 1 Hz (3,120 rows). The full 2 Hz file for all four runs has SHA-256 `e58f302d0fe548f1f7faac705b5f8284062f54f67e471bca58908947bb098c30`.
- Python: 9 tests (table shape, placement rules, umbrella port = C#, installer dry run / apply once / second run / CRLF, regeneration current, trajectory on footway).

**Found: giving way steps into the road today.** In the on-foot run resident 221 yielded in 49 samples and 7 of them were inside the carriageway, up to 0.40 m. The production refuge test (`StreetLife.Clear`) needs baked `Sidewalk` under the refuge, and today's `Ground.bytes` has none here: of the 26 span ends, 24 fall in Ground grid cells and only 1 samples as Sidewalk. So yielding on these pavements is only meaningful after the 452–454 Ground and Street rebake; re-run this check then.

**Feet on ground:** heights in `placement.json` are the #324 lidar centreline profile (190.6–193.0 m) at the nearest station 3.8–4.5 m away, not a pavement surface. The game places residents on `Ground.bytes`, which has no footway here until the rebake.

## Integration (`install.py`, not applied)

```sh
python3 -I unity/Tools/Crowd/ReturnWalks/install.py           # dry run
python3 -I unity/Tools/Crowd/ReturnWalks/install.py --apply
dotnet run -c Release --project unity/Checks/Crowd
```

Edits, each anchor exactly once or nothing is written; a second run and CRLF are refused:

- `Resources/Crowd/Promenades.csv`: appends the 13 rows after the 221 shipped rows (refuses unless the table has 221 rows ending with the last HillLife row).
- `Tools/Crowd/routes.py`: reads `ReturnWalks.csv` after `HillLife.csv` (two anchors).
- `Checks/Crowd/Program.cs`: 221 → 234 rows in two counts; the hill rows test compares its own five rows (`Take(5)`, two anchors).

Tried on a scratch copy of main `cdf4b6a`: header and first 221 rows byte-identical, 13 appended; `git diff --check` clean; `metadata.py` 0 GUIDs added. With it applied, `unity/Checks/Umbrellas` passes with "100 of 194 walkers and waiters" (main: 95 of 183) and `unity/Checks/FootTraffic` output is unchanged. **`unity/Checks/Crowd` fails** after install at its pavement test ("Off the pavement at <146.71, −34.02>") because the new footway is not in `Ground.bytes`; it passes on main. Install only after the 452–454 rebake.

**Pre-existing drift, not caused here:** running `routes.py` on main `cdf4b6a` does not reproduce the shipped `Promenades.csv` (lines from 33 onward differ and it writes 222 rows instead of 221). That is why the installer appends rows to the shipped table instead of re-running `routes.py`.

## Still needed

- Ground/Street rebake with the #324 footway (452–454), then re-run the .NET check, `unity/Checks/Crowd` and the on-foot yielding run.
- Houses (455–457) and the corner (458–460) may add doors and shop fronts; re-run `return_walks.py` with their entrances so the door and shop rules see them.
- Not run: Unity editor or player, the renderer, `Stride` foot placement on a real surface, head turns, rain visuals.

## Sources and licences

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): `osm-buildings.json` and the derived `ReturnWalks.csv`, `placement.json`, `drive-path.csv`, `trajectory.csv`, `verify.json`; #324's footway and centreline derive from OSM too.
- Terrain: ČÚZK DMR 5G sheet PRAH72 via #324 `profile.csv`.
- Routines, positions and pairings are design choices.

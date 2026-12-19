# A route the game can follow: the four-block return (tasks 464–466)

Adds the legal Na Bělidle return from #324 to the game's map routing (`Wayfinding.cs`) as **one forward-only road**, and exercises the production `Wayfinding`, `DrivePin` and `PinTurns` code on it before the street bake. New files only; nothing in the checkout is changed, baked or run in Unity.

- Base: main `cdf4b6a`. Route data: PR #324 (`agent/449-andel-return`) pinned at `9ee85cd`, read by `git archive` into temp space with SHA-256 checks (`pinned.py`). Nothing from #324 is copied here.
- Frame: game metres, +X east, +Z north, same as `roads.json` and `Route.csv`.

## The graph patch

`graph.py` runs #324's own car rules (access, one-way, turn restrictions from its `route.py` and `osm-snapshot.json`) to find the legal way into and out of the return, and writes `graph.json` and `road.cs.txt`.

| Loop s (m) | Street | Note |
| ---: | --- | --- |
| 0–287 | Ostrovského, east | repeats the existing Na Knížecí branch from Radlická (gold station 565.637) to `OstrovskehoFork` |
| 287–551 | Nádražní, north | legal entry found by search: 273.8 m from the fork to the Na Bělidle cut |
| 551–743 | Na Bělidle, east | passes the old cut at s 655.68 (0.053 m off the line) |
| 743–985 | Staropramenná S, Vrázova E, Svornosti S | #324 route |
| 993–1259 | Jindřicha Plachty, west | crosses the Nádražní entry at node (88.52, −181.03) |
| 1259–1399 | Bozděchova, west | #324 route 2 (rank 2), joins the Stroupežnického branch at (−52, −203) |
| 1399–1543 | Stroupežnického branch to Karla Engliše | existing branch points to gold station 455 (`Avenue`) |

Why this shape: `Wayfinding` only connects a branch to the gold line, so the return must start and end on gold. The legal start is the existing eastbound Ostrovského entry. Of #324's three returns, route 2 via Bozděchova is the one that meets a Wayfinding branch (Stroupežnického) that leads back to gold; route 1 ends in the Nádražní stub, which this loop already passes on its way in, and route 3 ends on the Na Knížecí branch near its gated end (its legal exits were not checked here). `ForwardOnly = true`, so the existing search only enters at the start and leaves at the end. No busway, no Lidická service way, no Na Bělidle westbound: tested in `graph.json` and by the clicks below.

`install.py` inserts the 24-line `Road` literal before the last branch in `Wayfinding.cs`. One anchor, exact count 1; dry run by default; second run, CRLF and a missing anchor are refused. No search code, road index or other file changes.

```sh
python3 -B unity/Tools/Navigation/AndelReturn/install.py            # expected: "dry run: 1 anchor, 1 match, +24 lines"
python3 -B unity/Tools/Navigation/AndelReturn/install.py --apply    # after the street bake, see Handoff
```

## Checks

```sh
git fetch origin 9ee85cd                                        # pinned #324 head
python3 -B unity/Tools/Navigation/AndelReturn/graph.py --check  # "graph.json and road.cs.txt current"
python3 -I -B -m unittest discover -s unity/Tools/Navigation/AndelReturn -p 'test_*.py'   # 7 tests
python3 -B unity/Tools/Navigation/AndelReturn/run_check.py      # .NET 8; writes check-output.txt
```

`run_check.py` builds `Check/` against a temp copy of `Wayfinding.cs` with the installer applied, in two variants, then runs the existing `unity/Checks/DrivePin` and `PinTurns` on a scratch tree with the installer applied. Results (`check-output.txt`):

- **Existing checks unchanged:** DrivePin 4/4 and PinTurns 4/4 pass with the patch.
- **Production ground today:** only 667 of 1,543 one-metre samples on the loop are routable. Gaps: s 312–471 (Nádražní north of the fork, 160 m) and s 659–1374 (from just past the old cut to Bozděchova, 716 m). So until the bake, pins there fall back to a direct distance ("pin 20 m past the old cut: direct 168.5 m"); nothing crashes or routes over unpaved ground. Note the first gap is **not** in #324's prototype paving, which covers only route 1.
- **PREBAKE variant** (`PreBake.cs`: points within 2.75 m of a new centreline segment over a gap read as asphalt; a design stand-in for the bake, 36 segments): 13/13 pass.
  - Anděl → Vrázova midpoint: 1,425.4 m (gold 565.6 + loop 860.0); the trace stays ≥ 41.4 m from the Lidická busway.
  - Midpoint → Na Konvářce (uphill): 2,654.5 m; midpoint → Anděl: 1,137.3 m. Both leave by Bozděchova and Karla Engliše.
  - Wrong way: 24 pins 40 m behind the car all route forward round the block, none against a one-way. Facing west on Na Bělidle with the pin ahead gives TURN BACK.
  - Turn cues (production `PinTurns`, pin at the midpoint): RIGHT into Na Bělidle first shown 159.4 m before, RIGHT into Staropramenná 159.3 m, LEFT into Vrázova 70.0 m.
  - Snapping: clicks on the Lidická busway, the Lidická service way and Staropramenná north of Na Bělidle stay unsnapped and unrouted; a click 3 m off Vrázova snaps onto it.
  - On foot: no trace, direct distance. 6 m off Vrázova drops the trace; back on, it returns. NaN player and a cleared pin leave no trace.
  - 0 B allocated over 6,091 updates at 0.25 m along the loop (second pass); 15–17 µs per update in this container.

## Findings for integration

1. **The loop leaves the atlas.** `FreeDriveMap.East` is 336 m and driving recovers within 10 m of it. Vrázova, Svornosti and the east end of Jindřicha Plachty reach x 355.6: **116 m of the loop (s 900–1015) would trigger recovery**. The atlas edge, ground and recovery bounds must move east by at least ~30 m before this route is drivable; routing tests here therefore use a midpoint at s 860.
2. **Shared prefix on Ostrovského.** The loop repeats the Na Knížecí branch from Radlická to the fork, and `Nearest` keeps the earlier road on ties. A car on that stretch is traced back to Radlická and round (s 60: 920 m traced vs 800 m along the loop; s 280: 1,140 vs 580), and at the fork the cue reads TURN BACK instead of LEFT. Fixing it needs a tie rule or a junction between branches, which is a search change and out of scope here.
3. **Self-crossing node.** Entry (Nádražní north) and return (Plachty west) share the node at (88.52, −181.03). A pin there snaps to the entry pass, so from 10.7 m away on Plachty it routes 829.7 m round the loop. Arrival still triggers within 8 m.
4. Real-world one-way on the reused prefix is not re-examined: the existing Na Knížecí branch is not forward-only, though `roads.json` marks Ostrovského way 94838178 one-way eastbound.

## Handoff

- Apply after the street bake (452–454) paves both gaps; rerun `run_check.py`: the PRODUCTION variant should then show 1,543/1,543 routable outside the atlas-edge stretch.
- Needs a decision on finding 1 (atlas extent) and, optionally, finding 2.
- Not run: Unity editor or player, the in-game map panel, or a drive-model replay (470–472).

## Sources

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via #324's snapshot (retrieved 2026-12-17 07:47 UTC): `graph.json`, `road.cs.txt` and the check coordinates are derived from it. Shipped `Route.csv`, `Ground.bytes`, `roads.json` and `Wayfinding.cs` are read, not changed.

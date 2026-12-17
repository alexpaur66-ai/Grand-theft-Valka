# LongWalk: find the car from anywhere in the district

Tasks 341–343. Base: main `64232c9`. Everything here is new; no shared file is changed. Nothing ran in Unity.

## What happens today past 320 m

`FootRoute.Begin` refuses a plan when the walker is more than 320 m from the car **or** when the search window (both ends plus 40 m, at 0.9 m) has more than 129,600 cells. The walk-back card then says "Too far to route. Follow P." and only the **P** marker points at the car. Every long walk tried here hits both limits:

| From → car | Straight | FootRoute window | Today |
|---|---|---|---|
| Garden flat door → Anděl parking place (route start 1) | 2,083 m | 329,759 cells | TooFar |
| Hill stairs → Anděl parking place | 2,072 m | 354,312 | TooFar |
| Anděl flat door → Na Konvářce (start 4) | 1,873 m | 392,951 | TooFar |
| Print shop (Fotografie landing) → Na Konvářce | 1,891 m | 361,680 | TooFar |
| Tram end → Pod Děvínem (start 5) | 1,835 m | 571,087 | TooFar |
| Garden flat door → Radlická (start 2) | 1,935 m | 686,840 | TooFar |

The window limit also refuses some walks shorter than 320 m when the two ends are far apart diagonally (about 250 × 250 m or more).

## What LongWalk does

`LongWalk.cs` is a staged planner beside `FootRoute`, not a change to it.

- **Direct stays direct.** If `FootRoute` can plan from the walker (same range and window test, `LongWalk.DirectFits`), LongWalk returns `Direct`, tests no legs and publishes nothing. FootRoute's 0.9 m lattice, 60,000-node limit and the guide's 16-leg slices are unchanged.
- **Coarse, then fine.** A* on a 3.6 m lattice over the whole district (−432…336 m east, −2160…192 m north). If every reachable coarse point is tried without reaching a door, it searches again at 1.8 m in a window of both ends plus 60 m, so a gate narrower than the coarse step is not taken for a wall.
- **Same contacts.** Every leg is `WalkModel.Walkable`: the walker's own footing, step, grade and swept body against walls, treads and the parked car. Corners are removed only where the centre line and both 0.2 m shoulders are clear, as in FootRoute, and no published leg is longer than 16 m.
- **Road crossing.** Asphalt costs 3× a footway metre, or 1.35× within 7 m of a mapped crossing point (`Smichov/data/crossings.csv`, 13 rows). Cobbles 1.35×, grass 1.15×, climbing 2 per metre of height, as FootRoute. The queue uses 1.4× the straight-line estimate (a route at most 1.4× the cheapest), which cut expanded points from 60,000+ to 3,900–38,000 on these walks.
- **Goal.** A door landing whose door passage is open, as FootRoute.
- **Handover.** `Handover` is the first point from which FootRoute can plan. The guide keeps asking FootRoute after each 1 m step; once it finds a route, the precise line replaces the long one.
- **Budget.** `Step(budget)` counts each leg as the 0.9 m legs it spans, so 48 units buy about the work of 48 FootRoute leg tests. All buffers are allocated once (6.8 MiB on top of FootRoute's); 0 B per plan and per step after warm-up.
- **Live use.** A plan in progress restarts only after a 12 m move (a long plan takes many frames and residents nudge a waiting player). A failed plan retries after a 1 m step. A published route is replanned after a car change, an 8 m stray, or 30 updates in a row with a wall between the walker and the next point. A walker pressed into a recess first steps out along one open leg of 0.6 or 1.2 m.

### Results it can give

| Result | Meaning | Points |
|---|---|---|
| `Direct` | FootRoute covers this start. | none |
| `Staged` | A walkable route to a door; FootRoute takes over at `Handover`. | yes |
| `Partial` | Node budget ran out. The route ends at the walkable place closest to the car, at least 40 m closer than the start. Arriving there starts a new plan. | yes, no door side |
| `Exhausted` | **A disconnect at lattice resolution.** Every lattice point reachable from the start was tried, at 3.6 m and (`FineTried`) 1.8 m. Not proof: see the gate test. | none |
| `OverBudget` | Budget ran out and no useful partial path exists, or the fine window is too large. | none |
| `StartBlocked` | No lattice point or short step-out is reachable from the walker. | none |
| `NoDoor` | Neither door passage of the car is open. | none |

## Checks

```sh
dotnet run -c Release --project unity/Tools/FootRoute/LongWalk/Check
dotnet run -c Release --project unity/Tools/FootRoute/LongWalk/Check -- --survey-only   # writes survey.csv to the build folder
```

The check compiles `LongWalk.cs` with the unchanged production `Simulation`, `Walking`, `FootRoute`, traffic, tram and crowd sources and the baked `Smichov` data, like `unity/Checks/FootRoute`. `-p:PragueAssets=` points it at another checkout.

**Planning, GT and crossover give identical routes** (times on a shared 4-core container):

| From → car | Route | ×straight | Coarse points | Leg units | One full plan | Steps of 48 |
|---|---|---|---|---|---|---|
| Garden flat → Anděl | 2,217 m | 1.06 | 9,058 | 161,179 | 0.90 s | 2,920 |
| Hill stairs → Anděl | 2,202 m | 1.06 | 8,544 | 152,747 | 0.85 s | 2,774 |
| Anděl flat → Na Konvářce | 2,032 m | 1.08 | 3,920 | 71,587 | 0.37 s | 1,314 |
| Print shop → Na Konvářce | 2,048 m | 1.08 | 3,910 | 71,602 | 0.35 s | 1,314 |
| Tram end → Pod Děvínem | 2,040 m | 1.11 | 37,914 | 595,063 | 2.94 s | 10,801 |
| Garden flat → Radlická | 2,081 m | 1.08 | 11,087 | 190,890 | 1.00 s | 3,407 |

Each route hands over 320 m from the car (points 124–137 of 150–164). Sliced plans in steps of 48 units equal the full plan point for point, progress never goes backwards, no points show before the plan ends, and 0 B are allocated. The slowest single 48-unit step was mostly under 1.5 ms, with one 15.85 ms outlier in 2,774 steps (probably scheduler noise; not reproduced). Asphalt walked per route: 69–162 m, of which 58–125 m is more than 7 m from one of the 13 mapped crossings, because the crossing file only covers the route's own street.

**Walking it:** each case, both cars at 60 Hz, and the first case also at 30 and 144 Hz, with live traffic, tram and 221 residents. The replay follows the long line, requests the production `WalkBackGuide` as soon as FootRoute fits, follows its line and gets in with `WalkModel.TryEnter`. It uses the guide's walking slices (12 × 16 units a frame) without the 1 ms clock, so runs repeat. When pinned for 6 s it steps aside for 1.2 s, as a player would.

All 14 replays got in: 2,015–2,219 m walked in 1,221–1,391 s, 1–3 replans and 0–3 side steps each, handover at 320 m every time. GT and crossover follow the same line. The first case at 30, 60 and 144 Hz walked 2,216, 2,211 and 2,219 m.

**Classification:**
- Tram end → Anděl parking place (164 m): `Direct`, 0 leg tests; FootRoute's route unchanged.
- Start inside a building: `StartBlocked`, no points. Not walking: `NotWalking`.
- Sealed walled yard 500 m from the car on flat test ground: `Exhausted` after the fine lattice ran.
- Same yard with a gate, 12 gate positions 0.3 m apart: 1.2 m gate missed at 4 of 12, 1.8 m at 1 of 12, 2.4 m at none. **So `Exhausted` means "no link at 1.8 m", not a proven disconnect.** A gate under about 2.4 m can hide from both lattices.
- Garden flat → Anděl with a 4,000-node budget: `Partial`, 1,125 m, ending 1,018 m from a door (start 2,082 m), every leg walkable, no door side claimed. With 3 nodes: `OverBudget`, no points.
- Live use: no restart for a 3 m nudge, restart after 13 m, cancel clears points, 0 B.

The FootRoute check (`unity/Checks/FootRoute`) passed unchanged with the hook applied in a scratch copy.

## Where full navigation is not available

`survey.csv` plans from every 120 m point of the district rectangle to the car at the Anděl parking place (120 points):

- 86 `Staged`: one full plan 1.10 s on average, at most 4.4 s.
- 9 `Direct` with a FootRoute route.
- 10 `Direct` where FootRoute itself finds no route, 13 `Exhausted`, and 2 `StartBlocked`: these grid points fall in enclosed pockets (courtyards, gardens, building interiors that the walker cannot leave in the contact model). Each `Exhausted` plan took at most 52 ms, so the reachable area from those points is small. They are not places a player walks to, as far as this check can tell; the check does not prove that.
- 0 `OverBudget` and 0 `Partial` at the default budget.

## Costs and limits

- **Waiting time.** In the guide's walking slices (up to 192 units a frame, 1 ms) a 2 km plan took 724–5,204 frames in the replays: about 12–87 s at 60 Hz. On the paused map the guide allows 2 ms and 32 slices, so it should be quicker, but the time is set by the 1–2 ms clock on the player's machine, not measured here. Tram end → Pod Děvínem is the slowest (the coarse search crosses most of the district).
- **Pinned walker at the garden flat door.** In earlier runs the walker standing at the door point used by the FootRoute check, (3.15, −2081.43), was moved to (3.21, −2080.66), where only 1 of 8 one-metre steps is open and no resident or vehicle is within 28 m. The step-out seeding fixed the plan, but how the walker got into the recess was not diagnosed.
- **Lattice limits.** Gates under about 2.4 m can be missed (see above). Legs cannot see moving actors; the guide's live check still covers the next 7 m.
- **Crossings.** Only 13 crossing points, all on the route's street. Elsewhere every road crossing costs the same.
- **No walking through walls, cars or private spaces** beyond what the static contact model says: if a courtyard is open in the baked contacts, LongWalk may route through it. No real-world access rights were checked.
- Timings come from a shared 4-core container.

## Files

- `LongWalk.cs`: the planner (namespace `PragueDrive`, same assembly as FootRoute).
- `Check/`: offline check and survey.
- `hooks.diff`, `HOOKS.md`: zero-context patch for `WalkBackGuide.cs` and `DrivePanel.WalkBack.cs`, and how to apply it.
- `survey.csv`: district survey, car at the Anděl parking place.

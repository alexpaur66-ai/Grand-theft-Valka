# Walk back to the car (tasks 209–211, 239–241)

`Assets/PragueDrive/FootRoute/` gives short-range walking directions from the player on foot to a door of the parked car, the GT or the crossover. It is pure C# with no Unity types and no new dependency. It never moves the player or the car: no auto-walk and no teleport.

- **Passability.** Every leg is tested by `WalkModel.Walkable` (`FootRoute/WalkProbe.cs`, a `partial` of the unchanged walker). It uses the walker's own `Footing` (22.5 cm step, 30 cm grade probe, 2 m district edge), its 0.28 m body sweep against walls and the `WalkSteps.csv` treads, and the parked GT box. Traffic and residents move, so the plan ignores them and the live walk keeps them as contacts. The replay below re-plans after 3 s blocked.
- **Search.** A* on a 0.9 m lattice in a window of both ends plus 40 m. Roads cost 1.35 × and grass 1.15 × a footway, climbing costs 2 per metre of rise. It ends at either `TryExit` door landing, whichever is cheaper, but only at a landing the player can get in from: the static door-to-landing passage that `TryEnter` tests must be open (`WalkModel.DoorPassage`). A rail or wall between a door and its landing rules that side out even when the landing itself is reachable.
- **Corner reduction.** A corner is dropped only when the shortcut and an offset 0.1 or 0.2 m to each side are walkable, at most 40 lattice points ahead.
- **Bounds.** At most 60 000 expanded points, a 360 × 360 window and 320 m from the GT. All buffers (5.8 MiB) are allocated in the constructor. A warm `Plan` allocates 0 bytes.
- **Graceful failure.** `Result` is `NotWalking`, `StartBlocked`, `TooFar`, `OverBudget`, `Unreachable` or `Cancelled`, with `Count == 0`, `Side == 0` and `Track` returning −1. A route needing more than `MaxPoints` corners after reduction is `OverBudget` with no points, never a partial route. The game can fall back to the existing car marker.
- **Incremental planning for the map (239–241).** `Begin(walker)` sets up in constant work plus at most 11 leg tests. `Step(budget)` runs the search, then the corner reduction, for about `budget` leg tests and pauses between legs (one expanded point can add up to ten). `Update(walker, budget)` is the per-frame driver: it starts a plan, restarts it when the walker has moved 1 m from its start or the car pose changed, drops a finished route once the walker is 6 m from every remaining leg, and does not retry a failure until the walker or car moves. Points are published only when a plan completes, for the pose it started from, so there are no stale or half-reduced routes. `Progress` is constant-time; `Version` changes on every (re)start; `Cancel` stops and clears. A plan that is too far fails on the first call with no leg tests. Nothing allocates per step.
- **Live obstruction.** `LiveObstruction(walker, 25)` returns the first route point whose leg from the walker, within 25 m, is crossed by a live vehicle, tram or resident box, or −1. Bounded by the route and the live actor count, no allocation. Use it before unpausing.

## Check

```sh
cd unity/Checks/FootRoute
dotnet run -c Release
# against another checkout, e.g. current main with the crossover:
dotnet run -c Release -p:PragueAssets=/path/to/main/unity/Assets/PragueDrive
```

On this branch's base (`9846207`) the second car does not exist yet, and the check says so and tests the GT only. Built against main `bff5178` (which includes `f344506`), it switches the car with `DriveModel.TrySwitchVehicle` (found by reflection so the check builds on both) and runs every case for both cars. Both runs print `PASS  FootRoute`. Results on main `bff5178`, 4 shared cores with other jobs running, Release:

| Walker start → car | Result | Route | Straight | Expanded | Full plan | Steps of 48 leg tests (slowest) |
| --- | --- | --- | --- | --- | --- | --- |
| Tram end (53.867, −122.798) → start 1 (−38.615, 1.502) | 12 points | 164.1 m | 154.9 m | 5 767 | 118–123 ms | 339 (2.6 ms) |
| Anděl flat door → start 1 | 2 points | 25.8 m | 26.4 m | 213 | 5 ms | 15 (0.6 ms) |
| Garden flat door → start 4 (Na Konvářce) | 14 points | 239.6 m | 234.0 m | 26 705 | 521–527 ms | 1 426 (5.1 ms) |
| Ženské domovy north court (−77, −372) → start 2 (Radlická) | 11 points | 266.6 m | 244.3 m | 11 674 | 229–231 ms | 602 (6.6 ms) |
| Fotografie landing (−1.966, 34.374) → start 1 | 6 points | 55.8 m | 49.2 m | 635 | 17–18 ms | 40 (3.4 ms) |

The GT and the crossover give identical routes, because main gives both the same 0.915 × 2.12 m envelope and the same door landings. Every found route is planned twice with identical points, planned again in steps with identical points and 0 bytes allocated, and its chosen side passes `DoorPassage`. Each is replayed by the real `WalkModel` with live `StreetVehicles` and `StreetLife` at 30, 60 and 144 Hz (±30 % frame jitter, fixed seed), steering toward `Track`'s next point like a player following the hint: all 30 replays arrive and `TryEnter` succeeds without re-planning, and the car never moves. The tram route passes within 2.46 m of every known-good point in `Checks/FootTraffic/TramRoundTrip.cs`.

Step cost. The average step is about 0.4 ms (garden flat: 527 ms over 1 426 steps). The slowest single step was 2.7, 5.1–5.3 and 9.4–13.6 ms at budgets of 16, 48 and 128 leg tests, with 4–12 steps over 2 ms per plan. These were measured on a machine shared with other jobs, so the peaks include scheduling noise; the hill plan at 48 leg tests per frame finishes in 1 426 frames (about 24 s at 60 Hz).

Other checks in the same run:

- Not on foot → `NotWalking`; car at start 6 with the walker at the tram end → `TooFar` on the first `Update`, 0 leg tests, not retried while nobody moves; start inside the largest building box near start 1 → `StartBlocked`.
- **Door passage (review follow-up).** A 6 cm rail between the left door and its landing at start 1: the left landing stays walkable from the side, its door passage is blocked, and the plan goes to the right door, where `TryEnter` succeeds.
- **Corner budget (review follow-up).** The tram route with `new FootRoute(4)` is `OverBudget` with no points, side 0 and length 0, planned in one go and in steps (no partial points while reducing).
- Cancel leaves no result and `Step` does not resume it. Moving the walker 3 m restarts a plan in progress, which then starts at the new place, with 0 bytes over all `Update` calls. A finished route survives an `Update` while the walker is on it and is dropped after they step 10 m to the side, more than 6 m from it. Moving the car 8 m along the kerb drops the old points at once, and the new route ends at the new landing.
- A resident box placed on the first leg from the Fotografie landing is reported as point 1, and −1 again once it moves away, with 0 bytes.

## Unknowns

- Step cost on the Windows target has not been measured. The budget is in leg tests, not milliseconds; 48 is a starting point.
- The crossover is tested only on main by building against it, not on this branch's own base.
- Unity has not compiled this folder. It needs no `UnityEngine` and is in the default assembly with `WalkModel`, so the `partial` compiles there as in this check.
- The route follows contacts, not legal crossings. It crosses a road wherever the kerb is walkable, at a 35 % cost penalty.

See [HOOKS.md](HOOKS.md) for the integration diff.

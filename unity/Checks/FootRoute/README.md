# Walk back to the GT (tasks 209–211)

`Assets/PragueDrive/FootRoute/` gives short-range walking directions from the player on foot to a door of the parked GT. It is pure C# with no Unity types and no new dependency. It never moves the player or the car: no auto-walk and no teleport.

- **Passability.** Every leg is tested by `WalkModel.Walkable` (`FootRoute/WalkProbe.cs`, a `partial` of the unchanged walker). It uses the walker's own `Footing` (22.5 cm step, 30 cm grade probe, 2 m district edge), its 0.28 m body sweep against walls and the `WalkSteps.csv` treads, and the parked GT box. Traffic and residents move, so the plan ignores them and the live walk keeps them as contacts. The replay below re-plans after 3 s blocked.
- **Search.** A* on a 0.9 m lattice in a window of both ends plus 40 m. Roads cost 1.35 × and grass 1.15 × a footway, climbing costs 2 per metre of rise. It ends at either `TryExit` door landing, whichever is cheaper.
- **Corner reduction.** A corner is dropped only when the shortcut and an offset 0.1 or 0.2 m to each side are walkable, at most 40 lattice points ahead.
- **Bounds.** At most 60 000 expanded points, a 360 × 360 window and 320 m from the GT. All buffers (5.8 MiB) are allocated in the constructor. A warm `Plan` allocates 0 bytes.
- **Graceful failure.** `Result` is `NotWalking`, `StartBlocked`, `TooFar`, `OverBudget` or `Unreachable`, with `Count == 0` and `Track` returning −1. The game can fall back to the existing car marker.

## Check

```sh
cd unity/Checks/FootRoute
dotnet run -c Release
```

Results on main `9846207` (4 shared cores, other jobs running, Release):

| Case | Result | Route | Straight | Expanded | Plan time |
| --- | --- | --- | --- | --- | --- |
| Tram end (53.867, −122.798) → GT at start 1 (−38.615, 1.502) | Found, 12 points | 164.1 m | 154.9 m | 5 767 | 117–359 ms |
| Anděl flat door → GT at start 1 | Found, 2 points | 25.8 m | 26.4 m | 213 | 5 ms |
| Garden flat door → GT at start 4 (Na Konvářce) | Found, 14 points | 239.6 m | 234.0 m | 26 705 | 519–552 ms |
| Ženské domovy north court (−77, −372) → GT at start 2 (Radlická) | Found, 11 points | 266.6 m | 244.3 m | 11 674 | 229–238 ms |
| GT at start 6, walker at the tram end | TooFar, no points | | | | |
| Walker inside the largest building box near start 1 | StartBlocked, no points | | | | |
| Not on foot | NotWalking, no points | | | | |

The tram route passes within 2.46 m of every known-good point of the walk back in `Checks/FootTraffic/TramRoundTrip.cs` (north along Nádražní, round the corner, west along Plzeňská). Each found route is planned twice with identical points.

Each route is replayed by the real `WalkModel` with live `StreetVehicles` and `StreetLife` at 30, 60 and 144 Hz, each frame jittered ±30 % with a fixed seed. The check steers toward `Track`'s next point like a player following the hint. All twelve replays arrive and `TryEnter` succeeds without re-planning. The GT never moves. Walk times: 98.5 s tram end, 15.4 s Anděl flat, 142.6 s garden flat, 164.4–164.7 s court.

## Unknowns

- Plan time is too long for one frame on the hill (up to 0.55 s here). Call it once when the player opens the map on foot or asks for directions, not every frame. A time-sliced version is possible if this is too slow on the Windows target, which has not been measured.
- Unity has not compiled this folder. It needs no `UnityEngine` and is in the default assembly with `WalkModel`, so the `partial` compiles there as in this check.
- The route follows contacts, not legal crossings. It crosses a road wherever the kerb is walkable, at a 35 % cost penalty.

See [HOOKS.md](HOOKS.md) for the integration diff.

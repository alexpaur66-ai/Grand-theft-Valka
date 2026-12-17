# Walking back to the parked car

Press **M** then **Home** on foot outdoors, or open the controller map and press **Y**. Explore also offers **Walk Back to Car** and the green **P**. Resume with **Enter** or **A** and follow the mint line to the normal car-door prompt. **Home** and **Y** also clear the guide. **P** points toward the car if no route is found.

The search uses the same footing, stairs, grade, district boundary and swept body contacts as `WalkModel`. It adds a cost to road crossings and prefers pavement. The destination is one of the parked car's door landings, with the static passage from the sill checked before publishing any points. Live actors remain under the walking collision rules and are checked separately near the player.

The original local search uses a 0.9 m lattice and a 320 m range. Long requests, including a local search window too wide for its cell budget, use a 3.6 m search over the district. If needed, the guide retries at 1.8 m within a bounded window or shifts the coarse grid. A small 0.9 m search from the car doors catches narrow approaches such as the garage bay. Asphalt has a higher cost away from mapped crossings. Shortening the line checks that it adds at most one sample of asphalt to the section it replaces. The guide keeps the long line available until the precise door route is ready. A useful budget-limited route can extend automatically from its endpoint.

While walking, the guide passes a point early only when the walker can walk straight on to the next one, so a corner stays on screen until the walker is round it. If the walker has moved less than 0.5 m in 1.5 s with a post, a wall end or a standing resident in the next 2 m, the guide puts one detour point before the next point, skips a corner point a resident stands on, or, in a footway too narrow to pass, shows a step back. Moving traffic and red signals are still waited out. A detour is not a new plan and is counted separately from replans.

The map shows progress while the world is paused. The guide checks the next seven metres during play for moving vehicles, trams and people. At a mapped signal, a red walker near entry gives a wait cue. The existing button requests the south crossing. [Runtime hooks](HOOKS.md) · [Archived LongWalk study](../../Tools/FootRoute/LongWalk/README.md)

## Checks

```sh
dotnet run -c Release --project unity/Checks/FootRoute
dotnet run -c Release --project unity/Checks/FootRoute -- --district
dotnet run -c Release --project unity/Checks/FootRoute -- --district-plans
```

The check replays the production guide using `WalkModel` at 24, 30, 60 and 144 Hz with timing jitter, moving traffic and residents. It uses the tram transfer at Nádražní, both flat entries and exits, the Fotografie landing, and the north court. Each successful replay finishes with `WalkModel.TryEnter()` in the GT, crossover or saloon. The saloon uses its own [door landings](../Walking/README.md). Its closer landing changes the diagonal on the approach from Nádražní. The check tracks this crossing separately and caps that walk at 165 m. A separate garage check follows the door approach with either heading. The narrow-rail fixture tests the actual door passage, and the small corner buffer must fail without partial points. The snag fixtures rebuild the three places where the guide used to hold a walker on the lidar ground beside Radlická, on level ground: the outside of a fence corner, a post square across the leg, and a resident standing on the last leg. Each must reach the car at 30 and 144 Hz with no replan and at most three detours, and must never move on to a point the walker cannot walk straight to (`-- --snags-only` runs them alone). The lifecycle tests cancel a working job, change the vehicle and its pose, move a blocker across the first leg, and assert no steady-state allocations.

`-p:PragueFootData=/path/to/Resources` lets the same production C# run against another set of baked district and actor data. If the sources and data include the Fotografie room, the test enters and exits it through the normal `FlatVisit` before planning. `-p:PragueAssets=/path/to/Assets/PragueDrive` also selects fixture sources when checking a combined branch.

The district replay uses the same guide shown on the map and HUD. It starts at both flat entrances, Fotografie, arrivals from both tram services, inside the garage workshop and on the Franty Kocourka return link. It replays routes in all three cars with live signals, trams, traffic and residents, including a return to a car parked inside the garage. The plans-only run checks the map request, pause, cancellation, route validity and replan behaviour. The sealed-yard and constrained-budget fixtures check when the guide can publish a safe stage. Add `--district-case "Garage workshop"` to either command to run one walk for each vehicle and the shared checks.

The frame budgets are about 2 ms on the map and 1 ms while walking, checked between bounded batches. OS scheduling and contact-query cost can push a batch past its target. A very narrow gate can miss both lattice spacings. The long planner falls back to **P** when its tested links cannot produce a useful route. Visual control and input validation in a native player remains a separate check.

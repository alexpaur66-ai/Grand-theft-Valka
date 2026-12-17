# Walking back to the parked car

Press **M** then **Home** on foot outdoors, or select **Walk Back to Car** or the green **P** in Explore. Resume with **Enter** and follow the mint line. The **F** prompt uses the same door interaction as normal walking. If the parked car is out of range or the route cannot be planned, **P** still points toward it. A vehicle or pedestrian on the next part of the route gives a wait cue. **Home** on the map clears the walk guide.

The search uses the same footing, stairs, grade, district boundary and swept body contacts as `WalkModel`. It adds a cost to road crossings and prefers pavement. The destination is one of the parked car's door landings, with the static passage from the sill checked before publishing any points. Live actors remain under the walking collision rules and are checked separately near the player.

The lattice is 0.9 m. Search limits are 320 m from the car, a fixed cell count and 60,000 expanded points. Reduction checks the straight leg and both shoulders before removing corners. A cancelled, rejected or oversized plan publishes no route. [Runtime hooks](HOOKS.md)

## Checks

```sh
dotnet run -c Release --project unity/Checks/FootRoute
```

The check replays the production guide using `WalkModel` at 24, 30, 60 and 144 Hz with timing jitter, moving traffic and residents. It uses the tram transfer at Nádražní, both flat entries and exits, the Fotografie landing, and the north court. Each successful replay finishes with `WalkModel.TryEnter()` in both cars. A separate garage check follows the door approach with either heading. The narrow-rail fixture tests the actual door passage, and the small corner buffer must fail without partial points. The lifecycle tests cancel a working job, change the vehicle and its pose, move a blocker across the first leg, and assert no steady-state allocations.

`-p:PragueFootData=/path/to/Resources` lets the same production C# run against another set of baked district and actor data. If the sources and data include the Fotografie room, the test enters and exits it through the normal `FlatVisit` before planning. `-p:PragueAssets=/path/to/Assets/PragueDrive` also selects fixture sources when checking a combined branch.

The in-game controller allows about 2 ms of planning work in a paused-map update and 1 ms while walking, checking the clock between bounded batches. OS scheduling and contact-query cost can push a batch past that target. The farthest hill return generally takes longer to draw than the short Anděl return. The Windows player check should include requesting and clearing routes, resuming, a moving blocker and both doors after getting off the tram or leaving an interior.

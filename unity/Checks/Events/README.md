# Street events check

`dotnet run -c Release --project unity/Checks/Events` runs the little street events without Unity (net8.0, not in CI). `dotnet run -c Release --project unity/Checks/Events/ViewCompile` compiles the Unity side against a stub.

## What the events are

A director starts one small scene every few minutes somewhere near the player, out of sight, and the scene ends by itself:

| Event | What happens | Length | Where |
| --- | --- | ---: | --- |
| Van unloading | A delivery van stops at the kerb with hazards flashing, a courier carries three parcels to a doorstep, the van drives off | 34 s | right kerb, 2.4 to 9 m from the route line, pavement at least 1.4 m deep |
| Busker | A busker plays to three or four listeners, one drops something in the hat, they leave one by one | 58 s | wide pavement only (at least 3.1 m deep) |
| Dog walker | A person and a dog on a lead cross 44 m of pavement and stop twice for the dog to sniff | 40 s | pavement at least 1.2 m deep |
| Dropped shopping | A shopper drops two bags, oranges roll, they bend and pick everything up and go on | 34 s | pavement at least 1.8 m deep |
| Parking swap | One car pulls out and drives off, the car waiting behind reverses into the space | 28 s | right kerb, 3 to 9 m from the route line |

Everything on stage is a plain primitive (people, dog, bags, parcels, guitar, hat) or a street-traffic body from `Traffic/Motors` (van, cars). There is no collision: events are pictures, and nothing can be pushed, hit or driven into. A car or van drives through them like through a shadow.

## Rules (all in `Events/StreetEventRules.cs`, all design values)

- At most one event at a time. The first one comes 60 s after the game goes live, then 150 to 300 s after the last one ended.
- The spot is 45 to 220 m from the player in a straight line, measured along the Anděl to Pod Děvínem route, and the player must be within 80 m of the route.
- It starts out of sight: more than 60° off the camera heading (or more than half the camera's field of view plus 12°, whichever is larger), or 170 m or more away.
- It keeps 150 m from the last four events.
- A vehicle is in the carriageway for at most 40 s (the van 33 s, the swap 28 s here).
- When the script ends, the actors stay at their last pose until they are out of sight or 120 m away, then vanish. 90 s is the hard ceiling. An event the player left 350 m behind ends at once, and so does one when the player goes indoors, onto a tram or into a replay. The map and photo modes freeze it.
- Every pose of every script is played once on the baked ground before an event is accepted: people on pavement (and on asphalt or cobbles for the van courier crossing the kerb), vehicles on asphalt or cobbles with all four corners on road, and everyone clear of every baked obstacle.

## What the check covers

- The view angle and distance rules (`Hidden`, `Vanishable`).
- Each script on a synthetic spot, both sides, both directions: stable ids, finite poses, script length, vehicle time in the carriageway, the van and parcels, the swap ending in the first car's space, the bags and oranges.
- The production route and ground bake: kerb measurement at 750 stations, and how many take each event.
- A two-hour simulated drive (10 Hz, 12 m/s to the route end and back, the camera looking around) through the director: one event at a time, every start out of sight, 45 to 220 m away, 150 m from the previous four, 150 s after the last one ended, every event ends by itself and leaves no actors, every kind happens.
- The switches: not live (the clock stands still), going indoors ends the event at once, the off switch, the player off the route, the player more than 350 m away.

The ViewCompile project plays one event of every kind through the real `StreetEventView` on a UnityEngine stub and checks that `Clear` and `Dispose` destroy every object. It also compiles `StreetEventRunner.cs` and `Runtime/PragueGame.Events.cs` against stubbed game members. It proves the code compiles against that API surface and cleans up, not that anything looks right.

## Not measured, not done

- Not compiled or run in Unity. The wheel and lamp part names, half-wheelbases and tyre radii are copied from `Traffic/TrafficView.cs` (`Rig`). If those change, change `CarActor` too.
- No sound: the van, busker and dog make none.
- The people are the same crude primitives as the taxi fare, not the street-life residents, so they look plainer than the crowd.
- The busker needs a wide pavement. On the production route that is mostly the Anděl plaza and a few other places, so it is the rarest event (28 of 750 stations take it; the other kinds 170 to 477, the van 354, the swap 236).
- Events can sit on a stretch where residents and traffic already are, and they do not step round them. The crowd and traffic code was read only.
- No hook is needed: the feature starts itself after the scene loads, skips Smoke and batch runs, and has the off switches `PragueGame.StreetEvents` (before the scene loads) and `StreetEventRunner.Enabled`.

## On the PC (batched with the next build)

Drive and walk for 10 minutes and count the events. `StreetEventRunner.Announce` (default on, a tester aid) prints a note at the bottom left for 8 s on each start (the event, how far and in which direction); every start is also written to the player log as `Street event N: ...`. Look at: do the people and the dog look acceptable at 5 m; do the van and cars sit right on the kerb and wheels on the road; do hazards and indicators flash; does anything pop in or out in plain view; is one event every few minutes too many or too few.

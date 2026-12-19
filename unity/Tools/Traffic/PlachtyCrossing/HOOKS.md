# Game wiring for ZebraWalkers (not compiled, not applied)

`install.py` only adds the runtime class and compiles it in `unity/Checks/Crowd`. Wiring it into the live game is the integrator's step, after the #324 street, the #336 regrade and X = 408 are on main. This is a sketch: none of it has run in Unity.

1. Construct once, from `site.json` values (or a generated constant table):
   `new ZebraWalkers(new Vector2(233.857f, -157.82f), new Vector2(-0.987242f, -0.159226f), 2.897f, 2.897f, 3.6f, 1.38f, 8f)`.
2. Each frame, after traffic and before drawing residents: set `Rain` from the atmosphere, build a `ZebraWalkers.Car` span (player car from `DriveModel.ContactBox` and `Speed`, plus any 476 traffic cars within ~60 m), call `Step(dt, cars)`. A paused game passes `dt = 0`.
3. Drawing: reuse the crowd figure path (`StreetCrowd`) with `Position` and `Facing` of each walker; walking pace is `Pace`.
4. Traffic: a car travelling the leg asks `Occupied(fromBehind: true, out stopAlong)`; when true it stops its front at `stopAlong` metres along the travel direction from the zebra centre (1 m before the stripes). This is the call 476–478 should use.
5. Contacts: `Contact(i)` is a 0.28 m square, the same shape as the player body; add it to the walk contact list if residents should block the player.
6. F9 and saves: `Capture(span, out clock, out crossings)` / `Restore(...)` copy value structs; no allocation.
7. Travel or reset: call `Relocate(playerPosition)`; it re-seeds only when the player lands 80 m or more from the zebra.

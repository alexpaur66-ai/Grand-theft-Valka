# Take a parked car

On foot, walk up to any of the parked cars and press **E**. After a short break-in (2.4 s, a design value) the parked car disappears and you sit in a drivable car in its place. The car you got out of stays where you left it for the rest of the session, solid to driving and walking, and you can get back in with **E** without a break-in. Nothing is saved between launches. There is no police response and nobody is pulled out of a moving car.

## How it works

- `ParkedBodies` recognises the 72 parked cars among the `Ground.bytes` obstacles by their envelope. The five envelopes are `Tools/Fleet/parking.py` `SHAPES` plus its envelope margin, so cars added by a later fleet bake with the same shapes are picked up without changes here.
- Closest drivable body (design choice): saloon and estate → City Saloon; hatchback, crossover and delivery van → Crossover. The 1974 Vltava GT stays the classic on F5.
- `TakeParkedFleet` holds the session: nearest car within 1.1 m, the break-in timer (stepping away cancels it), taking a car (its ground obstacle is cleared in place; a default entry occupies no space) and the cars you left.
- `ParkedMask` splits the shared `Fleet/Parked` batches by car: each triangle belongs to the envelope (grown by 0.45 m) that holds its centroid. The runtime decodes the pack again and rebuilds only the touched batches, because the library meshes are not CPU readable.
- `WalkIndexPatch` updates `WalkModel`'s private obstacle index by reflection, since this packet may not edit `Walking/`. A three-line internal method on `WalkModel` would replace it.
- `TakeParkedRunner` is created by `Runtime/PragueGame.TakeParked.cs` after the scene loads (not in Smoke or batch runs). It ticks the feature and draws its prompt where the dashboard draws hints. Off-switch: `PragueGame.TakeParkedCars = false`.

## Known limits

- Keyboard E only. The pad's interact button is read inside `PragueGame.cs`, which this packet may not edit.
- A car you leave behind is solid for your car and for walking, but city traffic, residents and the camera's sight line do not know about it. Traffic can drive through a car abandoned in a lane.
- The car you take keeps the drivable body's own paint, not the parked car's colour.
- Not compiled in Unity yet. `Checks/TakeParked` covers the logic and data; the prompt, mesh hiding and left-car shell need the Windows player.

## The check

`dotnet run -c Release --project unity/Checks/TakeParked` compiles the production `DriveModel`, `WalkModel`, `DistrictGround`, `MeshPack` and the `Vehicles/TakeParked` logic unchanged and checks:

- all 72 rows of `fleet-collisions.json` are recognised among the `Ground.bytes` obstacles, with no false matches, and the body counts match the fleet README (33/14/10/10/5);
- every one of the 472,207 `Fleet/Parked` triangles belongs to exactly one car, so hiding one car removes nothing else;
- each of the 72 cars can be replaced by its drivable body in place: the body switch is accepted, the car overlaps no remaining obstacle and is not shoved at rest;
- `WalkModel` still keeps its private index in the shape `WalkIndexPatch` expects;
- three takes in a row (a flat street car, the Na Konvářce hill hatchback at 9 % grade, the Ženské domovy court hatchback): offered within reach, stepping away cancels the break-in, it opens after 2.4 s, the parked box leaves the ground and walking indexes, the new car sits on the old spot without overlapping anything, the car left behind is solid, and getting out, walking along the car and back and getting in still works;
- a car you left is offered back, is solid on foot, and leaves the list when taken back.

The prompt, the mesh rebuild and the left-car shell are Unity-only and need the Windows player check.

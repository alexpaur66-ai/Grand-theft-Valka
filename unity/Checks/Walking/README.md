# Walking and parked doors

Run the production walking checks from the repository root.

```sh
dotnet run -c Release --project unity/Checks/Walking
dotnet run -c Release --project unity/Checks/Walking -- --saloon
```

The second command runs only the saloon checks. Both load the installed `Car/Saloon.bytes` through `MeshPack`. During an art review, pass `-p:SaloonPack=/path/to/Saloon.bytes` before the argument separator to build against an alternate resource. The focused run also accepts an explicit pack path after `--saloon`.

## Getting in and out

The saloon has one moving door, on the left. The normal exit puts the walker 1.34 m left and 20 mm forward of the car centre. Their 560 mm square stays aligned with the street coordinates. Its projection across the car reaches 396 mm from the centre of the walker at 45°. The square still clears the parked saloon by 29 mm at the left landing. A discrete passenger transfer 1.331 m to the right leaves 20 mm at its closest. A traffic or pedestrian obstruction can rule out either side. The passenger side offers no door animation.

At the left landing the walker clears the fully open panel but stands **inside its sweep**. The seat transfer is instantaneous. The door starts closed and opens only through the safe arc from that pose. Hold it open and step back and out to 1.60 m left and 440 mm behind the centre for the full 68° on level ground. The door stops short of anyone entering its path and regains room as they move away. Vehicles and residents continue moving, with the opening constrained against each live snapshot.

## Geometry and coverage

`WalkDoors.cs` rotates a hinge-local 3D hull about the canted axis, then applies parked roll, pitch and yaw around the same 508 mm suspension pivot as the shell. Each 2° interval is tested at its midpoint. Every support lies within 1.53 m of the hinge, so the maximum displacement to an endpoint is under 27 mm. The 32 mm allowance also covers rounding. The resulting horizontal convex outline is checked against world-aligned feet, rotated fixtures, pedestrians and vehicles.

`SaloonFit.cs` checks all four hinge-local mesh groups against the hull. It independently rotates the mesh every half-degree on ±15% slopes and 140 mm kerbs. The fence must be clear up to the reported angle and hit beyond it. `Saloon.cs` checks both sides at every whole-degree heading, interrupted swings, the six district starts and 30 mm bumper differences in traffic and tram placement. [Walk-back tests](../FootRoute/README.md) replay the routes back to the same door landings. These are simulation and mesh tests. Checking the rendered door and input prompts still requires a running player.

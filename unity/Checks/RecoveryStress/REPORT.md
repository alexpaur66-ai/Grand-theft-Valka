# Recovery stress report

Run `dotnet run -c Release --project unity/Checks/RecoveryStress` from the repository root with .NET 8. The check exits with 1 on any failure.
Output is identical between runs (fixed seed, fixed placements, no wall clock).

The check uses the production `FreeDriveMap`, `DistrictGround`, `DriveModel`, `WalkModel`, `StreetTram`
and `StreetTraffic` sources, compiled unchanged. `World.ResetTo` repeats the call order of
`PragueGame.ResetTo` for the simulation parts: `walk.Reset`, `car.Reset`, `vehicles.MakeRoom`.
Each step updates traffic before the GT or walker, matching the order in the game. The test requires a moving car to stop for the pedestrian, then leave visibly after recovery. It verifies a recovered station within 1 cm of the closest point after accounting for the four-metre margin at each end. Rendering, camera, crowd, sound and the HUD are outside this simulation.

## Result on the `3ba5360` driving code

```
PASS  route sweep: 6382 placements (both directions, every metre) and 6 starts clear of scenery
PASS  surround: six-car ring at four clearances and six starts, array kept, no overlap while driving off
PASS  rapid starts: 594 resets (134 with a car on the arrival spot) and 18647 frames at 12 to 240 Hz, array kept, speed 0.0 m/s after reset
PASS  pedestrian wait cleared by recovery: speed 0.0 m/s then, moving again after 1.1 s
PASS  from on foot: 29 exits then recovery, 0 exits refused by the model, walker always cancelled
PASS  side roads: 340 starting positions, each recovered three times plus five jittered presses; up to 137 m off route, 4.0 m worst move after three seconds of driving

All recovery stress cases passed.
```

No case failed, so there is no reproduction to report.

## Cases

1. **Route sweep.** `Recover` and `Travel` put the GT on the route line. Every metre in both directions and the six starts are tested against all baked scenery, parked cars included.
2. **Six-car surround.** Six traffic boxes (front, rear, two per side) are placed around the arrival spot at clearances of 0.05, 0.30, 0.39 and 0.60 m, for each of the six starts. Boxes within 0.4 m must be parked off, the rest must stay, none may overlap the GT, the shared obstacle array must be the same object, and 30 s of driving forward and then 30 s of reversing must never overlap traffic.
3. **Rapid starts.** 400 seeded sequences of driving at 12 to 240 Hz, then one to three presses of Recover or a numbered start without a frame between them. Every third has a traffic car on the arrival spot, which must be cleared. After every press: finite state, speed and impact zero, no overlap with traffic or scenery.
4. **From on foot.** Exit the GT at the six starts and at the side-road waypoints, walk, then recover: the walker must be cancelled, the old car cannot be re-entered, traffic is not left inside the GT. A car approaching a walking pedestrian is stopped, then recovery must release it (it moved again after 1.1 s).
5. **Side roads.** 340 positions along the two side-road detours from `Checks/SideStreets`, forward and reversed. Recovery lands on the route within station 4 to the end minus 4 and not in scenery. A second press is idempotent. Three seconds of driving and a third press moves the GT at most 4.0 m from its projected position. Five jittered presses keep the GT on the line with no residual speed or impact.

## Limits

- Traffic boxes in case 2 and 3 are written into `StreetTraffic.Boxes` only at the moment of recovery. `StreetTraffic` owns its lane positions and would move them back on the next step, so a standing ring of six cars cannot be built through the public model. This tests `MakeRoom`, not how six independently driving cars end up around the GT.
- A mutation of the 0.4 m clearance in `MakeRoom` was detected (12 failures). Removing `foot = default` was not, because a default walker already clears the observer on the next step. The pedestrian case checks behaviour, not that line.
- The sample positions are from OSM waypoints and the baked ground. Which real parked cars sit where is not verified against the street.

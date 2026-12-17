# Hooking DomovyStop into the game (suggestion, not applied)

Base: main `408ad39`. All names below were read on that revision; the adapter in step 3 is new shared code and was not written or compiled.

1. **Data.** Copy `stop.json` (or its `people` and `leave` arrays) into a resource the crowd loads, next to `Crowd/Promenades.csv`. Do not append the three people to `Promenades.csv`: StreetLife's role 1 cannot walk, and the 0.98 m span rule would reject the walk to E2.
2. **Step.** In `StreetCrowd` (`Crowd/StreetCrowd.cs`, where `street.Step(car, dt, walker, passenger)` runs, line 288), after that call:
   ```csharp
   int n = 0;
   for (int i = 0; i < street.Residents.Length && n < stopOthers.Length; i++)
   {
       var r = street.Residents[i];
       if (Vector2.DistanceSquared(r.Position, StopCentre) > 30*30) { stopLast[i] = r.Position; continue; }
       stopVelocity[n] = dt > 0 ? (r.Position - stopLast[i]) / dt : Vector2.Zero;
       stopOthers[n++] = r.Position;
       stopLast[i] = r.Position;
   }
   stop.Step(dt, walker, stopOthers, stopVelocity, n);
   ```
   `stopOthers`, `stopVelocity` (64 each) and `stopLast` (one per resident) are allocated once. `StopCentre` is (−33, −410). Use the same `walker` box the crowd receives (default when driving). Call `stop.Reset()` wherever `street.Reset(car)` runs. A paused game passes `dt = 0`, which the controller ignores.
3. **Pose (shared, yours).** Draw `stop.People` with the existing rigs: position `Position`, facing `Facing` (degrees, clockwise from +Z), `Walk` and `Beat` as a walking resident's, hidden when `Visible` is false. `Weight` (−1…1) and `HeadYaw` (radians) are offered for a hip shift and a head turn after `Stride.Solve`; there is no such input in `Stride` today. Draw them in the same batches as the crowd (style 4, 11, 6) and include their `Contact` boxes wherever the crowd's `Boxes` are used for the GT and the player.
4. **Checks.** Re-run `dotnet run -c Release --project unity/Tools/Crowd/DomovyStop/Replay` and the Crowd and FootTraffic checks after any change to `Promenades.csv`, `Ground.bytes` or residents 207 and 214.

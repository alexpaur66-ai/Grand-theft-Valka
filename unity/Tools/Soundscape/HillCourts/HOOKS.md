# Hook recipe (shared runtime, for the integrator)

Written against main `fdf18c1`. Steps 1, 2 and 4 were applied in a scratch worktree (and reverted) with `HillCourtsSound.cs` added to `unity/Checks/Sound/Sound.csproj`: it compiled with warnings as errors and `dotnet run -c Release --project unity/Checks/Sound` exited 0. Step 3 (`DriveSound.cs`, Unity code) was not compiled. Four small edits; the layer lives in its own file.

1. **Copy** `HillCourtsSound.cs` to `Assets/PragueDrive/Sound/HillCourtsSound.cs` and run `python3 unity/Tools/metadata.py` to add its `.meta`.

2. **`DriveSynth.cs`, `DriveFrame`**: add a field next to `Clock`:

   ```csharp
   public HillCourtsListener HillCourts { get; set; }
   ```

3. **`DriveSound.cs`, `UpdateDrive`**, right after `frame.Clock = CityClockListener.At(...)`:

   ```csharp
   frame.HillCourts = HillCourtsListener.At(at.x, at.z, right.x, right.z,
       indoor || Cockpit || riding ? 1 : 0, rain);
   ```

4. **`DriveSynth.cs`**: a field, a reset with the scene, and the mix in `DetailBlock` (which the render loop scales by `ambience.Value`):

   ```csharp
   readonly HillCourtsSound hillCourts;                 // field, next to clock
   hillCourts = new HillCourtsSound(sampleRate);        // constructor, after clock
   // in DetailBlock, inside `if (frame.Scene != lastScene)` next to clock.Reset():
   hillCourts.Reset();
   // in DetailBlock, after clock.MixInto(...):
   hillCourts.MixInto(stereo, 2, frame.HillCourts, gain, frame.Paused);
   ```

   `gain` is already 0 when the drive is muted or the Master or Ambience fader is at zero, which freezes the layer like a pause.

**After wiring**, check in the player: walk the Domovy central path from Ostrovského to the main door and the W3 steps towards the log store with the Ambience fader at 100 % and 0 %; pause and resume next to the window; use the map teleport to and from the hill. The Sound checks project (`unity/Checks`) has no case for this layer yet.

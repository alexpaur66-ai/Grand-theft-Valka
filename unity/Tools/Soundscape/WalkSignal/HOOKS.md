# Hook recipe (shared runtime, for the integrator)

Written against main `408ad39`. Steps 1, 2 and 4 were applied in a scratch worktree with `WalkSignalSound.cs` added to `unity/Checks/Sound/Sound.csproj` (that project already compiles `Signals/SignalCycle.cs`). It compiled with warnings as errors and `dotnet run -c Release --project unity/Checks/Sound` exited 0. The edits were then reverted. Steps 3 and 5 are Unity code and were not compiled.

1. **Copy** `WalkSignalSound.cs` to `Assets/PragueDrive/Sound/WalkSignalSound.cs` and run `python3 unity/Tools/metadata.py` to add its `.meta`.

2. **`DriveSynth.cs`, `DriveFrame`**, next to `Clock`:

   ```csharp
   public WalkSignalListener WalkSignal { get; set; }
   ```

3. **`DriveSound.cs`** (add `using PragueDrive.Signals;`):

   ```csharp
   // fields
   internal SignalController Junction { get; set; }
   WalkCueTracker walkCue;
   int walkSouth = -1;
   ```

   In `UpdateDrive`, right after `frame.Chime = clock.Step(...)`:

   ```csharp
   if (walkSouth < 0 && Junction != null) walkSouth = Junction.Plan.Index("WalkSouth");
   walkCue.Update(WalkCueTracker.From(Junction, walkSouth), paused ? 0 : stepSeconds, paused);
   frame.WalkSignal = WalkSignalListener.At(walkCue, at.x, at.z, right.x, right.z,
       indoor || Cockpit || riding ? 1 : 0);
   ```

   Call it after `junction.Tick` in the same frame where possible, so the sound changes on the frame the lamp changes. If `UpdateDrive` runs first, the cue lags the lamp by one frame.

4. **`DriveSynth.cs`**: field, construction, scene reset and mix in `DetailBlock` (the render loop scales the detail bus by `ambience.Value`):

   ```csharp
   readonly WalkSignalSound walkSignal;                    // field, next to clock
   walkSignal = new WalkSignalSound(sampleRate);           // constructor, after clock
   // in DetailBlock, inside `if (frame.Scene != lastScene)`, next to clock.Reset():
   walkSignal.Reset();
   // in DetailBlock, after clock.MixInto(...):
   walkSignal.MixInto(stereo, 2, frame.WalkSignal, gain, frame.Paused);
   ```

5. **`PragueGame.cs`**, where the junction is built (after `junctionPlayer = new PlayerJunction(...)`):

   ```csharp
   sound.Junction = junction.Controller;
   ```

   A district reset (`junction.Reset()`) turns the controller off and on again; the tracker sees the cue change and restarts the beat, so nothing else is needed. On a teleport the scene counter changes and step 4 resets the voices.

**After wiring**, check in the player: stand at the south button with the Ambience fader at 100 % and 0 %, press E, listen through walk and clearing, pause during walk, sit in the GT at the Radlická stop line, and use the map teleport away and back. Do not label the sound in the UI as an aid for blind people; it follows the game's invented signal plan.

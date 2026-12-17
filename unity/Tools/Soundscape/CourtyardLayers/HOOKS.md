# Hooking CourtCrockery into the game

Written against main `64232c9`. Four shared files change; nothing else.

1. Copy `unity/Tools/Soundscape/CourtyardLayers/CourtCrockery.cs` to
   `unity/Assets/PragueDrive/Sound/CourtCrockery.cs` and create its `.meta`
   the way the project usually does (then run `python3 unity/Tools/metadata.py`).
2. Apply the zero-context patch from the repository root:

   ```
   git apply --unidiff-zero unity/Tools/Soundscape/CourtyardLayers/court.diff
   git diff --check
   ```

   It:
   * adds `public bool CourtMuted;` to `HillCourtsSound` and skips the court
     schedule when it is set (the garden is unchanged);
   * in `DriveSynth`, constructs `HillCourtsSound` with `CourtMuted = true`,
     adds a `CourtCrockery` field, resets it with `hillCourts.Reset()` and
     mixes it right after `hillCourts.MixInto` with the same frame, gain and
     pause flag (Ambience bus, same as now);
   * adds `CourtCrockery.cs` to `unity/Checks/Sound/Sound.csproj` and
     `unity/Checks/MixTransitions/MixTransitions.csproj`.
3. Run `dotnet run -c Release --project unity/Checks/Sound` and
   `unity/Checks/MixTransitions`.

Tried in a scratch copy of `64232c9` and reverted: `git apply --check
--unidiff-zero` passes, `git diff --check` is clean, Sound exits 0
("Hill courts … wet court with crowd −67.9 dBFS RMS", main −61.8 in that
8.5 s window) and MixTransitions reports 0 failures. No Unity editor or
player ran.

`CourtCrockery.Trace` is a test hook; leave it null in the game.

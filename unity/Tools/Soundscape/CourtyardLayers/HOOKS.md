# Hooking CourtCrockery into the game

Written against main `64232c9`; `court.diff` regenerated and re-tested on main `5e8ed71`. Four shared files change; nothing else.

1. Copy `unity/Tools/Soundscape/CourtyardLayers/CourtCrockery.cs` to
   `unity/Assets/PragueDrive/Sound/CourtCrockery.cs` and create its `.meta`
   the way the project usually does (then run `python3 unity/Tools/metadata.py`).
2. Apply the edits from the repository root. Preferred, anchored on text
   (each anchor must occur exactly once or nothing is written; it also copies
   the class, so step 1 is then only the `.meta`):

   ```
   python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py --check
   python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py
   git diff --check
   ```

   Or the same edits as a zero-context patch, only on `5e8ed71` or a main
   where these four files are unchanged:

   ```
   git apply --unidiff-zero unity/Tools/Soundscape/CourtyardLayers/court.diff
   ```

   Caution: a zero-context patch has no context to reject a moved file.
   The first version of this diff, made on `64232c9`, still passed `git apply
   --check` on `5e8ed71` after `DriveSynth.cs` grew by 100 lines, and put
   two lines into the wrong methods. Use the script if `DriveSynth.cs` has
   moved.

   The edits:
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

Tried in scratch copies of `64232c9` (diff) and `5e8ed71` (script, then
the regenerated diff), both reverted: `git diff --check` is clean, Sound
exits 0 ("Hill courts … wet court with crowd −67.9 dBFS RMS"; `64232c9`
without the hook −61.8 in that 8.5 s window) and MixTransitions reports
0 failures. No Unity editor or player ran.

`CourtCrockery.Trace` is a test hook; leave it null in the game.

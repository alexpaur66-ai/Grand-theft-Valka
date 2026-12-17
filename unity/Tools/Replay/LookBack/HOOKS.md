# LookBack hook recipe (not applied)

Target: `unity/Assets/PragueDrive/Runtime/PragueGame.cs` on main `70f454c`. Move `LookBack.cs` to `Assets/PragueDrive/Replay/` with a new `.meta` (run `python3 unity/Tools/metadata.py` afterwards). F9 is unused on main.

1. **Fields.**
   ```csharp
   readonly LookBack.LookBackTape lookTape = new LookBack.LookBackTape(12, 144);
   LookBack.LookBackPlayer look;
   LookBack.LookBackPlayer Look => look ??= new LookBack.LookBackPlayer(lookTape, 10);
   ```
2. **Record.** Directly after `Presentation.Advance(Car, dt);` (line 1071):
   ```csharp
   lookTape.Record(dt, new LookBack.LookBackFrame { Pose = Ride, Rain = rain, Wetness = Car.Wetness,
       Speed = Car.Speed, Impact = Car.TouchedObstacle });
   ```
   Do not record on foot, on the tram, in the map, in photo mode or while paused.
3. **Cuts.** Next to every `Presentation.Snap(Car)` (lines 404, 511, 530, 577) call `lookTape.MarkCut()`. When `Car.RestoredSafePose` is set after a step, also call `lookTape.MarkCut()` before the next `Record`.
4. **Enter and leave.** Before the step block in `Update`, when `State == Mode.Driving && !OnFoot && !OnTram`:
   ```csharp
   if (Input.GetKeyDown(KeyCode.F9))
   {
       if (Look.Playing) Look.Exit();
       else if (Look.TryEnter(true, Ride) == LookBack.LookBackRefusal.TooShort) Show("Nothing to replay yet");
   }
   if (Look.Playing)
   {
       if (Input.GetKeyDown(KeyCode.Escape) || menu) { Look.Exit(); return; }
       if (Input.GetKeyDown(KeyCode.Space)) Look.Paused = !Look.Paused;
       if (Input.GetKeyDown(KeyCode.Tab)) Look.NextRate();
       if (Input.GetKeyDown(KeyCode.LeftArrow)) Look.Seek(Look.Position - 2);
       if (Input.GetKeyDown(KeyCode.RightArrow)) Look.Seek(Look.Position + 2);
       Look.Step(Time.unscaledDeltaTime);
       DrawLookBack();   // place gt from Look.Frame, camera from LookBackCamera.Chase(lookTape, Look.TapeTime, ...)
       return;           // nothing below runs: no Car.Step, traffic, junction, tram, clock or recording
   }
   ```
   Check that Tab and the arrows don't collide with what the driving block reads in the same frame; the early `return` keeps them out of it.
5. **First live frame.** Replace `float dt = Mathf.Min(.1f, Time.unscaledDeltaTime);` with `float dt = Look.LiveSeconds(Mathf.Min(.1f, Time.unscaledDeltaTime));` and skip the simulation when `dt == 0`, as for a paused frame. Restore `gt.Place(Car, Ride, …)` and `rig.Snap(Ride)` on exit so the car and camera show `Look.LivePose`.
6. **Lost focus and photo.** In `OnApplicationFocus(false)` call `Look.Exit(true)`. Refuse photo mode and the map while `Look.Playing`.
7. **World during playback.** Hide `trafficView`, `vehicles` (trams), residents and walkers while `Look.Playing` (`LookBackWorld.ShowMovingActors == false`). In the skid view, hide strips whose birth time is later than the clip start. Feed `Look.Frame.Rain` and `Look.Frame.Wetness` to the glass, spray and wiper views instead of the live values. Show `$"Replay −{Look.SecondsAgo:F1} s"` and the rate in the corner.
8. **Sound.** Mute engine, tyres and traffic while playing, or drive the engine voice from `Look.Frame.Speed`; keep the radio paused like the map does.

After integration: run the existing `unity/Checks/Replay`, `RideInterpolation` and Sound checks, then in a player drive a bend in rain, press F9, scrub, try ½× and ¼×, swap body and respawn before entering, and confirm the live car and camera continue without a jump.

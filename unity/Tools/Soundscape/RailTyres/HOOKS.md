# Hooking RailTyres into the drive sound

For the integrator. Base: main `70f454c`. Three edits, all in shared files.

1. Add `unity/Tools/Soundscape/RailTyres/RailTyreSound.cs` to
   `Assets/PragueDrive/Sound/` (with a `.meta`), and to
   `unity/Checks/Sound/Sound.csproj`.
2. `Sound/DriveSynth.cs`: add a field and construct it with the device rate.

   ```csharp
   readonly RailTyreSound railTyres;
   // in the constructor, after sampleRate is set:
   railTyres = new RailTyreSound(sampleRate);
   ```

   At the end of `Render(float[] data, int channels, DriveFrame target)`,
   after the main mix has been written and `muted` is known:

   ```csharp
   railTyres.Render(data, channels, target.Rails, new RailTyreFrame {
       Speed = target.Speed, Volume = target.Volume * target.Levels.Gain(MixBus.Master) * target.Levels.Gain(MixBus.Road),
       Wet = target.Rain * target.RainRoadCover,
       Cockpit = target.Cockpit, Crossover = target.Crossover, Paused = muted });
   ```

   `MixBus.Road` is the bus the current rail tick follows through `roadMix`.
   The layer applies no ramp of its own to volume changes; if `roadMix`
   ramps, pass its current value instead.
3. `Sound/RailSound.cs`: stop playing `bank.Rail`, so the two do not double.
   The simplest change is to return early from `Strike` (keep `Crossings` so
   the generation and time bookkeeping stays the same), or delete the
   `Crossings`/`MixRails` calls in `DriveSynth.Render`.
   `WheelRails`, `RailFrame` and `RailCrossings` stay as they are.

Then run `unity/Checks/Sound`. `RailDrive` and `RailTiming` find attacks with
an absolute threshold of 0.066 on the isolated signal; the layer's square
crossing at 30 km/h peaks at about 0.19, the same as the current tick, but
shallow crossings are now louder, so those thresholds may need a look.

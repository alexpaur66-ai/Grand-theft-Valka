# South crossing sound

The signal controller advances before the listener mix. The two pole locations come from `AndelJunction.WalkPoles`. A check fails if the audio positions move away from them.

1. `PragueGame` binds the live controller when it creates `DriveSound`. The sound component looks up `WalkSouth` once.
2. `DriveSound.UpdateDrive` reads the lamp after the junction step. A missing or disabled group and the flashing interval are silent. The same enclosure calculation serves the courtyard and crossing sounds.
3. `DriveFrame` carries an immutable listener snapshot. `DriveSynth.DetailBlock` mixes the tick through Surroundings. The oscillator resets with the district. A muted bus discards its filter tail and synchronises to the elapsed time in the live lamp state when audio resumes.

Run these commands from the repository root.

```sh
dotnet run -c Release --project unity/Tools/Soundscape/WalkSignal/Check
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Checks/Sound -- --crossing-wav crossing.wav
```

The final command writes a 48 kHz stereo WAV. It uses the production controller and mixer with a listener walking west, scripted footsteps and a low crowd bed. The clip on the guide page is 16 dB louder for convenient listening.

In a Windows player, press **E** near either south pole. Check the transition at the lamp, both ears when turning, the cut at clearance, menu pause, fader changes, restart and moving beyond 30 metres.

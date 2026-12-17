# Garden window integration

This feature is installed in the Na Konvářce flat. The original `hooks.diff` records an early proposal against `5c8d8d5`. It predates the bedside lamp, the Ambience fader fix and the live interaction test. The production sources below are authoritative.

## Controls and state

- [GardenVent.cs](../../../Assets/PragueDrive/Flats/GardenVent.cs) tests reach, advances the bottom hinge, moves the toggle and synthesizes release, stay and closing cues. Reversing partway avoids another release click.
- [FlatView.cs](../../../Assets/PragueDrive/Runtime/FlatView.cs) reserves the exit and print shop first. In the garden flat the pull cord wins over the lamp only where it is closer. In Anděl the bedroom switch keeps its own reach. Press **E** or the enabled Xbox controller’s **A**.
- [FlatView.GardenVent.cs](../../../Assets/PragueDrive/Runtime/FlatView.GardenVent.cs) loads `Flats/GardenListening` once with the room. It rotates the sash around the baked pivot in district coordinates. The clips use the output sample rate, pause in place, stop on exit and are released when the room is disposed.
- [PragueGame.cs](../../../Assets/PragueDrive/Runtime/PragueGame.cs) passes the volume, Master and Ambience levels and pause status to the latch. It sends the changing enclosure to [DriveSound.cs](../../../Assets/PragueDrive/Sound/DriveSound.cs) only for the room mix. The separate latch stays inside the window. The wall filter affects street sounds.

## Check a change

From the repository root, use the existing district Python environment and .NET 8. The asset checks are read-only. The optional recording step needs a **new output folder**.

```sh
python3 -B unity/Tools/Flats/GardenListening/vent.py --check
python3 -B -m unittest discover -s unity/Tools/Flats/GardenListening
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project unity/Tools/Flats/GardenListening/check
dotnet run -c Release --project unity/Checks/PhotoLoop
dotnet run -c Release --project unity/Checks/Packs
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Checks/MixTransitions
```

PhotoLoop walks to the cord, opens it with Master muted, checks Ambience mute, pauses, resumes and closes. It walks to the other apartment's switch and verifies the two rooms keep their own state. It uses real `FlatView` calls with transform, clip and audio-source doubles. Packs reads the installed PD01 file. The Unity 6 reference assembly check compiles both the runtime and Editor code. Native audio routing, controller feel and the view from a moving player still need a player run.

## Recreate the listening take

```sh
dotnet run -c Release --project unity/Tools/Flats/GardenListening/check -- --listen unity/Assets/PragueDrive/Resources/Smichov window-take
ffmpeg -f f32le -ar 48000 -ac 2 -i window-take/garden.f32 -af "volume=32dB,afade=t=in:d=0.2,afade=t=out:st=15.25:d=0.74" window-take/listen.wav
```

[WindowTake.cs](check/WindowTake.cs) runs the game’s hinge and garden listener at 60 Hz and the synthesizer at 48 kHz stereo. It uses real terrain, camera tops, overhangs and obstacles. The listener stays by the cord and faces the window. The take omits moving traffic, conversations and radio. Its wall filter and latch panning approximate Unity's native spatial playback. The 32 dB boost is for the quiet listening example only. The game always respects player volume.

[The 16-second clip](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Na-Konvarce-window.mp4) uses the exported transforms in `poses.csv` and an authored camera at 30 fps in an offline Vulkan renderer. The player opens the vent at 3 seconds and closes it at 12. The interior is original. Exterior map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0. Height data include ČÚZK, CC BY 4.0 and NASA SRTM.

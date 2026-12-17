# Playing Valka Radio

[CarRadio](../../Assets/PragueDrive/Runtime/CarRadio.cs) belongs on a separate child of the game. Create it on the first power press. Its stereo AudioSource and low-pass filter are independent of the engine synthesizer and use the existing camera listener. The component requests only the five local [radio clips](README.md): the four album tracks and Night on the Valley. A missing clip, load timeout or playback failure silences the station. Press **T** to switch off and again to retry.

Feed `Mix(muted, paused, onFoot, distanceMetres)` on state changes and every active frame. Use the distance from the walker to the GT. The game uses `DriveGain` to lower the master level in the driving synthesizer. At full level the radio plays at 0.48 and the street mix drops to 65% of its original gain. Outside the GT the music softens over 380 ms, loses treble above about 1.1 kHz and drops to silence by 16 m. The album keeps running out of earshot and while muted.

The [clock](../../Assets/PragueDrive/Radio/RadioClock.cs) uses imported sample counts and the Unity DSP time delta. The 240 ms fade runs in LateUpdate, including when the map is open. The clock holds its position during the outgoing tail. Playback seeks back there on resume. Skips take effect at silence so a press in the last fraction of a track advances only once. Losing focus stops the stream immediately because further frames are not guaranteed. Resume fades back in. Each change opens one stream and may include a short buffering gap.

## Checks

Run from the repository root with .NET 8.

```sh
dotnet run -c Release --project unity/Checks/Radio
dotnet run -c Release --project unity/Checks/CarRadio
```

The second check runs the component against a simulated Unity audio API. It covers loading, buffering, the handover to track five, pause and resume inside it, its wrap to track one, skips from every track, silence, mute, distance, device changes, pause, failures and allocations. Check the imported clips, decoder timing and mix in a Windows player.

1. Start a drive. Confirm the radio is off. Turn it on and let all five tracks run for about 8 minutes 8 seconds (487.6 s). Listen for the opening of Blue Hour on Kampa again and compare the HUD to the music. Check the joins for gaps or clicks, especially Radlice Redline into Night on the Valley and its ring-out back into Blue Hour on Kampa.
2. Skip twice quickly, then try a single skip during a final fade. Open the map mid-song, switch applications, return and resume. Listen for a smooth restart at the held position. Repeat while changing audio devices.
3. Mute the game. Check immediate silence and continued song progress. Unmute and sound the horn while driving on cobbles. Listen for distortion or masked road sounds.
4. Leave the car, walk at least 16 m away, return and get back in. Check that the music fades with distance and keeps its place. Power off, wait, then turn it back on and check the song resumes.

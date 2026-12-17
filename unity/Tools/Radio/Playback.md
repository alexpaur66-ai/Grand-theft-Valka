# Playing Valka Radio

[CarRadio](../../Assets/PragueDrive/Runtime/CarRadio.cs) starts on the first power press. Its stereo AudioSource and low-pass filter use the game listener. The component requests five local clips in playback order. A missing clip, load timeout or playback failure silences the station. Press **T** to switch off and again to retry. [Track list](README.md)

The game updates `Mix` on state changes and every active frame with the current receiver, distance and faders. At full level in the car the radio source plays at 0.48 and the driving synthesizer falls to 65% of its normal gain. Outside the parked car the sound softens over 380 ms, loses treble above about 1.1 kHz and fades to silence by 16 m, measured from the pedestrian. The playlist keeps running out of earshot and while muted. Muted music yields the full driving and tram mix.

The Vltava GT and crossover share one receiver. A stationary **F5** switch keeps its playhead and faders. Parking in the garage follows the same distance rule. The car radio is muted while riding the tram or visiting a flat. The flats share a separate stereo with its own power and playhead. In a flat, **T** toggles that stereo and **N** advances its playlist. The **F2** radio subtitle shows the relevant receiver or explains when the car radio is out of range or muted on the tram.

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
4. Park in the Pod Děvínem garage, walk at least 16 m away, then get back in. Check the exterior fade and switch cars at rest with **F5**. Power off, wait, then turn it back on and check the song resumes.
5. Leave the car playing, board the tram and listen for the cabin at its normal level. Visit either flat, turn on the stereo and skip to Night on the Valley. After leaving, check that the car radio has its own playhead.

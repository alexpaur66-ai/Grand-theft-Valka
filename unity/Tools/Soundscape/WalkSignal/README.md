# Walk signal tick at the Anděl south crossing (tasks 284–286)

An original, dry mechanical tick from the two walk poles of the south crossing across Radlická. It follows the game's own walk lamp for that crossing (`WalkSouth` in `AndelJunction.Plan()`):

| Lamp (`SignalController.Walk`) | Sound |
| --- | --- |
| Don't walk | slow tick, 1.5 a second |
| Walk | fast tick, 8 a second |
| Clearing (flashing walk) | nothing; a ringing tick is cut to exact zero within 4 ms |
| Signals off, paused, muted, Ambience at 0, beyond 30 m | nothing written to the buffer |

This is game ambience that mirrors an invented signal plan. It is not an accessibility aid, and the game should not present it as one. Nothing here is a recording; the tick is synthesised.

## Reference used

The cadences and pitch band follow the Czech decree on road signs, **vyhláška č. 294/2015 Sb., § 14** ([consolidated text](https://www.zakonyprolidi.cz/cs/2015-294), read 2026-12-17):

- (2) acoustic signals at crossings sound as ticking or short tones of 450 to 550 Hz;
- (4) the red phase is announced at 1.5 Hz ("1,5 tepů za sekundu");
- (5) the green phase is announced at 8 Hz ("8 tepů za sekundu").

The repealed predecessor, vyhláška č. 30/2001 Sb., § 25 ([text](https://www.zakonyprolidi.cz/cs/2001-30), in force until 2015-12-31), gave the same "cca 1,5 Hz" and "cca 8 Hz" and described the sound as an intermittently switched relay (tikání) or short tone pulses. Decree 398/2009 Sb. (accessibility, annex 2, 2.2.2) requires acoustic signalling at signalled crossings and refers to the traffic rules for the sounds. No recording or measurement of a real Prague device was used. Real devices are often switched on by a blind person's remote transmitter (§ 14 (1)); the game ticks whenever the lamp is lit.

## What is a design choice

- The tick itself: a short noise click exciting three damped modes at 505, 1550 and 3990 Hz (decays 9, 4 and 1.2 ms; 30 % shorter during walk). Only the lowest mode is tied to the decree's band.
- Source position: on `AndelJunction.WalkPoles[2]` and `[3]`, 0.6 m below the ear (the decree 398/2009 puts the button at most 1.2 m high).
- Level: `3 / (3 + d)` with distance `d`, full to 20 m, smooth fade to exactly zero at 30 m. Indoors or in a cabin: −0.85 linear (−16.5 dB) and a low-pass from 12 kHz down to 1.2 kHz.
- Each pole ticks on the same beat; the far pole is heard later by its travel time (343 m/s).
- Equal-power panning (the [#230 PassBy](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/230) replay found linear panning swells at the side). The city clock layer uses linear panning.
- On every change of the lamp, a tick still ringing from the old meaning is cut within 4 ms. The new cadence starts on the frame the lamp changes.
- Loudness: −16.4 dBFS peak at the button at gain 1, about −21 dBFS at 2 m. Not compared with a real device or balanced by ear against the rest of the mix.

## Files

| Path | What |
| --- | --- |
| [WalkSignalSound.cs](../../../Assets/PragueDrive/Sound/WalkSignalSound.cs) | `WalkCue`, `WalkCueTracker` (game thread), `WalkSignalListener` (game → audio thread, by value), `WalkSignalSound` (audio thread, no allocation after construction). Namespace `PragueDrive`, uses `PragueDrive.Signals`. |
| `Check/` | Headless replay with the production `SignalController`, `AndelJunction` and `AndelPlan`, plus the WAV renderer. |
| `HOOKS.md` | Production wiring and the full mix replay. |

## Checks

```sh
dotnet run -c Release --project unity/Tools/Soundscape/WalkSignal/Check
dotnet run -c Release --project unity/Tools/Soundscape/WalkSignal/Check -- --wav walk-signal.wav
python3 unity/Tools/metadata.py
```

Result on main `408ad39`: 43 passed, 0 failed. `metadata.py`: 274 GUIDs, 0 added.

The replay starts the controller, presses the south button at 5 s and listens 1.2 m east of the east pole. The lamp shows walk at 28.675 s, clearing at 35.683 s and don't walk at 46.533 s on the controller clock.

- Wait: 41 onsets, 666.67 ms apart, worst error 0.21 ms. Walk: 56 onsets in 7.01 s, 125.00 ms apart, worst error 0.21 ms.
- First walk tick 28.4 ms after the lamp at 20 and 30 Hz frames, 8.9 ms at 144 Hz, 7.6 ms at 240 Hz: within one frame plus travel time. Same counts and beat at 20, 30, 60, 144 and 240 Hz frames × 44.1, 48 and 96 kHz audio; peak within 0.4 dB.
- Clearing: exactly zero from 4 ms after the first clearing block until don't walk (10.86 s). A tick ringing at −31.6 dBFS goes to exact zero 3.69 ms after the cue changes.
- Block sizes 1, 64, 333/17/1024 and 4096 samples produce bit-identical output to 800-sample blocks.
- Pause for 3 s mid-cycle: exactly zero from 15 ms after pausing; the controller and the beat resume where they were.
- 30.5, 60 and 400 m from the near pole: the buffer is untouched and no tick starts.
- Peak by distance (dBFS, gain 1): 1 m −18.9, 2 m −21.0, 4 m −23.7, 8 m −28.1, 16 m −32.6, 22 m −35.9, 26 m −45.6.
- Facing north with both poles to the west: left 16.8 dB over right; facing south: right 16.8 dB over left; mid-crossing: within 0.07 dB.
- Indoors or in the cabin: 19.0 dB quieter at 2 m.
- Same seed repeats exactly at another block size; another seed differs. Mono gets (L + R) / 2; with 6 channels only the front pair is written.
- `Reset()` before a teleport out of range gives an exactly silent next block. Gain 0, a non-finite listener and signals that are off are silent.
- 0 bytes allocated over 5,625 callbacks; 60 s of walk ticks in about 49 ms on this shared 4-core container (relative cost only).

The WAV option renders 80 s at 48 kHz: walking 26 m along the Plzeňská pavement at 1.3 m/s to the button, pressing at 20 s, waiting, then crossing at 1.2 m/s on walk (61.3 s). The dominant frequency of a tick in it is 504 Hz (FFT, 5.9 Hz bins); peak −18.3 dBFS.

## In the game

[Listen at the crossing](../../../../docs/unity/Radlicka-walk-signal.mp3). This 15-second production mix replay starts 25 seconds into a fresh signal cycle. The pedestrian presses at 5 seconds on that clock. About 3.7 seconds into the clip the slow tick switches to the faster beat. About 10.7 seconds in, the walk lamp starts clearing and the tick stops. Footsteps and the neighbourhood continue. The sample uses 16 dB of gain and fades at both ends.

The 44 checks include a muted hold followed by the next live beat. The production mixer also checks that the master and Surroundings controls work independently and that a closed cabin attenuates the signal. End-to-end timing and output on a physical Windows audio device still need validation. The north and east crossings are silent. The current model has distance, stereo direction and enclosure filtering. It does not simulate a passing tram or a building screening the speaker.

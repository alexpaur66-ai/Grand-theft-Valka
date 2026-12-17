# PassBy: street audio review and a drive-by replay

Tasks 278–280. This folder reviews three free GitHub audio projects against the game's own traffic sound. It then tests one original change in an isolated replay of a real drive-by. Nothing here is wired into the game. The proposed one-line hook is in [hook.diff](hook.diff).

## What the game already does

`Assets/PragueDrive/Sound/PassingCar.cs` gives each of the 11 traffic lanes its own procedural voice: exhaust pulses from the generated bank, tyre contact and tread noise. `TrafficListener.Hear` works out level, pan and Doppler for each car on each frame from the GT's position, heading and signed speed:

* Doppler: `(343 + v_listener) / (343 + v_car · away)` on the engine firing rate and the tread band.
* Level: `fade² / sqrt(1 + d²/24)`, silent from 64 m.
* Pan: the linear law `l = v(1 − p)`, `r = v(1 + p)` with `|p| ≤ 0.71`.
* The voices feed the shared street reflections and the cabin filter. The output limiter stays linear up to 0.56.

`RailSound.cs` plays timed wheel and rail strikes with a fixed ±0.38 pan. It has no distance or Doppler model, so the replay does not change it.

## Candidates (source read only, nothing built or run)

| Project | Pinned commit | Code licence | Assets and dependencies | Fit for us |
|---|---|---|---|---|
| [Steam Audio](https://github.com/ValveSoftware/steam-audio) 4.8.1 | `b93101c9dc1c80c7489b15755aea3e2b69873077` (2026-12-02) | Apache-2.0 (`LICENSE.md`) | Native `phonon` library per platform. `core/THIRDPARTY.md` lists Intel IPP under the Intel Simplified Software License, plus FFTS, PFFFT, MySOFA and Embree. Ships CIPIC and SADIE HRTF `.sofa` files in `core/data/hrtf/`; their licences were not checked. The Unity integration bundles one Unity-written header under MIT. | The strongest option for occlusion, HRTF and reflections, and still maintained. It replaces Unity's mixer path with a native plugin per platform, so adoption is a binary and security decision for the owner. Its air absorption is a three-band `exp(−a·d)` (`core/src/core/air_absorption.cpp`, coefficients 0.0002, 0.0017 and 0.0182 per metre). |
| [Resonance Audio](https://github.com/resonance-audio/resonance-audio) | `4556a46afd4ffae092aa281bfd072eb0279d3a29` (2022-09-08, last commit) | Apache-2.0 | SADIE HRTF data under Apache-2.0 (`third_party/SADIE_hrtf_database/LICENSE`). The Unity plugin needs Unity's NativeAudioPlugins, Embree, Ogg and Vorbis, cloned by script. | No commits since 2022. A native plugin with no evidence of Unity 6 testing. Rejected. |
| [engine-sim](https://github.com/ange-yaghi/engine-sim) | `85f7c3b959a908ed5232ede4f1a4ac7eafe6b630` (2023-01-22) | MIT | Five git submodules (delta-studio, piranha and others), a C++ desktop application with no Unity integration. | A physical engine simulation is far more than a pass-by voice needs, and porting it would bring its dependencies. Rejected. Its licence would allow reading the ideas. |

Rights and dates: commits read with `git ls-remote` and blobless shallow clones on 2026-12-17. Licence files were read at those commits. Maintenance is judged only from the last commit date. Issue trackers and archive flags were not checked.

**Recommendation.** Do not add a dependency now. Steam Audio is the only serious option. Its gain for us is occlusion behind the Smíchov blocks, and that needs scene geometry and a native plugin per platform. Prototype it separately, with the owner's agreement, if street occlusion becomes a priority.

## The measured change: equal-power traffic pan

The linear pan makes a car abreast louder in total than the same car in front. The excess is `10·log10(1 + p²)`, up to +1.77 dB at `|p| = 0.71`. A car beside you therefore swells by up to 1.5 dB when it is level with you, on top of the distance curve. Dividing each voice by `sqrt(1 + p²)` keeps the left/right ratio, so the bearing stays the same, and removes the swell.

Air absorption was tested as a second stage. The ISO 9613-1 rate at 4 kHz, 20 °C, 50 % humidity, is 0.030 dB/m, so only 1.9 dB of the upper band is lost over the full 64 m audible range. In the replay the share of energy above 4 kHz moved by 0.1 dB at 10 m and 0.4–1.0 dB at 60 m. The passing voice is mostly below 1.3 kHz. **Rejected: too small to hear for its CPU cost** (2–3 times the pan stage).

### Replay

`Program.cs` drives a saloon (model 1) along the real `Dobříšská south` lane from `Resources/Traffic/Lanes.csv` (488 m at 13.2 m/s), centred on a point 240 m along it. The listener is 3 m to the right of the lane centre line, either parked in the same direction (the car comes from behind and passes on the left) or driving the other way at 11 m/s. Each 1,024-sample block goes through the game's own `DriveSynth` twice, with and without the car, so the traffic stem is exact while the mix stays below the limiter knee.

```sh
cd unity/Tools/Soundscape/PassBy
dotnet run -c Release                    # 38 checks
dotnet run -c Release -- --wav /tmp/pass # also writes three 48 kHz WAVs
```

Results (2026-12-17, .NET 8.0.428, 4-core container, Release build):

| Rate | Listener | Bump now (max) | After | Bearing at closest, now → after | Engine 20 m before/after | Peak now → after | Pan stage |
|---|---|---|---|---|---|---|---|
| 44.1 kHz | parked | 1.48 dB | ≤ 0.19 dB | −11.4 → −11.4 dB | 85.6 / 79.4 Hz (×1.079) | 0.258 → 0.234 | 11 ns/sample |
| 44.1 kHz | oncoming 11 m/s | 1.41 dB | ≤ 0.23 dB | −11.2 → −11.2 dB | 88.3 / 76.9 Hz (×1.149) | 0.272 → 0.256 | 18 ns/sample |
| 48 kHz | parked | 1.51 dB | ≤ 0.22 dB | −11.3 → −11.3 dB | 85.6 / 79.4 Hz | 0.316 → 0.291 | 4 ns/sample |
| 48 kHz | oncoming 11 m/s | 1.35 dB | ≤ 0.21 dB | −11.0 → −11.0 dB | 88.3 / 76.9 Hz | 0.282 → 0.267 | 20 ns/sample |
| 96 kHz | parked | 1.52 dB | ≤ 0.29 dB | −11.2 → −11.2 dB | 85.6 / 79.4 Hz | 0.298 → 0.274 | 5 ns/sample |
| 96 kHz | oncoming 11 m/s | 1.47 dB | ≤ 0.27 dB | −11.5 → −11.5 dB | 88.3 / 76.9 Hz | 0.287 → 0.259 | 12 ns/sample |

* "Bump" is total stereo power over twice the mid power, in blocks within 30 m that hold at least 1 % of the loudest block's energy. The current mix matches `10·log10(1 + p²)` within 0.2–0.28 dB. That spread is the measurement floor: the stem also contains the street reflections, which the synth adds in the middle. The equal-power result sits inside the same floor.
* Doppler: parked, the 20 m before/after ratio is ×1.079, which matches `(343 + 13.2)/(343 − 13.2)` = 1.080. Driving towards the car raises it to ×1.149. Doppler is unchanged by this proposal.
* No clipping: every peak stays below the 0.56 limiter knee, and the change lowers peaks.
* Zero bytes allocated in the processing loop at every rate. Timings come from a shared container and vary between runs; they indicate cost, not hardware performance.
* The ISO 9613-1 code reproduces 3.66, 33.1 and 118.4 dB/km at 1, 4 and 8 kHz (10 °C, 70 %). The check compares these with the table values 3.7, 32.8 and 117 dB/km. Those table values come from memory of ISO 9613-2 Table 2 and were not re-read from the standard here.

### Hook (for the integrator)

[hook.diff](hook.diff) adds two lines to `Pass.Mix` in `Assets/PragueDrive/Sound/PassingCar.cs`. It was applied in scratch, `unity/Checks/Sound` ran and passed (`dotnet run -c Release`, exit 0), and the file was restored. The only reported difference: the passing saloon at 3 m to the right measures 0.032 RMS instead of 0.037 (−1.2 dB). The balance stays at 11.5 dB right and Doppler at 76 → 71 Hz. The check's 0.02–0.06 window still holds. The cost is one square root per audible voice per sample.

## Unknowns and next step

* Decide whether to make up the −1.2 dB on side passes with the traffic bus gain in `MixLevels.cs`. Not attempted: it is a shared mix decision.
* No Unity editor or player ran. The replay uses the game's synth in .NET, not Unity's audio thread.
* Listening: compare `pass-current.wav` and `pass-equal-power.wav` from `--wav`. The WAVs are generated, not committed.

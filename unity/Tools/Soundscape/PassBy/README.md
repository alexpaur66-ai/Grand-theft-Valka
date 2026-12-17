# PassBy: street audio review and a drive-by replay

Tasks 278–280. This folder reviews three free GitHub audio projects and replays the game's passing vehicle sound on a surveyed lane. The game uses equal-power panning for direct traffic sound and keeps a separate mono feed for the street reflections.

## Game mixer

`Assets/PragueDrive/Sound/PassingCar.cs` gives each of the 11 traffic lanes its own procedural voice driven by exhaust pulses, tyre contact and tread noise. `TrafficListener.Hear` uses the active listener's position and view direction for bearing. The listener's physical velocity and the vehicle's movement determine Doppler.

* Doppler multiplies the firing rate and tread band by `(343 + v_listener) / (343 + v_car · away)`.
* Level follows `fade² / sqrt(1 + d²/24)` and is silent from 64 m.
* Pan scales the direct voice by `1 / sqrt(1 + p²)` before applying the channel weights `(1 − p)` and `(1 + p)`, with `|p| ≤ 0.71`.
* The voices feed the shared street reflections and the cabin filter. The output limiter stays linear up to 0.56.

`RailSound.cs` plays timed wheel and rail strikes with a fixed ±0.38 pan. It has no distance or Doppler model, so the replay does not change it.

## Candidates (source read only, nothing built or run)

| Project | Pinned commit | Code licence | Assets and dependencies | Fit for us |
|---|---|---|---|---|
| [Steam Audio](https://github.com/ValveSoftware/steam-audio) 4.8.1 | `b93101c9dc1c80c7489b15755aea3e2b69873077` (2026-12-02) | Apache-2.0 (`LICENSE.md`) | Native `phonon` library per platform. `core/THIRDPARTY.md` lists Intel IPP under the Intel Simplified Software License, plus FFTS, PFFFT, MySOFA and Embree. Ships CIPIC and SADIE HRTF `.sofa` files in `core/data/hrtf/`; their licences were not checked. The Unity integration bundles one Unity-written header under MIT. | The strongest option for occlusion, HRTF and reflections, and still maintained. It replaces Unity's mixer path with a native plugin per platform, so adoption is a binary and security decision for the owner. Its air absorption is a three-band `exp(−a·d)` (`core/src/core/air_absorption.cpp`, coefficients 0.0002, 0.0017 and 0.0182 per metre). |
| [Resonance Audio](https://github.com/resonance-audio/resonance-audio) | `4556a46afd4ffae092aa281bfd072eb0279d3a29` (2022-09-08, last commit) | Apache-2.0 | SADIE HRTF data under Apache-2.0 (`third_party/SADIE_hrtf_database/LICENSE`). The Unity plugin needs Unity's NativeAudioPlugins, Embree, Ogg and Vorbis, cloned by script. | No commits since 2022. A native plugin with no evidence of Unity 6 testing. Rejected. |
| [engine-sim](https://github.com/ange-yaghi/engine-sim) | `85f7c3b959a908ed5232ede4f1a4ac7eafe6b630` (2023-01-22) | MIT | Five git submodules (delta-studio, piranha and others), a C++ desktop application with no Unity integration. | A physical engine simulation is far more than a pass-by voice needs, and porting it would bring its dependencies. Rejected. Its licence would allow reading the ideas. |

Rights and dates: commits read with `git ls-remote` and blobless shallow clones on 2026-12-17. Licence files were read at those commits. Maintenance is judged only from the last commit date. Issue trackers and archive flags were not checked.

The project keeps its procedural sound path. The Steam Audio occlusion model would require adding the Smíchov geometry to a separate acoustic scene and supplying a native plugin for each platform.

## The measured change: equal-power traffic pan

The former linear pan added `10·log10(1 + p²)` to the total stereo power as the car moved to the side, up to +1.77 dB at `|p| = 0.71`. Normalising the direct voice keeps the left/right ratio and lets distance and vehicle motion govern the swell. The shared room delay receives the original mono voice, so turning the listener steers the direct sound while reflected energy stays steady. Centered direct gain and the Surroundings fader retain their settings.

Air absorption was tested as a second stage. The ISO 9613-1 rate at 4 kHz, 20 °C, 50 % humidity, is 0.030 dB/m, so only 1.9 dB of the upper band is lost over the full 64 m audible range. In the replay the share of energy above 4 kHz moved by 0.1 dB at 10 m and 0.4–1.0 dB at 60 m. The passing voice is mostly below 1.3 kHz. The game keeps its existing traffic tone filters. The prototype air stage increased shaping time by a factor of two to three for this modest change in upper-band energy.

[Listen from the pavement](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Pass-by-Pavement-AB.mp3) · [Listen inside the GT with rain and radio](https://raw.githubusercontent.com/alexpaur66-ai/Grand-theft-Valka/main/docs/unity/Pass-by-Rainy-cockpit-radio-AB.mp3).

Each stereo pair plays the original 6.4 seconds and then the new take from 7.05 seconds. These offline mixes use the same traffic trajectory on Dobříšská, the in-game synth and a fixed radio gain. On headphones the change is clearest at closest approach. Direct and reflected traffic together peaked 1.17 dB lower at the pavement and 1.32 dB lower in the wet cockpit. The direct mono sum falls by up to 1.77 dB at the outermost pan.

### Replay

`Program.cs` places a saloon (model 1) along the surveyed `Dobříšská south` lane from `Resources/Traffic/Lanes.csv` (488 m at 13.2 m/s). The listener passes 3 m to the side at station 240 m, either parked with the saloon coming up on the left or moving toward it at 11 m/s. The game's `DriveSynth` renders each case with and without the saloon so the replay can measure the traffic separately below the limiter knee. The current replay compares stereo power with the same geometry and a centred direct voice.

```sh
cd unity/Tools/Soundscape/PassBy
dotnet run -c Release
dotnet run -c Release -- --wav /tmp/pass # also writes pass-equal-power.wav
```

The sound suite also checks direct power, bearing, street reflections and pause behavior in street, rain, cockpit, apartment and garage frames at 22.05, 44.1, 48, 96 and 192 kHz.

```sh
dotnet run -c Release --project ../../../Checks/Sound
```

### Original prototype measurements

To rerun the original experiment, provide a directory containing `DriveSynth.cs`, `PassingCar.cs`, `DriveWaves.cs` and `RailSound.cs` from `4699747`. This builds the old mixer and uses the original replay processor to export `pass-linear.wav`, `pass-proposal.wav` and `pass-proposal-air.wav`.

```sh
dotnet run -c Release -p:BeforePanSources=/tmp/before-pan -- --wav /tmp/pass
```

Results (2026-12-17, .NET 8.0.428, 4-core container, Release build):

| Rate | Listener | Linear boost (max) | With prototype | Bearing at closest, linear → prototype | Engine 20 m before/after | Peak linear → prototype | Pan stage |
|---|---|---|---|---|---|---|---|
| 44.1 kHz | parked | 1.48 dB | ≤ 0.19 dB | −11.4 → −11.4 dB | 85.6 / 79.4 Hz (×1.079) | 0.258 → 0.234 | 11 ns/sample |
| 44.1 kHz | oncoming 11 m/s | 1.41 dB | ≤ 0.23 dB | −11.2 → −11.2 dB | 88.3 / 76.9 Hz (×1.149) | 0.272 → 0.256 | 18 ns/sample |
| 48 kHz | parked | 1.51 dB | ≤ 0.22 dB | −11.3 → −11.3 dB | 85.6 / 79.4 Hz | 0.316 → 0.291 | 4 ns/sample |
| 48 kHz | oncoming 11 m/s | 1.35 dB | ≤ 0.21 dB | −11.0 → −11.0 dB | 88.3 / 76.9 Hz | 0.282 → 0.267 | 20 ns/sample |
| 96 kHz | parked | 1.52 dB | ≤ 0.29 dB | −11.2 → −11.2 dB | 85.6 / 79.4 Hz | 0.298 → 0.274 | 5 ns/sample |
| 96 kHz | oncoming 11 m/s | 1.47 dB | ≤ 0.27 dB | −11.5 → −11.5 dB | 88.3 / 76.9 Hz | 0.287 → 0.259 | 12 ns/sample |

* "Bump" is total stereo power over twice the mid power, in blocks within 30 m that hold at least 1 % of the loudest block's energy. The original linear mix matches `10·log10(1 + p²)` within 0.2–0.28 dB. That spread is the measurement floor: the stem also contains the street reflections, which the synth adds in the middle. The equal-power result sits inside the same floor.
* Doppler: parked, the 20 m before/after ratio is ×1.079, which matches `(343 + 13.2)/(343 − 13.2)` = 1.080. Driving towards the car raises it to ×1.149. Doppler is unchanged by this proposal.
* No clipping: every peak stays below the 0.56 limiter knee, and the change lowers peaks.
* Zero bytes allocated in the processing loop at every rate. Timings come from a shared container and vary between runs; they indicate cost, not hardware performance.
* The ISO 9613-1 code reproduces 3.66, 33.1 and 118.4 dB/km at 1, 4 and 8 kHz (10 °C, 70 %). The check compares these with the table values 3.7, 32.8 and 117 dB/km. Those table values come from memory of ISO 9613-2 Table 2 and were not re-read from the standard here.

The [original proposed hook](hook.diff) applied gain directly to the voice and therefore also changed the reflected energy. The shipped implementation sends the mono voice to the room before adding the direct stereo traffic mix. It uses one square root per audible voice per sample. The .NET replay and sound suite exercise the game synth outside Unity's audio device callback.

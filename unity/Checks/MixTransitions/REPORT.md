# Mix transitions report

Run `dotnet run -c Release --project unity/Checks/MixTransitions` from the repository root with .NET 8. It exits with 1 on any failure. Each recording is rendered twice and must be sample-identical.

The check compiles the shipped `DriveSynth`, `WalkSound`, `RainSound`, `RailSound`, `PassingCar`, `DriveWaves` and `MixLevels` sources unchanged. No audio assets are added and no runtime file is edited.

## Session

One continuous render per device rate (44.1 and 48 kHz) and callback size (1024 frames, Unity's default buffer, and 256). The `DriveFrame` changes only at callback boundaries, as it does when the game publishes a frame to the audio thread.

Cruise in third at 2400 rpm → full throttle to 5200 rpm → lift off → chase to driver's seat → back to chase → brake to a stop → shift 3→1 → get out (idle heard from outside, footsteps from 0.6 s) → get back in → pull away → shift 1→2 → mute (V) → unmute → pause → resume.

## Measures

- **Finite output and clipping** over the whole session. Peak must stay below 1.0.
- **Stereo**: side/mid ratio and L/R correlation while driving. Effectively mono output fails.
- **Stale sound**: during mute and pause, every sample from 80 ms after the change must be exactly zero.
- **Fades**: a mute or pause must take at least 5 ms to reach zero. The first 10 ms after unmute or resume must stay below 60 % of the steady level that follows.
- **Abrupt transitions**: the largest sample-to-sample step from 50 ms before to 300 ms after a change, divided by the largest step in the steady second before and after. Above 2.0 fails. The largest change between consecutive 10 ms RMS windows is also compared with the same measure in the steady signal. It fails above 0.6 and 1.5 times the steady value.
- **Gear shifts** play the deliberate gearbox one-shot. They are measured and listed but not judged.

## Self-test

The detectors are run against damaged copies of the 1024-frame recordings. Each fault must produce a failure that the clean recording does not:
hard cut to zero, a 0.25 DC step, a +12 dB jump, an instant mute with no fade, one stale block 200 ms into a mute, a resume at full level, a single NaN, a single clipped sample and a mono collapse. All nine were caught at both rates.

## Result on main `f4d0889`

```
44100 Hz, 1024-frame callbacks
  silent span at 18.11 s: last non-zero sample after 18.6 ms
  silent span at 20.64 s: last non-zero sample after 18.6 ms
  peak 0.358 (-8.9 dBFS), non-finite 0, stereo side/mid 0.145, L/R correlation 0.959
  | Transition | Judged | Step ratio | 10 ms envelope (steady) | RMS before | RMS after | Fade |
  | --- | --- | --- | --- | --- | --- | --- |
  | throttle to full, 2400→5200 rpm | yes | 0.66 | 0.44 (0.54) | -25.0 dB | -20.9 dB |  |
  | lift off, 5200→2600 rpm | yes | 0.93 | 0.29 (0.47) | -20.6 dB | -26.0 dB |  |
  | chase → driver's seat | yes | 0.78 | 0.53 (0.54) | -26.4 dB | -25.6 dB |  |
  | driver's seat → chase | yes | 0.89 | 0.46 (0.55) | -25.6 dB | -24.7 dB |  |
  | brake to a stop | yes | 0.87 | 0.49 (0.68) | -24.9 dB | -26.8 dB |  |
  | shift 3→1 while stopped | one-shot, listed only | 3.69 | 0.82 (0.83) | -27.8 dB | -29.6 dB |  |
  | get out, idle heard from outside | yes | 0.10 | 0.87 (0.88) | -29.5 dB | -34.5 dB |  |
  | get back in | yes | 0.16 | 0.86 (0.86) | -34.0 dB | -29.4 dB |  |
  | pull away | yes | 0.50 | 0.86 (0.85) | -29.5 dB | -23.7 dB |  |
  | shift 1→2 | one-shot, listed only | 2.30 | 0.54 (0.56) | -23.5 dB | -24.2 dB |  |
  | mute (V) | yes | 0.95 | 1.00 (0.41) | -24.3 dB | silent | 18.6 ms to zero |
  | unmute | yes | 1.05 | 1.00 (0.34) | silent | -24.3 dB | first 10 ms at 33 % of steady |
  | pause | yes | 1.12 | 1.00 (0.26) | -24.3 dB | silent | 18.6 ms to zero |
  | resume | yes | 0.89 | 1.00 (0.36) | silent | -24.2 dB | first 10 ms at 14 % of steady |
  detector self-test on this recording:
  caught  hard cut to zero at a camera change
  caught  0.25 step offset at a camera change
  caught  instant mute without fade
  caught  one stale block 200 ms into a mute
  caught  resume at full level
  caught  single NaN
  caught  one clipped sample
  caught  mono collapse
  caught  +12 dB jump at a camera change

44100 Hz, 256-frame callbacks
  silent span at 18.04 s: last non-zero sample after 18.6 ms
  silent span at 20.54 s: last non-zero sample after 18.6 ms
  peak 0.359 (-8.9 dBFS), non-finite 0, stereo side/mid 0.145, L/R correlation 0.959
  | Transition | Judged | Step ratio | 10 ms envelope (steady) | RMS before | RMS after | Fade |
  | --- | --- | --- | --- | --- | --- | --- |
  | throttle to full, 2400→5200 rpm | yes | 0.79 | 0.48 (0.57) | -25.0 dB | -20.7 dB |  |
  | lift off, 5200→2600 rpm | yes | 0.99 | 0.31 (0.43) | -20.6 dB | -25.9 dB |  |
  | chase → driver's seat | yes | 0.74 | 0.46 (0.43) | -26.3 dB | -25.6 dB |  |
  | driver's seat → chase | yes | 0.82 | 0.40 (0.49) | -25.6 dB | -24.7 dB |  |
  | brake to a stop | yes | 0.83 | 0.54 (0.83) | -24.9 dB | -27.0 dB |  |
  | shift 3→1 while stopped | one-shot, listed only | 3.84 | 0.84 (0.84) | -27.9 dB | -29.5 dB |  |
  | get out, idle heard from outside | yes | 0.12 | 0.87 (0.87) | -29.6 dB | -34.4 dB |  |
  | get back in | yes | 0.14 | 0.80 (0.83) | -34.0 dB | -29.6 dB |  |
  | pull away | yes | 0.53 | 0.82 (0.83) | -29.5 dB | -23.6 dB |  |
  | shift 1→2 | one-shot, listed only | 2.20 | 0.49 (0.62) | -23.4 dB | -24.2 dB |  |
  | mute (V) | yes | 0.88 | 1.00 (0.42) | -24.2 dB | silent | 18.6 ms to zero |
  | unmute | yes | 0.91 | 1.00 (1.00) | -48.0 dB | -24.2 dB | first 10 ms at 25 % of steady |
  | pause | yes | 0.84 | 1.00 (0.42) | -24.2 dB | silent | 18.6 ms to zero |
  | resume | yes | 0.97 | 1.00 (1.00) | -52.3 dB | -24.3 dB | first 10 ms at 20 % of steady |

48000 Hz, 1024-frame callbacks
  silent span at 18.15 s: last non-zero sample after 18.6 ms
  silent span at 20.67 s: last non-zero sample after 18.6 ms
  peak 0.357 (-8.9 dBFS), non-finite 0, stereo side/mid 0.140, L/R correlation 0.962
  | Transition | Judged | Step ratio | 10 ms envelope (steady) | RMS before | RMS after | Fade |
  | --- | --- | --- | --- | --- | --- | --- |
  | throttle to full, 2400→5200 rpm | yes | 0.61 | 0.37 (0.53) | -25.0 dB | -20.8 dB |  |
  | lift off, 5200→2600 rpm | yes | 0.77 | 0.38 (0.39) | -20.6 dB | -26.1 dB |  |
  | chase → driver's seat | yes | 0.76 | 0.53 (0.48) | -26.5 dB | -25.5 dB |  |
  | driver's seat → chase | yes | 0.94 | 0.44 (0.43) | -25.6 dB | -24.8 dB |  |
  | brake to a stop | yes | 0.92 | 0.42 (0.71) | -24.9 dB | -26.9 dB |  |
  | shift 3→1 while stopped | one-shot, listed only | 3.13 | 0.87 (0.85) | -27.9 dB | -29.5 dB |  |
  | get out, idle heard from outside | yes | 0.11 | 0.89 (0.87) | -29.4 dB | -34.6 dB |  |
  | get back in | yes | 0.11 | 0.80 (0.87) | -33.8 dB | -29.5 dB |  |
  | pull away | yes | 0.77 | 0.79 (0.80) | -29.5 dB | -23.6 dB |  |
  | shift 1→2 | one-shot, listed only | 2.01 | 0.62 (0.63) | -23.5 dB | -24.3 dB |  |
  | mute (V) | yes | 0.75 | 1.00 (0.41) | -24.2 dB | silent | 18.6 ms to zero |
  | unmute | yes | 0.87 | 1.00 (1.00) | -46.0 dB | -24.3 dB | first 10 ms at 49 % of steady |
  | pause | yes | 0.77 | 1.00 (0.44) | -24.2 dB | silent | 18.6 ms to zero |
  | resume | yes | 1.14 | 1.00 (1.00) | -49.1 dB | -24.1 dB | first 10 ms at 26 % of steady |
  detector self-test on this recording:
  caught  hard cut to zero at a camera change
  caught  0.25 step offset at a camera change
  caught  instant mute without fade
  caught  one stale block 200 ms into a mute
  caught  resume at full level
  caught  single NaN
  caught  one clipped sample
  caught  mono collapse
  caught  +12 dB jump at a camera change

48000 Hz, 256-frame callbacks
  silent span at 18.04 s: last non-zero sample after 18.6 ms
  silent span at 20.54 s: last non-zero sample after 18.6 ms
  peak 0.335 (-9.5 dBFS), non-finite 0, stereo side/mid 0.140, L/R correlation 0.962
  | Transition | Judged | Step ratio | 10 ms envelope (steady) | RMS before | RMS after | Fade |
  | --- | --- | --- | --- | --- | --- | --- |
  | throttle to full, 2400→5200 rpm | yes | 0.65 | 0.49 (0.56) | -25.0 dB | -20.9 dB |  |
  | lift off, 5200→2600 rpm | yes | 1.22 | 0.37 (0.41) | -20.7 dB | -26.0 dB |  |
  | chase → driver's seat | yes | 0.86 | 0.48 (0.50) | -26.3 dB | -25.6 dB |  |
  | driver's seat → chase | yes | 0.81 | 0.42 (0.52) | -25.6 dB | -24.7 dB |  |
  | brake to a stop | yes | 0.79 | 0.51 (0.84) | -24.9 dB | -26.9 dB |  |
  | shift 3→1 while stopped | one-shot, listed only | 3.36 | 0.80 (0.85) | -27.8 dB | -29.5 dB |  |
  | get out, idle heard from outside | yes | 0.15 | 0.86 (0.86) | -29.6 dB | -34.3 dB |  |
  | get back in | yes | 0.11 | 0.81 (0.84) | -33.7 dB | -29.7 dB |  |
  | pull away | yes | 0.58 | 0.81 (0.85) | -29.6 dB | -23.5 dB |  |
  | shift 1→2 | one-shot, listed only | 2.22 | 0.47 (0.74) | -23.4 dB | -24.3 dB |  |
  | mute (V) | yes | 0.93 | 1.00 (0.42) | -24.3 dB | silent | 18.6 ms to zero |
  | unmute | yes | 0.95 | 1.00 (1.00) | -46.6 dB | -24.3 dB | first 10 ms at 21 % of steady |
  | pause | yes | 0.76 | 1.00 (0.25) | -24.2 dB | silent | 18.6 ms to zero |
  | resume | yes | 0.93 | 1.00 (1.00) | -49.5 dB | -24.2 dB | first 10 ms at 13 % of steady |

0 failures
```

## Findings

- No defect reproduced. Output is finite, peaks at about −9 dBFS, keeps its stereo image (side/mid 0.14, correlation 0.96), and is exactly zero 18.6 ms after mute or pause at both rates and both callback sizes.
- Engine load changes, camera changes and getting in or out of the GT all stay below the steady step size around them (ratio 0.10 to 0.99).
- Gear shifts show steps 2.2 to 3.8 times the steady level. That is the gearbox sample playing, which is intended.

## Limits

- The frames are scripted, not produced by `DriveModel` or `DriveSound`. The main-thread mailbox, Unity's audio thread and real callback jitter are not exercised.
- Radio, rain, traffic, trams and the F2 mix sliders are left at their defaults. `Checks/Sound` covers several of these separately.
- The thresholds are chosen from this recording's steady signal. They catch the injected faults above but are not a perceptual model. Listening on a Windows player is still needed.

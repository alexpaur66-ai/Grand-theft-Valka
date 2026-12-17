# RailTyres: tyres across the tram rails (tasks 314–316)

A standalone, original procedural sound for the GT and the crossover rolling
over the tram rails, plus an audit of the current rail sound. Nothing in the
shared runtime, packs or checks is changed. `HOOKS.md` gives the integration
recipe.

## Audit of the current sound (main `70f454c`)

- **Detection already exists and is good.** `RailContact/RailCrossings.cs`
  finds each wheel centre crossing each rail of the mapped line
  (`Transit/Track.csv`), with a 3 cm dead band; `Sound/RailSound.cs`
  (`WheelRails`) recovers sub-frame times and `DriveSynth` plays one recorded
  78 ms synthetic tick (`DriveWaves.Rail`) per wheel and rail. Pavement seams
  and kerbs can't trigger it: it only reads the track polyline.
- **Where it can be heard.** `survey.py` → `paths.csv`: none of the eleven
  traffic paths in `Traffic/Lanes.csv` and not the drive line
  (`Smichov/Route.csv`) crosses the tram line. The closest are Radlická
  (3.29 m), Radlická to Anděl (3.68 m) and the drive line (5.25 m, row 572 of
  Track.csv). So only the player car ever crosses rails, and only off the drive
  line: turning, changing lanes or cutting across at Anděl or Radlická.
- **Only one line is mapped.** The detector uses the single centre line of
  Track.csv; branch and second-track rails are not in the data. Rail joints
  are not in any game file, so joints are not modelled here either.
- **Measured limits of the current tick** (replay below, same frames):
  - Its level depends only on sideways speed (`Strength = cross / 8 m/s`,
    clamped). At 90° it peaks at −14.5 dBFS at both 30 and 50 km/h (saturated);
    at 10° it is −24.8 dBFS at 30 km/h, 10 dB quieter than a square crossing
    at the same road speed.
  - The waveform is the same for every crossing: no change with angle, rain
    or speed beyond the gain, and the cockpit only through the shared road mix.
  - A ±5 cm wobble along a rail at 36 km/h gives 34 production contacts in
    6 s, every one a full tick (each run stays short, 0.10 s).
  - The detector itself confirms a crossing only when the wheel leaves the
    dead band and caps the recovered age at one update, so the attack shifts
    with refresh rate: at 45°, 30 km/h, 144 Hz is +4.71 ms (GT) and −2.94 ms
    (crossover) from 60 Hz; 30 Hz matches 60 Hz. This affects the current tick
    and the new layer equally.

## The new layer: `RailTyreSound.cs`

Plain C#, audio thread, no allocation after construction. It consumes the
`RailFrame` that `WheelRails` already publishes, so detection stays shared.
Per wheel and rail, one voice of at most 0.17 s:

- **Thump**: a ~105 Hz two-pole resonator, 28 ms decay, pitch scaled by the
  production wheel radius (GT 0.309 m, crossover 0.32391 m) and 6 % lower on
  the rear axle.
- **Groove ticks**: two modes (1.53 and 2.71 kHz) struck at the near edge and
  again at the far edge after `0.04 m / sideways speed` (2–30 ms), so a square
  crossing clicks and a shallow one smears. 0.04 m is a design value for the
  groove, not a measurement of the Anděl rails.
- **Scrub**: band-passed noise lasting `0.05 m / sideways speed`
  (6–90 ms), louder as the angle flattens.
- **Wet**: a 45 ms high-passed splash scaled by `Rain × RainRoadCover`; the
  ticks ring for half as long.
- **Speed and angle**: level ∝ √(road speed / 14 m/s), so it keeps rising
  past 29 km/h; the angle comes from `Strength × 8 m/s` over road speed.
- **Shallow crossings** (below 6°, as when tracking a rail or changing lanes):
  scrub only at 45 % level, at most one per wheel and rail per 1.5 s.
- **Gates**: silent below 0.5 m/s road speed; 0.12 s refractory per wheel
  and rail; a hit already played is never replayed.
- **Cabin**: an 850 Hz low-pass at 55 %, ramped over 20 ms.
- **Pause, zero volume, teleport**: pending attacks are dropped; on pause the
  output fades to exact zero in 2 ms.
- **Stereo**: left wheels pan −0.38, right +0.38, the same law as
  `DriveSynth.MixRails`. Mono output is the mean of both.
- Gain is set so a square crossing at 30 km/h peaks at the same −14.5 dBFS as
  the current tick.

## Replay results

`dotnet run -c Release --project Replay` (76 of 76 checks pass). It moves the
production `DriveModel` pose (both vehicles, via `TrySwitchVehicle`) in
straight lines across Track.csv data rows 1096 (Anděl, the only `andel=1`
row) and 149 (the Radlická spot that `unity/Checks/Sound` uses), runs the
production `WheelRails`/`RailCrossings`, and renders both the current sound
(DriveSynth with rails minus DriveSynth without) and the layer.

GT at Anděl, 48 kHz, 60 Hz (span = first to last audible sample over the
whole crossing, Hz = first-difference mean frequency estimate):

| angle | km/h | current dBFS | layer dBFS | layer span ms | layer Hz |
|---|---|---|---|---|---|
| 90° | 10 | −19.1 | −18.8 | 1531 | 1020 |
| 90° | 30 | −14.5 | −14.5 | 599 | 902 |
| 90° | 50 | −14.5 | −13.6 | 414 | 777 |
| 45° | 30 | – | −18.5 | 842 | 800 |
| 20° | 30 | – | −16.1 | 1417 | 733 |
| 10° | 10 | −29.6 | −24.1 | 7089 | 788 |
| 10° | 30 | −24.8 | −19.9 | 2451 | 708 |
| 10° | 50 | −22.6 | −17.6 | 1523 | 775 |

The crossover is within 0.4 dB of these at 90°; Radlická gives the same
figures. Every one of the 48 crossings (2 sites × 2 cars × 4 angles × 3
speeds) gives 8 contacts and 8 voices. Loudest crossing −13.4 dBFS.

Other checks: cabin −6.3 dB and 455 Hz vs 902 Hz outside; wet 2209 Hz vs
902 Hz dry; 30/60/144 Hz both cars 8 voices, layer attack within 0.02 ms of
the current tick; 44.1 and 96 kHz peak within 0.12 dB and the same span as
48 kHz; callbacks split into 1, 64, 333 or 1024 samples bit-identical;
tracking wobble 34 contacts → 8 soft voices (26 suppressed), longest run
0.08 s; centred along the track, stopped and rocking ±2 cm, and crawling
over at 1 km/h are all silent; pause exact zero from 2 ms; one hit published
three times plays once; left wheel 6.9 dB louder on the left; 0 bytes
allocated over a full crossing including detection; about 6 ms of CPU per
second of audio with all eight voices ringing (0.6 % of one core in a shared
container, not a device measurement).

`-- --wav` writes `out/before-90deg.wav`, `out/after-90deg.wav`,
`out/before-10deg.wav`, `out/after-10deg.wav` (GT, Anděl, 30 km/h; not
committed).

## Not checked

- Nothing ran in Unity and nobody has listened on a device; the levels are
  matched by peak, not by ear.
- The replay moves the pose kinematically (constant heading and speed), not
  with the driving physics, so there is no suspension or slip.
- Groove width, tick modes, thump pitch and the 6° threshold are design
  choices; no recording or measurement of the Anděl rails was used.
- The hook in `HOOKS.md` was not compiled.

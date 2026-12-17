# LookBack: watch your last bend (tasks 305–307)

An instant replay of the last 8–12 seconds of free driving, as plain C# that sits beside the production simulation. While it plays, the world is frozen and only the player car and a replay camera move. On exit the live car comes back exactly as it was. Nothing is written to disk and nothing records in the background outside driving.

Base: main `70f454c`. Only this folder is new. No shared runtime, pack, scene or asset changed.

## What is here

| File | What it does |
|---|---|
| [LookBack.cs](LookBack.cs) | `LookBackTape` (the rolling record), `LookBackPlayer` (seek, loop, ½× and ¼×, pause, exit), `LookBackCamera` (chase and trackside views as pure functions of the tape) and `LookBackWorld` (what to show of the live world during playback). Namespace `PragueDrive.LookBack`. |
| [Replay/](Replay/Program.cs) | Offline check. Compiles the production `DriveModel`, `RidePresentation`, `DriveRecorder`, `ShowerField`, `DistrictGround` and RideInterpolation's traced copy, then drives the real gold line and a flat test ground. |
| [HOOKS.md](HOOKS.md) | Integration recipe for `PragueGame`, not applied. |

## Why not DriveRecorder as it is

`DriveRecorder` keeps the body, one steer value and one wheel angle. A replay of the car view needs what `RidePresentation.Pose` draws: four hub heights, four roll angles, both front steer angles and which body it is. `LookBackTape` follows the same design as `DriveRecorder` (preallocated ring sized for the window at 144 Hz with 25 % margin, thinning of faster input, segments that are never blended, rejection of non-finite input) and stores the full `RidePose` plus rain, road wetness, signed speed and the contact flag per frame. The check runs `DriveRecorder` on the same frames: its body position stays within 0.03–0.14 mm of the per-tick truth, the tape within 0.02–0.14 mm.

## How it records

- The hook records `RidePresentation.Pose` once per rendered driving frame, after `Presentation.Advance`. The replay therefore shows what the player saw, with the production one-tick interpolation.
- Wheel roll is unwrapped with the signed ground speed, the way `DriveRecorder` does it with `WheelRate`. A wheel turning more than half a revolution between frames still turns forwards.
- A new segment starts at a respawn, recovery, teleport or body change. The hook marks those. The tape also cuts by itself when the body flag changes, a frame gap exceeds 0.5 s, or the car moves further than `RidePresentation`'s own guard allows (60 m/s plus 0.3 m). Playback holds the last pose before a cut and raises `Cut` so the camera does not sweep across the map.
- A contact is not a cut. The impact frames play back as they were drawn.

## How it plays

- `TryEnter(driving, livePose)` refuses on foot, on the tram, in the map, photo mode or menus, with less than 2 s of tape, or when already playing.
- The clip is the last 10 s by default (8–12 s allowed). `Step(realSeconds)` uses unscaled time, so ½× and ¼× slow the playhead, not the world. `Seek`, `Loop`, `Paused`, `NextRate` and `Exit` do what they say. Without loop, playback holds on the last frame.
- Everything shown is a pure function of the playhead, so a seek, a loop or a different display rate gives the same picture at the same clip time.
- `LiveSeconds(dt)` returns 0 while playing and on the first frame after exit, so the frozen interval never reaches the simulation as a catch-up step.
- If the hook records while playing, the tape version changes and playback ends with `TapeChanged`. `Exit(interrupted: true)` is for a focus loss or an event that must take over.

## Not presenting the present as the past

Nothing that moves around the player car was recorded. `LookBackWorld` says what the hook does with it during playback:

- Traffic, trams, walkers, residents and birds are hidden. Showing them frozen would put today's traffic into a bend driven ten seconds ago.
- Parked cars and static props stay, because they were there for the whole clip.
- Skid strips laid during the clip would appear ahead of the car. `GtSkids` keeps a birth time per vertex, so strips born after the clip start can be hidden for the playback.
- The glass rain, spray and wet road use the recorded `Rain` and `Wetness`, not the current weather.
- A small label shows `SecondsAgo`, for example “Replay −6.2 s”.

## Results

Run from the repository root with .NET 8:

```sh
dotnet run -c Release --project unity/Tools/Replay/LookBack/Replay
```

All 27,776 checks pass. Output on this container:

```
Gold line from Anděl, 48.6 km/h cap, rain from 38 s; 12 s tape at 144 Hz design rate; replay of the last 10 s against per-tick truth
  rate        | slots / clip frames | at frames: pos / ang / spin | between frames: pos / hub / ang / spin | DriveRecorder body pos | rain start→end | trackside
       30 Hz |  1350 of  300 |  0.00 mm 0.000°  0.00° |   0.11 mm  0.39 mm 0.003°  0.00° |   0.11 mm | 0.00→1.00 | (-187.3, -206.8)
    59.94 Hz |  2163 of  600 |  0.00 mm 0.000°  0.00° |   0.03 mm  0.16 mm 0.001°  0.00° |   0.04 mm | 0.00→1.00 | (-187.3, -207.0)
       60 Hz |  2163 of  600 |  0.00 mm 0.000°  0.00° |   0.04 mm  0.17 mm 0.001°  0.00° |   0.04 mm | 0.00→1.00 | (-187.3, -206.8)
      144 Hz |  2163 of 1440 |  0.00 mm 0.000°  0.00° |   0.02 mm  0.06 mm 0.001°  0.00° |   0.04 mm | 0.00→1.00 | (-187.3, -207.1)
      240 Hz |  2163 of 2400 |  0.02 mm 0.001°  0.00° |   0.02 mm  0.05 mm 0.001°  0.00° |   0.03 mm | 0.00→1.00 | (-187.3, -207.1)
  4–44 ms rnd |  1828 of  431 |  0.02 mm 0.000°  0.00° |   0.14 mm  0.46 mm 0.004°  0.01° |   0.14 mm | 0.00→1.00 | (-187.3, -206.8)
Straight at 84 km/h drawn at 20 Hz: wheel roll more than 30° off truth in 0 of 2000 replay samples (worst 0.3°); short-way lerp 1063 of 2000
Freeze: 30 s of replay at 60 Hz (seek, ½×, ¼×, pause, loop off), 20 s of driving afterwards identical to a drive without replay: True; chase camera largest step 22.4 cm/frame, 2 cuts
Rate independence: 30/59.94/144/240 Hz playback vs seek, worst 0.000 mm; 8 loop wraps; ¼× wraps after 40.00 s for a 10.00 s clip
Events: 29 impact frames, segments crash 0 → respawn 1 → swap 2 → unmarked teleport 3
  replayed 12 s at 240 Hz: 3 camera cuts, 0 frames blended across a cut, GT 1231 / crossover 657 frames, impact shown on 116
Cost: tape 2163 slots, 304 KiB allocated once; 3 million record/step/camera/sample calls allocated 0 B; record 88 ns, playback step + chase camera 452 ns on this container
```

- **At frames** compares the replay with the pose the view drew at that frame. It is exact up to 144 Hz. At 240 Hz and with frames shorter than 1/180 s the tape thins by design, which leaves 0.02 mm.
- **Between frames** compares random replay instants with RideInterpolation's per-tick trace, one tick behind the wall clock, which is what the view would have drawn then. Hub heights are the four wheel centres.
- **Wheel roll.** At 84 km/h drawn at 20 Hz a wheel turns about 210° per frame. `RidePose.Lerp`'s short way turns it backwards in 1,063 of 2,000 samples; the unwrapped tape never strays more than 0.3°. The GT needs about 29 m/s at 30 Hz before this matters, so it only affects very low frame rates. A wheel locked by the handbrake departs from the speed prediction; below about 25 Hz its replayed roll can then be off by whole half-turns.
- **Freeze.** The same seeded drive with and without a 30 s replay (seek, ½×, ¼×, pause, loop off) ends bit-identical after 20 more seconds of driving. The car fingerprint (pose, wheels, speed, rpm, gear, impact, bump, wetness, presentation fraction) is unchanged during playback, and exit returns the pose that was on screen.
- **Events.** On flat test ground: a crash into a wall (no cut, impact shown), a respawn 140 m away with the hook's cut, a stopped change to the crossover (cut by the body flag alone) and a teleport the hook forgot to mark (cut by the travel guard). Played back at 240 Hz, no frame blends across a cut and both bodies appear.
- **Interruptions.** Recording during playback ends it with `TapeChanged`. Entry on foot or in a menu, with an empty tape and twice in a row is refused. Non-finite input, negative and infinite steps change nothing.
- **Trackside camera.** On the gold-line clip it found a point beside the clip's mid point clear of every `DistrictGround` obstacle by 0.6 m and on the district ground. It does not test sight lines or trees.
- **Timings** come from a shared container. They show relative cost, not device speed.

## Not verified

- Nothing ran in Unity. The hook in [HOOKS.md](HOOKS.md) is untested, and hiding traffic, walkers and new skid strips needs code in their views.
- The replay shows the car and camera only. Engine sound, radio, tyre noise and the HUD during playback are left to the integrator; a quiet ambience bed is the simple choice.
- Doors, wipers, lights, indicators and the steering-wheel rim are not on the tape. Their live state stays frozen while the clip plays.
- The chase camera does not avoid walls. The trackside point can be behind a tree or a fence that is not an obstacle box.
- The DriveRecorder comparison uses the GT's `WheelRadius` and the body position only.

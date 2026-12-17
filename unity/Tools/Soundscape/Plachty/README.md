# Plachty street acoustics (tasks 494–496)

An original, restrained street-acoustics layer for the 652 m Anděl return (Na Bělidle → Staropramenná → Vrázova → Svornosti → Jindřicha Plachty → Nádražní). In the narrow residential blocks the player's motor, shoes and the passing-traffic street send come back from the nearer walls on each side, with the delay of the real wall distance and from the wall's side. At the broad Svornosti / Jindřicha Plachty corner the walls are far away, so that slap almost disappears and a quiet, slow city bed takes over. No recordings, music or downloaded audio. All levels, filters and fades are my own design values.

Clips (A = layer off, B = layer on, the same inputs and one common gain, 64 kbit/s MP3):

- [car-narrow-AB.mp3](clips/car-narrow-AB.mp3): car at 8 m/s, outside view, Na Bělidle station 30 m.
- [car-corner-AB.mp3](clips/car-corner-AB.mp3): the same at the corner, station 330 m.
- [passing-car-narrow-AB.mp3](clips/passing-car-narrow-AB.mp3): player parked, one car passing, station 30 m.

## How it works

1. `geometry.py` (offline) reads the route centreline from #324 `9d8869c` (`AndelReturn/contract.json`, contract v1) and 139 OSM building outlines within 60 m from #333 `b0830f5` (`ReturnHouses/osm-buildings.json`), both through `git show` with their SHA-256 in the output header. Every 4 m it measures the distance to the first wall straight left and straight right (cap 40 m) and the share of 32 horizontal rays that travel 30 m without a wall. It writes `stations.csv` and the generated `PlachtyTable.g.cs` (165 stations).
2. `PlachtyPlaces.At` runs on the game thread: a linear scan for the nearest station (no raycasts, no allocation). The layer is full within 6 m of the centreline, gone beyond 14 m, and fades over the first and last 16 m so both joins keep today's sound. Indoor and tram riding block it. It turns the two walls into the listener's ears.
3. `PlachtyEcho` runs on the audio thread inside `DriveSynth`: a mono send (motor and shoes before their faders, plus the existing passing-car street send) through 130 Hz high-pass and 2.6 kHz low-pass into one delay line; one fractional tap per wall at 2·distance / 343 m/s, level `0.30·min(1, 3/(d+1.5))·(1−0.55·openness)`, panned with cross-feed so mono keeps both. Delays and levels glide over 0.25 s. A closed cabin removes 62 %. The city bed is filtered deterministic noise with a 14 s swell, scaled by openness and daylight.

Measured from the table (2-D, every outline treated as a full-height wall):

| Leg | Median nearest wall | Mean openness |
| --- | ---: | ---: |
| Na Bělidle | 6.6 m | 0.156 |
| Staropramenná | 6.3 m | 0.214 |
| Vrázova | 7.2 m | 0.203 |
| Svornosti | 8.3 m | 0.279 |
| Jindřicha Plachty | 6.5 m | 0.293 |
| Nádražní (to the stub) | 7.8 m | 0.536 |

Stations 324–336 (the corner) have no wall within 40 m on at least one side.

## Run

```sh
python3 -I unity/Tools/Soundscape/Plachty/geometry.py --check        # needs the pinned commits fetched
python3 -I -B -m unittest discover -s unity/Tools/Soundscape/Plachty -p 'test_*.py'
# On a scratch copy only:
python3 -I unity/Tools/Soundscape/Plachty/install.py                 # dry run
python3 -I unity/Tools/Soundscape/Plachty/install.py --apply
python3 unity/Tools/metadata.py --write                              # .meta for the two new files
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Tools/Soundscape/Plachty/Check -- /tmp/plachty-out
```

Expected: the dry run reports `9 anchored edits, 6 projects, 2 files`; a second `--apply` and CRLF files are refused; `Checks/Sound` prints the same lines as before (timings aside); the Plachty check ends with `ALL PASS`.

## Integration (`install.py`, not applied)

- Copies `PlachtyStreet.cs` and `PlachtyTable.g.cs` to `Assets/PragueDrive/Sound/`.
- `DriveSynth.cs`: `DriveFrame.Plachty`; the `PlachtyEcho` field and constructor; blocked while riding a tram; `Follow` beside the garage `Follow` (cleared on scene change and on a silent gate); the motor/shoe sends are filled when the layer is active (`reflect || plachty.Active`); the passing-car street send is copied before the existing street echo; `plachty.Mix` beside the garage reflection, before the detail block.
- `DriveSound.cs`: one line before the tram cabin lookup: `frame.Plachty = PlachtyPlaces.At(at.x, at.z, right.x, right.z, indoor || riding, daylight);`
- Adds the two files next to `GarageReflection.cs` in the six projects that compile `DriveSynth.cs`.

No shared DSP is changed: with the layer absent the existing mix is untouched (see Checks).

## Checks (scratch copy of main `6f03d24` with the installer applied; full output in [check-output.txt](check-output.txt))

- `unity/Checks/Sound`: exit 0, same 14 PASS lines and identical output to main apart from timing lines. `MixTransitions` and `PassBy` build with 0 warnings and 0 errors.
- Plachty check, 19 PASS:
  - Car outside view at 8 m/s: dry mix −21.0 dBFS; the layer adds −42.8 dBFS in the narrow block (21.7 dB under the dry mix) and −56.5 dBFS at the corner.
  - 3 m left of the centreline the echo's left/right energy ratio is 4.61.
  - Closed cabin: −51.7 dBFS added, 8.9 dB less than outside.
  - Passing car beside a parked player: −49.3 dBFS added.
  - Pause: silent after the fade (last 0.25 s RMS exactly 0). Off the route (Anděl), NaN position, indoor/riding: layer absent. Joins: 0.000 at the Na Bělidle end, 0.020 at the Nádražní end.
  - Sample rates 22.05/44.1/48/96/192 kHz: added level −42.7 to −42.9 dBFS; mix peak −9.6 to −10.0 dBFS.
  - 0 B allocated over 2,000 callbacks with the layer active.
  - Cost: 100 s of audio rendered in 371 ms without and 505 ms with the layer in the committed run (+36 %); an earlier run gave 578 vs 663 ms (+15 %). Noisy shared container, not a profile.
- Python: 4 tests (table current, table shape, installer dry run/apply/second run, CRLF refusal). `metadata.py` adds 0 GUIDs in the repository (2 on install).

## Not done or not verified

- **Sheltered footstep on foot was not exercised.** The shoe send is wired, but the check has no scripted footsteps; the on-foot level is untested.
- The passing-car reflection uses the existing mono street send, so the reflection's direction comes from the wall, not from the car (L/R energy 0.98 for that case). A tram is not in that send.
- Morning city life follows the game's `daylight` value; there is no morning preset on main (#331 is open).
- 2-D geometry: no building heights, gaps between houses only where OSM outlines leave them, no courtyard openings. Jindřicha Plachty around station 450 has no mapped wall within 40 m.
- `DriveSound.cs` needs UnityEngine and was not compiled. Unity editor or player: not run. Nobody listened to the clips on a speaker.
- The route table is tied to #324 `9d8869c`; if the route changes, rerun `geometry.py`.

Sources: route geometry from #324 (OpenStreetMap, ODbL 1.0); building outlines from OpenStreetMap via #333, © OpenStreetMap contributors, ODbL 1.0.

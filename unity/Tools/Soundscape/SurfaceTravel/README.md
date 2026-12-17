# SurfaceTravel (tasks 425–427)

A per-wheel rolling layer for the player car, driven by the material under each wheel. It is original procedural sound: no recordings, no third-party code.

## What was there

`DriveSynth.Side.Roll` already mixes tyre contact noise, tread hiss, a gravel rattle and two looped joint tracks (`StoneL/R` for cobbles, `TileL/R` for paving). Those joints use one shared distance counter and one blend of materials averaged over the four wheels (`DriveModel.SurfaceWeight`), smoothed over 82 ms. So a car with its right wheels on the footway and its left wheels on asphalt plays slab joints equally in both ears, and the front and rear axles cross a seam at the same moment. `RailTyreSound` plays tyre-over-rail clicks from `WheelRails`; `RainSound` plays spray and the wet road.

## What this adds

`SurfaceTravel.cs`, one voice per wheel, in DriveModel order (front left, front right, rear left, rear right):

- **Cobbles**: a soft thump and a short stone tick at each sett edge, every 0.11 m ±20%.
- **Footway paving**: a duller slab joint every 0.50 m.
- **Asphalt**: sparse repair seams and cracks, on average one every 7 m.
- **Rough verge (grass)**: irregular low thumps every 0.22–0.65 m. Gravel keeps the existing rattle; this layer adds nothing on gravel.

All spacings and levels are design values, not measurements of Prague streets.

- **Seams**: each wheel's material weights move toward the new material by the distance that wheel rolls (0.22 m, about a contact patch). The crossfade happens over distance, not time, so the rear axle reaches a seam after the front axle, and nothing changes while the car stands still.
- **Rails**: after a rail contact on a wheel (from the existing `RailFrame`), that wheel skips its own joint events for 0.16 s. The rail click stays the only impact.
- **At rest**: no event starts below 0.25 m/s. The resonators decay to exact zero, and the layer then adds nothing.
- **Wet road**: the stone tick is softened (a low-pass blend). Spray stays with `RainSound`.
- **Cabin**: the body passes the thump and blocks most of the tick (900 Hz low-pass, 80% blend), at −30% level. The crossover's sealed cabin takes another −28%.
- **Old joint loops**: off while per-wheel contact arrives (`SurfaceTravel.Legacy` = 0). Frames without contact, such as the existing synthetic checks and the debug overrides in `DriveSound`, keep the old loops.

## Run

The check builds against an installed scratch copy and needs the .NET 8 SDK:

```sh
mkdir -p /tmp/scratch && git archive HEAD unity | tar -x -C /tmp/scratch
python3 unity/Tools/Soundscape/SurfaceTravel/install.py --root /tmp/scratch --apply
dotnet run -c Release --project unity/Tools/Soundscape/SurfaceTravel/Check/SurfaceCheck.csproj -p:Root=/tmp/scratch/unity -- /tmp/wav
python3 -I -B -m unittest discover -s unity/Tools/Soundscape/SurfaceTravel -p 'test_*.py'
```

`check-output.txt` and `results.json` come from the run on `73f4963`. The clips are the WAVs from that run, encoded to MP3 at 96 kbps with `ffmpeg -af loudnorm=I=-23:TP=-3`. They measure −23.7 to −25.0 LUFS (ffmpeg `ebur128`), so they are within 1.3 LU of each other, not exactly matched.

## Measured (offline, at main `73f4963`, installer applied to a scratch copy)

**Real ground (`Ground.bytes`, 2 m grid):**
- Areas: asphalt 116,120 m², footway 164,172 m², grass 1,277,336 m², gravel 1,696 m², cobbles only 676 m².
- The cobbles are near Anděl (x −96…−2, z −8…+4) and one patch at about (−22, −408).
- No cobbles lie within 8 m of any traffic lane, and all eleven lanes are 100% asphalt under the wheels at 30 km/h.
- So on today's map the audible gains are at kerbs, footways and verges. The cobble voice only matters once cobbled streets are baked.

**Routes through the real mixer** (cockpit view, 10 s, real drive model and ground; an autopilot follows `Lanes.csv`, offset to the right where stated):

| Route | Car | Wheels on | Layer | Full mix | Mix peak |
| --- | --- | --- | ---: | ---: | ---: |
| Ostrovského, lane line, 35 km/h | crossover | 100% asphalt | −57.6 dBFS | −28.9 dBFS | −15.0 dBFS |
| Na Konvářce, +1.2 m, 20 km/h | GT | 39% footway, 6 wheel seams | −47.8 | −23.3 | −8.2 |
| Dobříšská south, +2.8 m, 15 km/h | crossover | 42% footway, 31% grass, 6 seams | −52.2 | −29.5 | −14.3 |
| Křížová downhill, lane line, 30 km/h | GT | 100% asphalt | −55.9 | −22.4 | −7.3 |

Clips of these four routes are in `clips/` (4 × 120,717 bytes).

**Scenario checks:**
- **Parked**: the layer's peak over the last 2 s after stopping is exactly 0. A material change while stopped adds nothing.
- **Rails**: the Radlická crossing from `Checks/Sound/Rails.cs`, with the contact forced to cobbles, gives 8 rail contacts and 91 joints skipped. No frame had a joint and a rail contact together.
- **Reverse, crawl and speed**: on cobbles the joint rate follows travelled distance: 72.5/s reversing at 2 m/s (expected 73), 36.75/s at 1 m/s (36), 504.5/s at 50 km/h (505).
- **Steep descent**: on Křížová downhill, coasting with light braking over 87 m, the mix peaks at −6.1 dBFS.
- **Wet and cabin**: both soften the tick. The high-frequency share falls to 0.75× (wet) and 0.75× (cabin) of dry outside. The cabin is −3.4 dB.
- **Mix balance**: on cobbles at 30 km/h the layer sits 11.9 dB under the full mix outside and 14.4 dB under it in the cabin.
- **Sample rates**: 22.05, 44.1 and 96 kHz are within 0.18 dB of 48 kHz.
- **Headroom**: the layer alone peaks at −16.0 dBFS at 72 km/h on any surface.
- **Allocation**: 0 B over 10 s of `Prepare` + `Mix`.
- **Pause**: silent after 5 ms.

**Cost:**
- About 77–176 ns per sample for the layer, against 157–512 ns for the whole DriveSynth, across runs in this shared container (Release build, not a target device).
- `Checks/Sound` timed its 17 s drive at 484 ms before and 774 ms after.
- This is the largest open cost; see below.

**Existing checks on the installed scratch copy:**
- `unity/Checks/Sound` exits 0. The only output changes are the 17 s drive (−21.3 → −21.2 dBFS RMS, −4.5 → −4.2 dBFS peak) and its timing.
- `unity/Checks/Driving` passes 22/22.
- `metadata.py` adds 0 GUIDs (this folder is outside Assets).

## Integration (`install.py`, not applied)

There are 9 anchored edits in 3 files, and the script copies `SurfaceTravel.cs` to `unity/Assets/PragueDrive/Sound/`. Each anchor must match exactly once in LF files, or nothing is written. The default is a dry run, and a second run is refused.

- `DriveRide.cs`: `WheelSurface(int)` exposes the existing per-wheel `materials`.
- `DriveSynth.cs`:
  - a `Travel` field on `DriveFrame`, filled in `FromCar`;
  - a `travel` field and its constructor;
  - a `Prepare` call after `railTyres.Prepare`;
  - a `Mix` call after `railTyres.Mix`;
  - the old joint term weighted by `s.travel.Legacy`.
- `Checks/Sound/Sound.csproj`: compiles the new file.

Then run `python3 unity/Tools/metadata.py` for the new `.meta`.

## Tool research

I looked at [pyloudnorm](https://github.com/csteinmetz1/pyloudnorm), an ITU-R BS.1770 loudness meter for Python. It would let these checks level-match clips in a unit test rather than through ffmpeg.

- **Licence:** MIT (`LICENSE` on its master branch, read 2026-12-17).
- **Latest release:** PyPI 0.2.0, uploaded 2026-01-04.
- **Dependencies:** `scipy>=1.0.1` and `numpy>=1.14.2` (PyPI metadata).
- **Not checked:** the GitHub API for repositories outside this project is blocked in this session, so stars, open issues and security advisories are unknown.
- **Not installed and not used.** The clip loudness here comes from ffmpeg's `loudnorm` and `ebur128` filters, which are already in the container.

## Not done / still needed

- **Unity not run.** No editor or player build, and nobody has listened on a device.
- **Radio not tested.** It plays through its own `AudioSource` (`CarRadio`), not DriveSynth, so this check does not mix it. Masking against the radio is unmeasured.
- **Cost:** the per-sample material blend for 4 wheels costs roughly a third of the synth in these runs. Moving the blend to the existing 800 Hz control rate is the obvious next step.
- **Cobbles:** only 676 m² are baked. The cobble voice is tested on forced contact (Radlická rails) and synthetic runs, not on a real cobbled route.
- **Design values:** sett pitch, slab pitch, crack spacing, verge spacing, levels and filter corners are not measured from Prague streets.
- **Saloon:** model 5 from #280 is not covered; it needs nothing here beyond `WheelSurface`.

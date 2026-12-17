# Tram passengers in motion (tasks 443–445)

Four of the nine seated riders baked into the tram are taken out of the static `Driver and passengers` batch and given restrained, deterministic motion: a slow glance every few seconds, a turn towards the door while it is open, breathing, a small lean against braking, pulling away and curves, and a hand lifting off the knee when the coach pulls hard. Nothing here is installed. Unity was not run and nothing was rendered.

## Run

From the repository root, with Python 3 and NumPy:

```sh
python3 -I unity/Tools/TramRide/PassengerLife/passenger_life.py          # writes riders.json, seats.csv
python3 -I unity/Tools/TramRide/PassengerLife/passenger_life.py --check  # fails if stale
python3 -I -B -m unittest discover -s unity/Tools/TramRide/PassengerLife -p 'test_*.py'
cd unity/Tools/TramRide/PassengerLife/Check && dotnet run -c Release -- ../seats.csv ../check-output.txt
python3 -I unity/Tools/TramRide/PassengerLife/install.py                 # dry run; --apply to write
```

## Files

| File | What it is |
| --- | --- |
| `PassengerMotion.cs` | Pure, allocation-free pose function: seat seed + coach state → gaze yaw/pitch, lean roll/pitch, breath, hand lift. Also `Sway`, the acceleration filter to run on the tram's 120 Hz tick. |
| `passenger_life.py` | Reads `src/tram.js`, `TramVisit.cs`, `Tram.bytes` and the motion limits; picks the riders; checks seats, pick, head clearance and door sightlines; writes `riders.json` and `seats.csv`. |
| `bake_hook.py` | `exclude_riders(batch)` for `Tram/bake.py`: drops triangles inside a rider box unless they have a seat colour. |
| `install.py` | Anchored installer (see below). |
| `PassengerPresenter.cs` | Uncompiled sketch of the Unity side. Not installed. |
| `Check/` | .NET 8 check of `PassengerMotion.cs`; output in `check-output.txt`. |

## Which riders

The two riders nearest each window seat camera (`TramVisit.Views`), so they are the ones a seated player sees most:

| Rider | tram.js style | Side | Seat z | Coat |
| --- | ---: | --- | ---: | --- |
| 0 | 6 | left | −4.208 | 85563f |
| 1 | 3 | right | −3.414 | 9c4844 |
| 2 | 2 | right | 2.938 | 52565f |
| 3 | 1 | left | 4.526 | 876037 |

The other five seated riders, the standing rider and the driver stay baked.

## Measured (`riders.json`, from committed files)

- **Seats:** `carriage()` in `src/tram.js` gives 22 seats (13 left, 9 right where the doors leave room), 9 occupied by baked riders, 13 free. The moving riders stay in their own seats, so 13 stay free. I could not find the source of "twelve accessible seats" in the repository; this count is from the seat loop.
- **Pick:** 3,900 of 15,678 triangles of the batch, 902–1,130 per rider. Each rider's whole coat colour (120 triangles each) falls inside its pick, picks do not overlap, and 0 seat-colour triangles are removed. `bake_hook.py` gives the same 3,900 on the committed pack.
- **Head clearance at the limits** (head as a 0.115 m sphere, design value): ≥0.202 m to the hanging grab handles, ≥0.312 m to the longitudinal rail; the head stays ≥0.673 m from the coach centre line (0.719 m at rest).
- **Door sightlines:** from each of the three seat eyes to a 5 × 7 grid across each door opening, counting rays that pass within 0.115 m of one of these four heads at any pose corner. To the nearest door of each eye: 0 blocked before and after. To farther doors the worst pose blocks more: right window → door −5.4: 26 → 30 of 35; → door 0: 11 → 15; left window → door 5.4: 3 → 25; aisle → door −5.4: 5 → 5. These long rays run along the line of seated heads; only the four moving heads are counted, not seats, poles or other riders.

## Motion (`check-output.txt`, all pass)

Limits (design values): gaze yaw ±25°, pitch 0 to −10°, lean roll ±4°, lean pitch ±2.9°, breath ±1.2 % chest scale, hand lift ≤ 0.05 m, 1.2 s head turns, 0.35 s sway lag.

- 200,000 random coach states, including out-of-range inputs, stay within every limit.
- 1,084 frame times shared by 30, 60 and 144 Hz give bit-identical poses.
- Over a 45 s stop-to-stop run on the 120 Hz tick: head yaw ≤ 0.73 rad/s, pitch ≤ 0.18 rad/s, lean roll ≤ 0.069 rad/s with stepped acceleration.
- Pause (held clock) gives one pose for 1,000 frames; a fresh service from clock zero and a backwards pass repeat all 5,400 poses; 5,000 random F9 seeks from recorded ticks match live.
- Doors open: every rider's gaze moves 60 % of the way to its door.
- 0 B allocated over 1,000,000 evaluations; about 0.08 µs per rider per frame here (shared CPU, indicative).

The run profile in the check is a design profile (1.2 m/s² away, 9 m/s, one curve, 1.3 m/s² braking), not the `Track.csv` timetable.

## Integration (`install.py`, not applied)

1. `unity/Tools/Tram/bake.py`: after `add('Driver and passengers', smoothness=.21)` (must match once), call `exclude_riders(result[-1])`. `Tram.bytes` then needs a rebake (node, vite and Chromium; not run here).
2. Copy `PassengerMotion.cs` to `unity/Assets/PragueDrive/Transit/`, then `python3 unity/Tools/metadata.py --write`.

A second run and CRLF files are refused; a dry run writes nothing. Tested on a scratch copy by the unit tests.

Then, in the game (not written here): each StreetTram, on its 120 Hz tick, keeps `Sway`-filtered forward and lateral acceleration and passes them with its service clock, speed and `Doors` as `PassengerMotion.Coach`; F9 records the same three floats per tick. Four seated residents from the existing wardrobe (`Crowd/Residents.bytes`, same style numbers as the riders they replace, seated pose as for bench sitters) sit under `StreetTram.Saloon` at the seats above; `PassengerPresenter.cs` shows the joint mapping. Both services use the same coach, so the same four seats and seeds apply to the outbound and return trams.

## Not done or not verified

- No Unity run, no rebake of `Tram.bytes`, presenter not compiled, no views rendered.
- The seated resident pose from the crowd rig was not fitted to these seats; the head sphere and hip pivot are design values, not measured from `Residents.bytes`.
- Batch cost in Unity: four extra skinned figures per coach were not measured.
- Collisions: the figures are visual only and add no walking or vehicle contacts; this follows from the design, not a test.
- The far-door sightline increase above may need tighter roll limits for riders 0 and 3 if those views matter.

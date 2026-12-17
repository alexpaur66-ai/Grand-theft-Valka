# Street feel (tasks 170–172)

Offline .NET 8 check of how the Vltava GT rides on the baked Smíchov streets and over kerbs. It drives the real `DriveModel` on `Ground.bytes` with its 12,913 static obstacles. A copy of the model with one change to the ride code serves as the prototype. Nothing outside this folder changes.

```sh
dotnet run -c Release --project unity/Checks/StreetFeel            # full run, about 15 s
dotnet run -c Release --project unity/Checks/StreetFeel -- --wet   # with the F3 rain ramp
dotnet run -c Release --project unity/Checks/StreetFeel -- --quick # 60 Hz only
dotnet run -c Release --project unity/Checks/StreetFeel -- --sweep # bump-rubber tuning table
python3 unity/Checks/StreetFeel/make_prototype.py --check          # prototype copy is current
```

## What it measures

- **Route.** The gold line from `Route.csv` in both directions. Each direction runs at a 13.5 m/s cap, like `Checks/Route`, and at a 15 km/h manoeuvre pace, at 30, 60, 120 and 144 Hz. The driver is the same pure-pursuit steering and pedal law as `Checks/Route`, with the same bias around parked cars. It uses static obstacles only. Traffic, tram and residents are left out. Poses are resampled on a 1/60 s clock. A *jolt* is a local peak with a score of at least 0.25. A score of 1 means 3 m/s² vertical, 20°/s of pitch or roll, or 400°/s² of yaw acceleration.
- **Ground.** The baked ground is sampled every 1 cm along five wheel lines (0, ±0.77 m and ±1.5 m from the gold line) to find sudden steps. Every 2 m it also steps sideways from the line, up to 12 m on each side, to find the first kerb lip and its height. Lips are matched against signals and crossings in `Tools/JunctionEvidence/signals-and-crossings.csv` (OSM, ODbL) and against the tram track in `Track.csv`.
- **Kerbs.** A synthetic lane with a single asphalt-to-pavement lip, 4 to 24 cm high. It is met at 90°, 45° and 20°, at 5, 15 and 30 km/h, going up and going down. The driver holds the target speed with the pedals and keeps the wheel straight. The check records peak vertical acceleration of the body corner above each wheel, pitch and roll rate, speed loss, wheel intrusion past the 5.8 cm rigid stop, and any wheel left floating more than 2 m past the lip.

## Findings (dry, `9963d0f`)

1. **The 3.2 km gold line is smooth.** All 32 drives arrive with no impacts and a maximum offset of 0.90 m. No step of 2 cm or more lies on any of the five wheel lines. At 30, 60 and 120 Hz the worst body vertical acceleration is 3.9 m/s². That peak is at 30 Hz on the return; at 60 and 120 Hz it is 2.8 m/s². The ranking excludes 144 Hz samples before grouping peaks within five metres, leaving six runs per direction. The top ten score between 0.7 and 1.3 at grade changes on Pod Děvínem and Na Konvářce. The strongest are on the descent at return stations 805.2 and 796.5 m, with a vertical acceleration of −3.9 m/s² at 33 and 31 km/h. Both appear at some strength in all six runs. There is no ground step at either point. Yaw acceleration doubles at 30 Hz (133–155°/s² against 66–81°/s² at 60 Hz). This is a property of the 30 Hz pedal and steering samples, not of the road.
2. **Display rates that do not divide 240 judder.** `DriveModel` advances in whole 240 Hz ticks, and `GtView` draws the latest tick without interpolation. At 75, 90, 144 and 165 Hz a frame holds a varying number of ticks. On the frame clock the outbound drive then shows peaks of 11.3 to 19.0 m/s² and 74 to 140 jolts. Stamped with tick time, the same poses peak at 2.3 to 2.4 m/s² with no jolts. At 60 and 120 Hz the two clocks agree. The motion is smooth, so the judder comes from presentation. This probably matters more on a 144 Hz display than any road feature. The fix belongs in shared runtime code (interpolate the drawn pose by the leftover tick fraction), so it is not attempted here.
3. **Every baked kerb is the same height.** Beside the gold line the check found 2,849 lips, all between 12 and 16 cm and mostly 15.2–15.3 cm (asphalt → sidewalk, about 3.1 m from the line). Four lie under a static obstacle. None is near a mapped signal, crossing or the tram track. The ground has no lowered kerbs or driveway drops, so every kerb a player mounts gives the worst case.
4. **Mounting a kerb is a one-tick snap.** Going up square at 15 km/h, the peak corner acceleration is 14–21 m/s² for 4–8 cm lips. It jumps to 73 m/s² at 10 cm, 136 at 14 cm and 166 at the baked 15 cm. The cause is the rigid 5.8 cm stop in `DriveRide.UpdateRide`: once a wheel's contact rises more than 5.8 cm above its body corner, `heave` is set to the limit in that tick. The whole body jumps, not just that corner. Above 20 cm, `TyreSupport` stops rounding the lip, and the peak reaches 571–704 m/s² (21 and 24 cm). No baked kerb is that high today. Going down is mild: 18 m/s² or less at 15 km/h. At 30 km/h, lips of 18 cm and more reach 52–72 m/s² (body m/s² in the matrix output). Speed loss going up is at most 1.1 km/h.
5. **Frame dependence of the kerb snap.** On the same 15 cm kerb, the production peak varies by up to 128 m/s² between 30, 60, 120 and 144 Hz. The square 30 km/h case gives 155, 283, 225 and 157 m/s².

## Prototype (task 172)

`Prototype/StreetFeelModel.g.cs` is generated by `make_prototype.py` from the three production files, so it cannot drift silently (`--check`). It changes only the bump stop. A progressive rubber at each corner (800 s⁻² · squeeze + 20,000 m⁻¹s⁻² · squeeze², with 40 s⁻¹ damping on closing speed) lifts that corner through heave, pitch and roll. The rigid stop remains 3.5 cm deeper.

| Lips ≤ 15 cm, all angles, speeds, up and down | production | prototype |
|---|---|---|
| peak corner vertical, m/s² | 224.6 | 155.0 |
| peak body vertical, m/s² | 220.7 | 128.1 |
| baked 15 cm kerb, square, 15 km/h, corner vertical | 166 | 71 |
| peak pitch rate, °/s | 23.4 | 40.5 |
| peak roll rate, °/s | 19.6 | 36.4 |
| wheel intrusion past 5.8 cm, cm | 0.0 | 3.5 (limit) |
| speed loss, km/h | 1.1 | 1.1 |
| floating wheel 2 m past lip | none | none |
| spread across 30/60/120/144 Hz, 15 cm kerb | 128 m/s² | 41 m/s² |

The route results are identical (same arrival, offsets, impacts and peaks), because the gold line never engages the stop. Low kerbs are still crossed at every angle and speed. 4–8 cm lips are unchanged.

**Assessment.** The prototype removes the whole-body snap and makes the kerb response far less frame dependent. It trades that for a quicker tip of up to 40°/s of pitch and 36°/s of roll, and up to 3.5 cm of wheel tucked into the arch. Stiffer rubbers were worse on every axis (see `--sweep`). On the 15 cm kerb, the rubber still bottoms out at 15 km/h and above. A complete fix probably also needs longer bump travel in the visible wheel rig. I recommend it as a direction, not as a drop-in shared physics change. Before integration, check the arch clearance against the GT model, because 3.5 cm of intrusion has not been checked visually.

## Not tested

- Unity editor or player. No Unity was available. All numbers come from the .NET model.
- Moving traffic, tram and residents on the route drives. Side streets other than the kerb survey. Wet runs exist (`--wet`) but are not summarised above.
- Whether real Smíchov kerbs are 15 cm. The baked height is a modelling choice, not a measured value.

# Crossover cluster (tasks 335–337)

An audit of the crossover's own instruments and a proposed cluster insert: a 0–120 km/h speedometer and telltales for turn signals, lights, brake and gear. The insert is a scratch-tested edit to the shared crossover generator and cabin code, stored as a zero-context patch. Nothing shared is changed in this folder, and nothing ran in Unity. The cars are fictional, so no figure here describes a real vehicle.

![Driver's view sketch](preview.png)

`preview.png` is a flat-colour z-buffer sketch from the crossover eye, with no lighting, textures or Unity shaders. Top: today at 50 km/h and 2,600 rpm. Middle: proposed, 50 km/h, third gear, left signal and lights on. Bottom: proposed, reversing at 8 km/h, 1,400 rpm, brake on.

## Audit of today's crossover instruments

Read from main `64232c9`: [cockpit.py](../../PlayerCar/cockpit.py), [CrossoverCabin.cs](../../../Assets/PragueDrive/Cabin/CrossoverCabin.cs), [CabinReadings.cs](../../../Assets/PragueDrive/Cabin/CabinReadings.cs), [DriveModel.cs](../../../Assets/PragueDrive/Simulation/DriveModel.cs) and the shipped `Car/Crossover.bytes`. Numbers are in [results.json](results.json) under `before` and `drive_model`.

| Case | What the driver sees today |
| --- | --- |
| At rest | Speed needle at zero (+132°). Tach needle at idle, 900 rpm (+98.1°). No gear, lamp or brake indication. |
| Highway | The car tops out at 24.5 m/s = 88.2 km/h, which puts the 0–160 km/h needle at 55 % of its sweep (−13.5°). Everything from 90 to 160 km/h is never used. 1.65° per km/h; adjacent 5 km/h ticks subtend 41 arcmin at the eye. |
| Reversing | The speed needle shows the reverse speed as a positive reading (`Kph` is `Abs(Speed)`), up to the 25.2 km/h reverse limit. `CabinReadings.Gear` becomes 0, but the crossover draws no gear, so nothing says R. |
| After a swap | `DriveModel` resets to idle and first gear (`Rpm = 900`, `Gear = 1`), and `GtView.Place` calls `CrossoverCabin.Place` every presented frame, so both needles show the new state on the first frame. Nothing is latched. |
| Telltales | None. The GT shows signals, brake, lights and gear (`GtCabin.cs`); the crossover shows only the two needles. The PlayerCar README's line that "a small display shows the gear, signals, lights and brake state" does not match the crossover pack or `CrossoverCabin.cs`. |
| Night | All dial markings and both needle pointers use the unlit `bulb` finish, so they read the same by day and night. |
| Steering and hands | No major numeral is hidden by the rim, the spokes or fixed trim at any of 61 wheel angles from −450° to +450° (full lock is 12 × 36.5° = 438°). The crossover has no gloves, and the driver figure is hidden in the seat view (`GtView.cs`, `driver.enabled = occupied && !active`), so nothing else occludes the dials. The rim does cover the lower inner corner of each dial (see the placement map below). |
| Rain | The seat-only wet screen (#222's `wetScreen`) lies between the eye and the road, not the dials: no ray to a numeral or telltale crosses it. |

## The proposal

| | Today | Proposed |
| --- | ---: | ---: |
| Speed full scale | 160 km/h | 120 km/h |
| Sweep used at top speed (88.2 km/h) | 55.1 % | 73.5 % |
| Degrees per km/h | 1.65 | 2.20 |
| Adjacent 5 km/h ticks from the eye | 41.3 arcmin | 55.0 arcmin |
| Needle at 30 / 50 / 88.2 km/h | 82.5° / 49.5° / −13.5° | 66.0° / 22.0° / −62.0° |
| Reverse limit (25.2 km/h) | 90.4° | 76.6° |
| Telltales | none | left, right, lights, brake, gear R/1/2/3/4 |
| Pack triangles | 26,494 | 26,612 (+118) |

- **Speedometer.** 0–120 km/h over the same 264° sweep and the same needle pivot, with a tick every 5 km/h, a longer tick every 10 and a number every 20. The tachometer scale is unchanged (0–7 ×1000, red from 6,000; the engine caps at 6,800).
- **Units.** `RPM ×1000` and `KM/H` move above the hub. The needle passes over them, as it already passes over the numbers. At 50 km/h it covers the K of KM/H.
- **Telltales.** Original monoline symbols about 10 mm across, in the lower wedge that the needle never sweeps: left arrow and brake ring on the tachometer, lights and right arrow on the speedometer, and the gear letter under the speedometer hub. Each has a dim copy on the fixed face 0.8 mm behind the lit copy, so an unlit lamp still reads as a lamp. Colours are design choices: green for signals and lights, red for brake, amber for the gear.
- **Runtime.** `CabinReadings` gains `CrossoverSpeed = Dial(car.Kph, 120f)`; the GT's `Speed` is untouched. `CrossoverCabin` mounts the nine new parts, drives the speed needle from `CrossoverSpeed` and toggles lamps with `SetActive` only when they change, like `GtCabin`.
- **No new texture.** It keeps the existing approach: geometry transfers in the `bulb` finish, no atlas entry.

### Placement map (why the lamps sit where they do)

At 2 mm steps on the lower dial face, a cast from the eye against fixed trim and the rim at 61 wheel angles shows a clean band. On the tachometer the rim covers points right of a line from about (−30, −43) to (18, −30) mm in dial coordinates; the speedometer is the mirror image. Below about −44 mm the pod lip hides the face. A first layout with lamps centred at (±13, −42) mm was hidden at every wheel angle, which is how this was found. The final positions keep all 270 lit vertices visible at all 61 wheel angles.

### Checks on the proposal

From [results.json](results.json) under `after` and `pack`:

- **Visibility:** 20 items (every major numeral, four telltale centres, the gear centre) and all 270 lit telltale and gear vertices are visible at all 61 wheel angles. None is behind fixed trim, an idle needle or the wet screen.
- **Bounds:** every lamp and gear letter lies inside 43.3 mm of its dial centre, inside the 47.9 mm major-tick radius, and has 0 mm² overlap with the area either needle sweeps from zero to full scale (needle outline + 0.5 mm).
- **No coincident faces:** each lit triangle has at least 0.8 mm to the next face behind it (2.3 mm for gear letters). Clearance to the dial markings in the same plane is at least 1.77 mm (the right arrow).
- **Nothing else moves:** 43 of 44 pack batches are byte-identical, including the seats, wheel, needles, doors, wipers, wet screen, body and lamps. Only `cabin/bulb` (dial markings) changes, and every new vertex in it lies within 53.6 mm of a dial centre. Nine batches are added, one per new part.
- **Existing suites with the patch (scratch copy):** `build.py` rebakes, PlayerCar tests 28/28, WetCabin tests 9/9, `measure.py --check`, `dotnet run --project unity/Checks/Cabin` and `unity/Checks/Packs` pass, `git diff --check` is clean.

## Files

- [apply_cluster.py](apply_cluster.py): anchored edits to `cockpit.py`, `CabinReadings.cs`, `CrossoverCabin.cs`, `test_cockpit.py` and `test_runtime.py`. Fails if an anchor is missing or repeated.
- [cluster.diff](cluster.diff): the same edits as a zero-context patch (`git diff -U0`).
- [cluster.py](cluster.py): the audit and measurements, before against a scratch worktree with the edits applied and the crossover rebaked. Writes `results.json`.
- [preview.py](preview.py): the sketch above.
- [test_cluster.py](test_cluster.py): results and patch are current, runtime and generator agree on 120 km/h, lamp visibility and bounds, only the instruments change.

## Run

From the repository root with Python 3, NumPy, Shapely and Pillow:

```sh
python3 -B unity/Tools/MotorPool/CrossoverCluster/apply_cluster.py --check
python3 -B unity/Tools/MotorPool/CrossoverCluster/cluster.py --check
python3 -B -m unittest discover -s unity/Tools/MotorPool/CrossoverCluster -p 'test_*.py'
python3 -B unity/Tools/MotorPool/CrossoverCluster/preview.py --out /tmp/cluster.png
```

`cluster.py` and `preview.py` create and remove a temporary git worktree.

## Integration

On a clean checkout of main (or after rebasing the anchors):

```sh
git apply --unidiff-zero unity/Tools/MotorPool/CrossoverCluster/cluster.diff
# or: python3 -B unity/Tools/MotorPool/CrossoverCluster/apply_cluster.py --root .
python3 -B unity/Tools/PlayerCar/build.py            # rebakes Car/Crossover.bytes
python3 -B -m unittest discover -s unity/Tools/PlayerCar -p 'test_*.py'
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/Cabin
dotnet run -c Release --project unity/Checks/Packs
```

Then correct the PlayerCar README's "Driving view" row and the "tachometer and speedometer" line to describe the 0–120 km/h dial and telltales. Rebaking `Car/Crossover.bytes` is a shared pack change.

## Not verified

- Nothing ran in the Unity editor or player. `CrossoverCabin.cs` is Unity-only and no check project compiles it; the edit uses only `Transform.Find`, `GameObject.SetActive` and `Math.Clamp`, but it was not compiled.
- The sketch has no lighting, bloom or anti-aliasing. Whether 6.5 mm gear letters and 10 mm symbols read well at the target resolution, and how the unlit lamps look against the cabin at night, needs a player check.
- Rays test points and vertices, not every pixel. Head movement from `CabinLook` (seat look) was not swept; all checks use the fixed seat eye.
- The 120 km/h full scale fits today's 24.5 m/s limit. If the top speed rises above 120 km/h, the scale must change with it; `test_cluster.py` asserts it.
- The 0.8 mm lit-to-dim separation was not checked for depth precision on the target GPU.

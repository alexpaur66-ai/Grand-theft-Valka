# Wheel clearance at kerbs (tasks 230–232)

Measures how close the Vltava GT tyres come to the body, arch liners and underbody when the wheels steer, compress and droop over 4, 8 and 15 cm kerb lips. Offline only: nothing outside this folder changes, and no shared rig, pack or driving code is edited.

```sh
# 1. Record poses from the real DriveModel and the #195/#200 bump-rubber prototype (about 4 s)
DOTNET_ROOT=/path/to/dotnet dotnet run -c Release --project unity/Tools/WheelClearance/Poses -- unity/Tools/WheelClearance/poses.csv
# 2. Measure them against the shipped pack (about 2 min on 4 cores)
python3 -I unity/Tools/WheelClearance/report.py            # rewrites results.json and envelope.csv
python3 -I unity/Tools/WheelClearance/report.py --check    # fails if either is stale
python3 -I -m unittest discover -s unity/Tools/WheelClearance -p 'test_*.py'
```

Needs numpy. Reuses `Tools/PlayerCar/playercar.read_pack` for the pack and `Checks/StreetFeel` (`Cars.cs`, `Feel.cs`, `Prototype/StreetFeelModel.g.cs`) for the two models.

## Sources

- **Geometry:** `Assets/PragueDrive/Resources/Car/Vltava.bytes`, the shipped GT pack. Tyre = solid of revolution of the `wheelXX` meshes (largest radius per 5 mm axial bin; 0.309 m, tread x −0.1125…+0.1275 m about the hub). Body = all opaque shell batches except the driver, resampled at ≤ 12 mm. Doors (separate transforms, far from the arches) are left out.
- **Pose maths:** `GtView.Place`. Hub at (Side, WheelHeight, End) in the yaw-only root, turned by `WheelSteerAngle` about +Y; shell at `BodyHeight`, leaned by `Quaternion.Euler(pitch, 0, roll)` about the 0.508 m pivot. Constants (axle, track, tyre, 5.8 cm stop, lock, pivot) are parsed from the source, not restated.
- **Poses:** `Poses/` drives both models over the single-lip lane of `Checks/StreetFeel/Kerbs.cs` (4, 8, 15 cm; up and down; 90°, 45°, 20°; 5, 15, 30 km/h; plus full-lock turns onto and off the lip at 5 km/h). It steps at exactly 240 Hz, so every simulation tick is recorded once and no frame-clock resampling or derivative is involved (the #200 note on measurement clocks does not apply to a per-tick geometric check). It keeps the most squeezed, most drooped and most steered-while-squeezed ticks per wheel: 2,910 poses. Two runs give byte-identical `poses.csv`.
- **Part names** (`clearance.zones`) come from `src/coupe.js` as baked: the 0.369 m arch cutout and its roof liner, the inner liner box `trim.box(black,[side*.57,.41,axle*AXLE],[.025,.607,.739])`, and a full-length underbody box at |x| ≤ 0.612 m, y 0.15–0.246 m found in the pack.

## Findings (main `5bbb21c`)

All gaps are the smallest distance between the shell and the tyre solid; negative = overlap depth. Full table in `envelope.csv`, summary in `results.json`.

1. **Arch roof, straight ahead.** 5.9 cm gap at rest. The production rigid stop (5.8 cm) leaves **0.1 cm** at full compression, front and rear. The prototype's extra 3.5 cm of rubber travel (9.3 cm in the recorded drives) puts the tyre **3.1–3.2 cm through the arch roof liner**. Clearing it needs the arch raised by about 4.4 cm (incl. 1 cm margin), or keep the production stop depth.
2. **Steering: the inner shoulder hits the underbody box and inner liner.** The front tyre's inner face starts 3.4 cm outboard of the underbody side (x 0.612 m). Between 10° and 15° of wheel angle the leading or trailing inner shoulder enters it: −1.5 cm at 15°, −3.4 cm at 20°, −5.7 cm at full lock (36.5° steer, 43.5° on the inner wheel). With the underbody out of the way, today's inner liner box (face at x 0.5825 m) still limits a clean drawn angle to **18.1°**. The tyre reaches x 0.498 m at full lock in both bands.
3. **Recorded kerb drives.** Production and prototype both reach −5.8 to −6.0 cm, every time on a front wheel turning onto or off a lip at full lock (e.g. 15 cm down, 20°, 5 km/h). Straight kerb crossings stay within the arch result above.
4. **Already overlapping at rest (pre-existing, not caused by poses).** Front: a floor-box corner at x 0.655–0.691 m, y 0.33–0.52 m, z 0.93–1.02 m sits 3.7 cm inside the tyre's inner shoulder. Rear: a panel at x 0.651–0.752 m, y 0.33–0.62 m, z −1.51…−0.94 m sits up to 8.9 cm inside the tyre. Both are listed in `results.json` and excluded from the pose gaps (whole triangles), so the gaps above refer to the arch lip, liners and underbody the tyre actually approaches. Whether they show in a render was not checked.
5. **Outside.** No contact with the outer lip in any pose. At full lock the tyre sweeps beyond the body side, as `Tools/PlayerCar/measurements.json` already records (`lock_reach_x` 1.053 m vs half-width 0.909 m); that is normal for a steered wheel, not a clearance fault.
6. **Droop.** Up to 12.0 cm in the recorded drives (drops off 15 cm lips). Drooping only opens the arch gap; the underbody band is the limit there (4.2 cm straight).

## Smallest practical correction (task 232)

Offline demonstration in `report.demonstrate`: in a copy of the body samples, **narrow the underbody box to |x| ≤ 0.48 m and move the two front inner liner boxes inboard so their face is at |x| 0.48 m** (about 10 cm). Keep the production 5.8 cm stop. Result:

- Grid (front ±43.5°, rear straight, −12…+5.8 cm): worst **−0.3 cm**, only at full lock and full compression together (front arch roof).
- The 48 most squeezed or steered production poses: worst **+0.1 cm**.

For the integrator, in the GT generator (`src/coupe.js`, then the existing `Tools/Car/bake.py` re-bake, which is a shared asset and was not run here): the inner liner `trim.box` x from `side*.57` to about `side*.467` for the front axle, and the underbody box narrowed to 0.48 m or notched at the wheel wells. Alternatives if the body must not change: clamp the **drawn** front wheel angle in `GtView.Place` to 18° (visual only, physics untouched, but the wheels would visibly lag the steering), or keep the prototype bump rubber out of the GT until the arch is raised 4.4 cm.

## Assumptions and limits

- Nothing ran in Unity; no render. Overlaps are geometric, not a statement of what a camera sees.
- The tyre is treated as a rigid revolved solid: no tyre squash, no caliper, no suspension kinematics (camber, toe, bump steer). The game has none of these either: the hub moves straight up and down in the yaw-only root.
- Part names are inferred from positions that match `src/coupe.js`; the underbody box and the two rest overlaps are identified only by their coordinates in the pack.
- Grid steps (5° steer, six heights) can miss a narrow worst case between samples; recorded drives cover the real combinations the model produced.

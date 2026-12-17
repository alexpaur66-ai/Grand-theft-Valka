# Driver at the wheel

[Compare the two fitted drivers and the seat cutaways](../../../../docs/unity/Driver-fit.jpg). The offline studio views use the installed geometry and cloth with comparison lighting. The cutaways hide the bodywork to show the clearances.

`fitted.py` bakes the occupied exterior driver for both cars from the project's adult crowd style 10 and its `Crowd/Cloth` texture. Each fit starts at the installed cushion and steers at the visible exterior rim. The person's compact stature fits the low cabin. The upper arm and forearm lengths are 0.511 m combined on the GT and 0.532 m on the crossover, allowing both elbows to bend with the torso close to the seat back. Hands, shoulders and shoes keep the wardrobe's proportions. The left shoe rests flat and the right toe is raised toward the pedals.

| Body-frame measurement | Vltava GT | Crossover |
|---|---:|---:|
| Hip (X, Y, Z), metres | (−0.361, 0.723, −0.080) | (−0.371, 0.824, 0.273) |
| Exterior rim centre (X, Y, Z), metres | (−0.361, 0.819, 0.296) | (−0.371, 0.833, 0.599) |
| Exterior rim radius and shaft tilt | 158 mm · 23.3° | 166 mm · 34° |
| Torso recline | 20° | 20° |

The exterior eye sits about 10 cm above the driver's-seat camera. Each car retains its original first-person view, instrument geometry and steering behaviour. The visible figure follows the occupied car into orbit and replay and disappears in the seat view or when the player exits on foot. A parked car stays empty from the tram and in walking photo mode. Only the exterior figure uses these static grips. They sit on the rim as the crossover wheel turns. The GT exterior rim is fixed and the optional first-person gloves handle its detailed wheel.

One renderer contributes per visible driver. Unity switches from the 16.7k-triangle near figure to the 1,886-triangle far figure below 18% relative screen height, using the existing crowd texture in both. The pack is about 588 kB and there is no runtime skinning.

## Rebuild and verify

```sh
python3 -IB unity/Tools/Cabin/DriverPose/fitted.py --out unity/Assets/PragueDrive/Resources/Car/Drivers.bytes
python3 -B unity/Tools/metadata.py
python3 -IB -m unittest discover -s unity/Tools/Cabin/DriverPose -p 'test_*.py'
dotnet run -c Release --project unity/Checks/Packs
dotnet run -c Release --project unity/Checks/Cabin
```

`fitted.py --check` also accepts the installed pack path and compares the decoded result. The geometry checks cover both detail levels, authored cushion and backrest contact, floor and roof clearance, a view through the closed windows and both grips against the real rims. The Cabin check verifies the exterior visibility and LOD wiring through re-entry, parking and the replay exterior view. In the player, orbit close to the side glass of each car, change to seat view, start and end a replay, then get out and look back at the parked car.

## Optional player saloon study

Pass `--saloon-contract` to append the two `saloon/Driver near` and `saloon/Driver far` batches. The default bake still emits the original four batches. The optional figure uses the original olive-grey, bag-free crowd style 4 at 77.7% bind scale. Contract versions 1–3 use the same driver hardpoints and produce identical geometry. Use the [assembled installer](../../PlayerSaloon/Assembled/README.md) for the Unity resources. The following commands also accept scratch copies of the coachwork and cabin packs.

```sh
python3 -IB unity/Tools/Cabin/DriverPose/fitted.py --out /tmp/Drivers-saloon.bytes \
    --saloon-contract unity/Tools/PlayerSaloon/Coachwork/contract.json
python3 -IB unity/Tools/Cabin/DriverPose/check_saloon_fit.py \
    --coachwork /tmp/Saloon.bytes --cabin /tmp/SaloonCabin.bytes
```

`check_saloon_fit.py --baseline` accepts the original two-car `Drivers.bytes` for a byte comparison of the default gzip. The study verifies the face through the coachwork's front and side glass, road sightlines near the seat-camera horizon, and the occupied pose through the real 0–68° door sweep. The cabin check verifies the sculpted cushion, the back and head restraints, and the hands against the 11.5 mm wheel section through the cabin's steering range.

The wardrobe pelvis sits at Y 0.650 m and 34 mm forward of the nominal rail anchor. The exterior eyes sit 17 mm ahead of the camera eye at the same height. The figure clears the detailed headliner by 111.5 mm and stays at least 93.8 mm inboard of the swinging door. The #311 seat back and head restraint clear both detail levels. The assembled player shell omits the #280 seats and dashboard blocks. The outside figure has static hands and feet and is intended for occupied exterior cameras.

## Prototype audit

The original study below used crowd style 4 at size 1.012 with the eye matching the first-person camera. Its pose and legacy fixture files remain available for comparison.

It isn't. Both cars already draw a static driver when occupied and seen from outside:

| | Existing batch | Triangles | Hands on the rim |
|---|---|---|---|
| GT | `Vltava.bytes` `body/Driver` | 11,100 | the closest vertices are 12 mm from the rim centreline (at about 20–31° and 149–160° round the rim) |
| Crossover | `Crossover.bytes` `driver/driver` | 478 | head, torso and tube arms only; hands at about 45° and 130°, 24–26 mm off the centreline, so they hover about 8 mm off the 16 mm tube |

Visibility, from `GtView.cs`, `GtCabin.cs` and `PragueGame.cs` at `9be6478`:
- **Getting in.** `SetOccupied(true)` turns the driver on in the same frame as the switch to the car.
- **Getting out.** `SetSeat(false)` and then `SetOccupied(false)` run in the same call as `walk.TryExit`, before the door swing starts. The driver disappears as the walker appears. No frame shows both, and the car is never left with an occupant.
- **Seat view.** The crossover disables its driver. The GT keeps its driver as shadows-only, because `GtCabin` puts every body renderer into its `outside` list. The gloves are drawn only in the seat view, so hands are never duplicated.
- **Not covered.** The swap is instant. No figure walks round to the door or climbs in, and this packet adds no animation. Replay (`PragueGame.Replay.cs`) was not audited.

## Initial rig and camera anchors

`pose.py` solves one seated pose per car with the rig's own joints and bone lengths: upper arm 0.300, forearm 0.254, thigh and shin 0.432, all × size. Its rotation algebra matches System.Numerics. `build.py` skins both detail levels with the crowd's two-bone weights, runs the measurements and can write a PD01 pack with four static batches (`gt`/`crossover` × `Driver near`/`Driver far`). It also writes `poses.json`, the 20 joint positions and rotations per car, which a runtime rig can use later.

Anchors (all read from the game files, none invented):
- The eye midpoint (the mean of the eyelid-weighted vertices, 86.7 mm in front of the head joint) sits exactly on the seat camera (`GtCabin.Eye`, `CrossoverCabin.Eye`). The outside view and the seat view therefore agree.
- Both fists close on the rim centreline at the angles `GloveMotion` uses for a straight wheel: right +12°, left 166°. Each fist uses the crowd's measured grip gap (`Stride.GripOffset`). The wrist frame follows `Stride.Reach`, with the elbow pole down and outboard.
- Recline is 20°, and the head is pitched 6° down from level.
- Legs are a near-straight two-bone solve towards the footwell, which keeps the knees below the rim.

## Measured (`python3 -I build.py`)

| | GT | Crossover |
|---|---|---|
| Eye vs seat camera | 0 | 0 |
| Grip error (fist gap vs rim centreline) | 0 | 0 |
| Shoulder–wrist / reach limit | 0.423 / 0.561 m | 0.367 / 0.561 m |
| Elbow bend | 82–83° | 99–100° |
| Hand surface into the rim tube | 6.6 mm (fingers wrap) | 7.9 mm |
| Closest non-hand vertex to the rim tube | +30.5 mm | −0.9 mm (one vertex at the cuff) |
| Head to roof lining (40 highest head vertices, upward rays) | 26.8 mm | 93.3 mm |
| Upper arm to closed door (outboard rays) | 3.6 mm | 12.3 mm |
| Vertices above the side-glass sill with no door, glass or body outboard (sampled 1 in 7) | 0 of 538 | 0 of 497 |
| Triangles near / far | 17,338 / 1,788 | 17,338 / 1,788 |

The pack holds both cars at both levels: 1,271,265 bytes raw, 579,186 gzipped. One near figure is 10,132 vertices × 36 bytes plus 17,338 × 12 bytes of indices, about 0.57 MB of mesh before upload. The texture is the crowd's existing `Crowd/Cloth`. The old GT batch has 11,100 triangles and the old crossover batch 478. A near figure therefore adds about 6k triangles in the GT and about 17k in the crossover. The far mesh (1,788 triangles) is the cheap option and has the same pose.

## Known limit: the seats are high for these eyes

Measured with vertical rays at the driver's centreline:
- **GT.** The cushion top (`body/trim`) is at 0.627 m and the eye at 1.085 m: 0.458 m apart.
- **Crossover.** The cushion top (`cabin/ebonite`) is at 0.735 m and the eye at 1.198 m: 0.464 m apart.

This figure's eye sits about 0.8 m above its pelvis underside at a 20° recline. With the eye on the camera, the pelvis lies 0.31 m (GT) and 0.30 m (crossover) below the cushion top. The thighs and the coat hem are inside the seat and under the door line. From outside, through the glass, only the head, shoulders, arms and hands show. That part is the tested region.

The old GT driver sinks too. Its lowest vertex is at 0.557 m, 7 cm into the same cushion. This camera-anchored study and the prototype checks record the mismatch. The fitted production bake resolves it by using the furniture as the anchor for the exterior figure.

## Historical hook

The prototype `hook.diff` was made against `9be6478`. It loaded the proposed `Car/Drivers` under the existing driver renderer's transform, which uses the same car body frame. It kept this car's near figure, disabled the old batch and the far mesh, and handed the near renderer to the original `driver` field.
- `SetOccupied` and `SetSeat` toggle it.
- The GT's `GtCabin`, which is constructed afterwards, picks it up as shadows-only in the seat view.

The diff was applied and `git diff --check` passed in a scratch checkout at `9be6478`. It was **not compiled**, and the pack check (`unity/Checks/Packs`) was not run on the new pack.

## Prototype checks

```sh
python3 -I -m unittest discover -s unity/Tools/Cabin/DriverPose -p 'test_driverpose.py'
python3 -I unity/Tools/Cabin/DriverPose/build.py
```

The tests cover:
- the eye on the camera, and a rigid rig (orthonormal joints, exact bone lengths);
- grip, reach and elbow range, and hand/rim overlap between −12 mm and +2 mm;
- non-hand rim clearance of at least −2 mm, head room of at least 20 mm, the door gap, and nothing outside the shell above the sill;
- the known seat mismatch (so the README is revisited if it changes), the triangle budget, deterministic output, and the static batch dropping the skin indices.

Not checked: Unity rendering, collisions with the windscreen frame or the mirror, the passenger seat, the steering wheel turning (the pose is static at a straight wheel), and the tail of the coat inside the seat.

## Prototype follow-up

- The prototype stores its rest pose in `poses.json` for possible future skeletal animation.
- Entry and exit still use the game's existing immediate driver-to-walker switch.

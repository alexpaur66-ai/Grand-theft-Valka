# SaloonCabin (tasks 389–391)

An original period interior for the city saloon: padded dash with a recessed two-dial binnacle, a thin 380 mm two-spoke wheel, moving speedometer and fuel/temperature needles, three pedals, tweed-check seats and door cards, rubber mat, perforated headliner, sun visors, an interior mirror and mirror glass on both door mirrors. It is built in the local frame of the pinned saloon body from [PR #280](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/280) at head `d56b3c5` (`unity/Tools/MotorPool/CitySaloon/`). The body on main still builds byte for byte the same (`sha256 be67e1f7…`; a test checks this). No brand, badge, logo or copied pattern is drawn; the glyphs on the dials are this packet's own stroke shapes.

![Driver's view looking east along Plzeňská towards the Anděl crossing](seat-andel.jpg)

That view places the car on the drive route (`Resources/Smichov/Route.csv`, s = 45 m, facing back towards s = 0) and draws the street packs the player loads (Street, Details, Tactile, Architecture/Andel, Houses, Distance, Fixtures, Foliage, Bank). All images here are flat-shaded software renders by [raster.py](raster.py): no textures, Unity lighting or glass shader. They show layout and occlusion, not the final look. [seat-tall.png](seat-tall.png) is 4:3, [seat-wide.png](seat-wide.png) is 21:9 and [wheel-samples.png](wheel-samples.png) shows the cluster through the rim at 0, 90, 180 and 270°.

## Run

Python 3 with NumPy, Shapely (imported by the Fleet coach module) and Pillow. From the repository root:

```sh
python3 -B unity/Tools/PlayerSaloon/Cabin/cabin.py                 # summary; --pack OUT writes a PD01 pack; --anchors rewrites anchors.json
python3 -B unity/Tools/PlayerSaloon/Cabin/checks.py --check        # about 45 s; --write refreshes results.json
python3 -I -B -m unittest discover -s unity/Tools/PlayerSaloon/Cabin -p 'test_*.py'
python3 -B unity/Tools/PlayerSaloon/Cabin/seat_views.py --out /tmp/cabin --andel --scale 2
```

## Anchors

[anchors.json](anchors.json), saloon frame (metres, origin on the road midway between the axles, +X right, +Y up, +Z forward). The eye `(-0.38, 1.13, -0.02)`, H-point `(-0.38, 0.50, 0.06)`, wheel centre `(-0.38, 0.82, 0.48)`, 0.19 m rim radius and 22° column come from the Coachwork group's provisional `contract.json` v1 (branch `agent/386-saloon-coachwork`, commit `67bb817`); a test compares them whenever that file is in the tree. The dial pivots, pedal hinges, mirror, 22° wheel tilt and 20° dial tilt are this packet's design values. The 17:1 steering ratio is a design value for the integration sketch; the Dynamics group owns the real one.

Moving parts are in their own frames. Wheel: rotate about local +X by the tilt, then about local +Z by the wheel angle. Needles: the same with the dial tilt. Pedals: rotate about local +X by −18° × pedal. [HOOKS.md](HOOKS.md) has the matching C# sketch.

## Measured checks ([results.json](results.json))

All measured on this geometry by `checks.py`; nothing comes from a real car.

| Check | Result |
| --- | --- |
| Triangles (11 batches) | 5,430 |
| Road rays from the eye, 8–50 m ahead and ±1.6 m either side, blocked at rest | 0 of 54 |
| Same, worst over 109 wheel angles from −540° to +540° in 10° steps | 0 of 54 |
| Nearest road seen straight ahead of the eye | 7.05 m |
| Rim top below the eye-to-road line at 10 m | 58 mm |
| Speedometer face visible from the eye: at rest / worst of the 109 wheel angles | 100% / 60% |
| Fuel and temperature face visible: at rest / worst | 100% / 44% (a spoke crosses it) |
| Speed samples 0–160 km/h in 10 km/h steps | 17, monotonic, 240° sweep, tips inside the face, reverse reads absolute, clamps above 160 |
| Numerals: 8.5 mm at 0.808 m | 36.2 arcmin, 8.4 px tall at 1080 rows and 68° |
| Near plane 0.08 m, corner distance 4:3 / 21:9 | 0.120 / 0.159 m |
| Closest surface inside the widest glance (±40° yaw, +8°/−5° pitch) 4:3 / 21:9 | 0.338 / 0.322 m (windscreen glass) |
| Closest surface in any direction | 0.152 m (top of the seat back, 0.15 m behind the eye) |
| Frame seeing out at rest, 4:3 / 21:9 | 53.8% / 61.5% |
| Horizon row open, 4:3 / 21:9 | 96.7% / 98.1% |
| Head clearance eye to headliner | 0.22 m |
| Cabin vertices outside the body glass or paint, seen from the eye | 0 of 3,493 |
| Pedal pad gaps clutch–brake / brake–throttle; lowest pad when pressed | 37.5 mm / 55 mm; 0.339 m (floor 0.30) |

## Integration

Use the [assembled bake](../Assembled/README.md) for the running car. It moves the left card and wing pane with the coachwork door and applies the instrument lens opacity. The commands below reproduce the separate cabin study.

`install.py --apply` writes one new file, `Resources/Car/SaloonCabin.bytes`, and refuses to overwrite. It edits nothing else. [HOOKS.md](HOOKS.md) sketches the runtime transforms. This PR adds files only under `unity/Tools/PlayerSaloon/Cabin/`.

## Still needed

- Unity editor or player check: not run. No C# was written or compiled; HOOKS.md is a sketch.
- Reconcile with the final Coachwork contract (door hinge, door card shape around the opening door, A-pillar trim) and with the Dynamics group's steering ratio, fuel and coolant state.
- The #280 body still contains its placeholder seat and dash blocks; the seat view must hide them (HOOKS.md step 6).
- Not modelled: rear-seat belts, door handles on the inside of the rear doors, ash tray, cigarette lighter, heater ducts, textures, LODs, night backlighting values, gauge glass reflections.
- The tweed and headliner patterns are vertex colours on the mesh grid; a texture would look finer at arm's length.

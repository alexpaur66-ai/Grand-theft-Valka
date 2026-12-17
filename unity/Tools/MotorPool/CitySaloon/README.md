# CitySaloon (tasks 347–349)

The [moving car](../README.md) uses this study’s body and wheel geometry on the existing Ostrovského lane. The traffic finish adds a driver, a steering wheel, transparent street glass, closed door seams, rounded mirror housings and a narrow edge curve on the bonnet and boot. The original previews, palette and measured study below remain reproducible.

An original compact family saloon for the Na Konvářce hill, styled after the boxy three-box cars common in Czech streets around 1980. It is a third silhouette beside the GT and the crossover. Nothing is copied: no real model, brand, badge, emblem or registration plate, and no imported mesh. The body is lofted with the Fleet `Mesh` primitive ([`coach.py`](../../Fleet/coach.py)) and exported with the same part names and pivots as the motor pool templates.

![Side, front three-quarter and rear three-quarter preview](preview.png)

The preview is a flat-shaded software render made by `preview.py`; it ignores glass transparency and is not a Unity frame.

## Run

Python 3 with NumPy and Shapely (Shapely because `coach.py` imports the Fleet parking module). From the repository root:

```sh
python3 unity/Tools/MotorPool/CitySaloon/city_saloon.py --paint pine --obj /tmp/saloon.obj --pack /tmp/CitySaloon.bytes
python3 unity/Tools/MotorPool/CitySaloon/measure.py            # add --write to refresh report.json
python3 -m unittest discover -s unity/Tools/MotorPool/CitySaloon -p 'test_*.py'
python3 unity/Tools/MotorPool/CitySaloon/preview.py oat /tmp/preview.png   # needs Pillow
```

A build takes about 0.1 s. Output is deterministic (`sha256` in `report.json`).

## Design values

All values are design choices made to fit the existing traffic box (half-width 0.90 m, half-length 2.15 m) and the shared half-track 0.680 m. They are not measurements of any real car.

| | Value |
| --- | ---: |
| Length over bumpers | 4.262 m |
| Body width / with mirrors | 1.600 / 1.718 m |
| Height (roof crown) | 1.405 m |
| Wheelbase / track | 2.42 / 1.36 m |
| Tyre radius / width | 0.285 / 0.165 m |
| Wheel arch radius | 0.400 m about the static hub |
| Underbody (static / full bump) | 0.180 / 0.105 m |
| Wheel travel | +0.075 m bump, −0.090 m droop |
| Triangles | 7,622 (target < 18,000) |

Distinct features: a flat bonnet and boot of nearly equal height, a raked windscreen with a 3 cm roof crown, six-light side glass whose rear quarter window sits 5 cm higher than the door windows (the stepped glasshouse), a black rubbing strip, thin chrome bumper blades with short wrap-round returns and a rubber insert, a slatted chrome grille between square headlamps, wide rear clusters with separate amber indicators and a plain recess where a plate would go. Six solid period paints: `oat`, `brick`, `pine`, `harbour`, `cream`, `graphite`; changing paint changes only Paint vertex colours.

## Rig

Origin on the road midway between the axles, +X right, +Y up, +Z forward. Batches, part `m5`: `Paint`, `Inserts` (chrome, rubber, black trim, wheel liners, underbody, interior), `Glass` (alpha 150), the unlit lamps `front`, `stop`, `turnL`, `turnR` (indicators front, rear and on the front wings), and `wheelFL`, `wheelFR`, `wheelRL`, `wheelRR`. Each wheel is in its own hub frame: centre at the origin, axle along local X, outer face to the car's outside. Hubs are at (±0.68, 0.285, ±1.21). Spin about local +X by travel ÷ 0.285 rad; steer the front pair about local +Y.

## Measured checks (`report.json`)

- 0 reversed triangles; all normals unit length; every Paint and Glass triangle faces away from the body centre.
- Body, mirrors and the tyres at ±24° steer stay inside the traffic box: steered tyre half-width 0.863 m, half-length 1.504 m.
- Tyre swept through −0.090…+0.075 m travel and −24…+24° steer: at least 22 mm under the arch ceiling and 47 mm from the inner wheelhouse wall.
- Lamps: headlamps only at the front, brake lamps only at the rear, each indicator batch on its own side with parts both front and rear.

## Earlier integration example (`hook.diff`)

`hook.diff` is a zero-context diff against main `9be6478` to `MotorPool/bake.py` and `check.py`. It appended the saloon to `Motors.bytes` as an inactive template `m5` and added its part, budget and wheel-sweep checks. These commands reproduce that earlier experiment from its original base.

```sh
git apply --unidiff-zero unity/Tools/MotorPool/CitySaloon/hook.diff
python3 unity/Tools/MotorPool/bake.py
python3 unity/Tools/MotorPool/check.py
```

The scratch checkout passed `git diff --check` and `check.py`. Its bake gave 69 batches, 49,186 triangles and 561,891 bytes (then main had 58 batches, 41,564 triangles and 501,505 bytes). `TrafficView` looks up templates by model ID. The earlier experiment left `Motors.bytes` unchanged in the repository.

## Original study boundaries

- Parked use: a hill bay that picks model 5 and a contact patch; the Fleet `Coach` builder is shape-table driven, so parking it needs either a new SHAPES row or a placement of this mesh.
- Moving traffic: the shipped model uses `m5` with the same wheelbase and tyre radius as the study. Its traffic finish and contact patch use 8,884 triangles in 12 renderers.
- Player car: a seat eye point and cabin (the interior is blocks for viewing through glass only), opening doors with separate panels, steering wheel and instruments, collider, suspension and drivetrain tuning, mirror camera, damage and sound. Not modelled: door seams, number plate, textures, LODs.
- The original study preview used its offline software renderer. The moving model still needs a rendered Unity player check.

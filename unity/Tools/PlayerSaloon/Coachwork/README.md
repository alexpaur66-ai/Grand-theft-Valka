# PlayerSaloon Coachwork (tasks 386–388)

Player exterior for the city saloon. It starts from the CitySaloon study of PR #280 (pinned head `d56b3c59dd77403af996bbe30763d89bf9f9a307`, `unity/Tools/MotorPool/CitySaloon/`). The study code is imported from main, and `measure.py` checks that its unmodified build still gives the pinned digest `be67e1f7…` (paint `oat`, from the study's `report.json` at `d56b3c5`). The car is original and fictional. It has no maker, badge or plate, and every dimension is a design value, not a measurement of a real car.

![Closed front three-quarter and open driver's door (pine); rear three-quarter and headlamp close-up (cream)](views.png)

`views.png` comes from the study's flat-shaded software renderer. It is not a Unity frame and ignores glass transparency.

## Contract

[`contract.json`](contract.json) holds the shared frame and hardpoints for Cabin (389–391), Dynamics (392–394) and ParkingMemory (398–400). The origin sits on the road midway between the axles, with +X right, +Y up and +Z forward, in metres, so it needs no axis conversion in Unity. Version 2 moves the standing point from z 0.10 to z 0.26 because the walk-in check below found too little room at z 0.10. Every other value is unchanged from version 1.

## Run

From the repository root, with Python 3, NumPy and Shapely (Pillow for the views):

```sh
python3 unity/Tools/PlayerSaloon/Coachwork/coachwork.py --paint cream --door 68 --obj /tmp/saloon.obj
python3 unity/Tools/PlayerSaloon/Coachwork/measure.py          # --write refreshes report.json
python3 -I -B -m unittest discover -s unity/Tools/PlayerSaloon/Coachwork -p 'test_*.py'
python3 unity/Tools/PlayerSaloon/Coachwork/views.py /tmp/views.png
```

A build takes about 0.7 s and the full measurement about 2 s.

## What changed from the study

- **Driver's door (front left, −X).** Triangles that cross the shut lines are split, interpolating normals and colours. The door then gets the outer skin between the hinge line, the B-pillar line (z 0.022) and the sill line (y 0.24). It also takes the door glass between the study's A-pillar and B-pillar parameters (u 0.035–0.395) with its chrome seal and black frame, the rubbing strip, the outer handle, the mirror, and the study's side liner as the door card. Shut faces close the front, rear and bottom of the shell. The door is exported as three batches, `doorFL` (paint), `doorFLTrim` and `doorFLGlass`, with vertices relative to the hinge point. This is the same convention as the GT's `GtDoorSwing`, but this hinge leans 6.5° forward along the A-pillar base, so the runtime has to rotate about `hinge_axis`, not world Y.
- **Opening.** Painted jambs sit on the B-pillar face, the A-pillar/wing face and the sill step, with a dark step down to the cabin floor. The study's dashboard and seats stay on the body.
- **Shut lines.** Dark 4 mm seams on both sides mark the front door and the rear door (rear shut line at z −0.79). The right-hand and rear doors do not open.
- **Lamp optics.** Headlamps get five vertical and two horizontal flutes and a chrome bulb shield. Each rear stop lens gets three ribs.
- **Paints.** Two options, `pine` and `cream`, from the study's palette. Only the paint colour changes.
- **Tyre contact.** `tyre_contact(lift, steer)` gives each contact point straight below its hub. The tyre is rigid and does not deform.

## Measured (`report.json`)

| Check | Result |
| --- | ---: |
| Triangles, all 14 batches | 9,214 (6,993 vertices) |
| Driver's door, 3 batches | 358 |
| Reversed triangles / min normal length | 0 / 1.0 |
| Aperture rays across the opening, x −1.2 → −0.76 | 261, 0 blocked |
| Door sweep 0–68° in 2° steps: intrusion into the wing or A-pillar ahead of the hinge | 0.000 m (smallest outboard margin 0.089 m) |
| Door (any opening) to the front-left tyre swept ±24° steer, −0.090…+0.075 m travel | 0.107 m minimum |
| Walk-in, plan view at y 0.35–1.30, door at 68°, standing point to the door card plane at z 0.26 | 0.246 m to the door, 0.238 m to the body |
| Open-door swept envelope | x down to −1.790; z −0.203…0.905 |
| Study steering and suspension sweep (unchanged geometry) | arch ceiling gap 22.2 mm, inner liner 46.8 mm |
| Traffic box 0.90 × 2.15 m half-sizes, door closed and tyres steered | fits |
| Lowest wheel point at static ride height | 0.000 m |

The walk-in check stands in for the player with a vertical prism of half-width 0.23 m. That figure is the crowd's `BodyHalfSize` (`StreetLife.cs:14`); I found no player capsule radius in the runtime. Margins are thin: 8 mm at the B-pillar and 16 mm at the door. The opening narrows towards the roof because the A-pillar rakes back, so the player has to duck below 1.375 m. That is not modelled.

## Integration (not applied)

[`install.py`](install.py) writes one new pack, `unity/Assets/PragueDrive/Resources/Car/Saloon.bytes`, with the shared PD01 writer. It edits no existing file, refuses to overwrite without `--force`, and `--check` compares the decompressed data. In a scratch output, the pine pack is 14 batches, 9,214 triangles and 79,683 bytes. Run `python3 unity/Tools/metadata.py` afterwards for the `.meta`.

## What it still needs

- Runtime: a view that loads the pack, drives `doorFL` about the leaning axis (the GT swing uses a vertical axis) and applies the paint override to the door batches. The collider needs to include the open door, which reaches 0.89 m beyond the 0.90 m traffic half-width.
- The rear doors and the right front door are seams only. There is no inner door handle, no window winder and no hinge or check-strap geometry.
- The tyre is rigid: no sidewall bulge or contact flattening.
- Cabin interior (389–391) replaces the study's block seats and dashboard.
- Unity editor or player check: not run.

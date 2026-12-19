# PlayerSaloon Coachwork (tasks 386–388)

Player exterior for the city saloon. It starts from the CitySaloon study of PR #280 (pinned head `d56b3c59dd77403af996bbe30763d89bf9f9a307`, `unity/Tools/MotorPool/CitySaloon/`). The study code is imported from main, and `measure.py` checks that its unmodified build still gives the pinned digest `be67e1f7…` (paint `oat`, from the study's `report.json` at `d56b3c5`). The car is original and fictional. It has no maker, badge or plate, and every dimension is a design value, not a measurement of a real car.

![Closed front three-quarter and open driver's door (pine); rear three-quarter and headlamp close-up (cream)](views.png)

`views.png` comes from the study's flat-shaded software renderer. It is not a Unity frame and ignores glass transparency.

## Contract

[`contract.json`](contract.json) holds the shared frame and hardpoints for Cabin (389–391), Dynamics (392–394) and ParkingMemory (398–400). The origin sits on the road midway between the axles, with +X right, +Y up and +Z forward, in metres, so it needs no axis conversion in Unity. Version 3 replaces the `entry` block with points measured for the real walking player (see [Player clearance](#player-clearance)) and adds the door's swept bounds. Seat, eye, steering wheel, wheels and door hinge are unchanged from version 1 (`67bb817`), which Cabin (#311) uses. Version 2 only moved the old standing point.

## Run

From the repository root, with Python 3, NumPy and Shapely (Pillow for the views):

```sh
python3 unity/Tools/PlayerSaloon/Coachwork/coachwork.py --paint cream --door 68 --obj /tmp/saloon.obj
python3 unity/Tools/PlayerSaloon/Coachwork/measure.py          # --write refreshes report.json
python3 -I -B -m unittest discover -s unity/Tools/PlayerSaloon/Coachwork -p 'test_*.py'
python3 unity/Tools/PlayerSaloon/Coachwork/views.py /tmp/views.png
python3 unity/Tools/PlayerSaloon/Coachwork/clearance.py           # --write refreshes clearance.json and contract.json 'entry'
python3 unity/Tools/PlayerSaloon/Coachwork/clearance_view.py /tmp/clearance.png
```

A build takes about 0.7 s and the full measurement about 2 s.

## What changed from the study

- **Driver's door (front left, −X).** Triangles that cross the shut lines are split, interpolating normals and colours. The door then gets the outer skin between the hinge line, the B-pillar line (z 0.022) and the sill line (y 0.24). It also takes the door glass between the study's A-pillar and B-pillar parameters (u 0.035–0.395) with its chrome seal and black frame, the rubbing strip, the outer handle, the mirror, and the study's side liner as the door card. Shut faces close the front, rear and bottom of the shell. The door is exported as three batches, `doorFL` (paint), `doorFLTrim` and `doorFLGlass`, with vertices relative to the hinge point. This is the same convention as the GT's `GtDoorSwing`, but this hinge leans 6.5° forward along the A-pillar base, so the runtime has to rotate about `hinge_axis`, not world Y.
- **Opening.** Painted jambs sit on the B-pillar face, the A-pillar/wing face and the sill step, with a dark step down to the cabin floor. The study's dashboard and seats stay on the body.
- **Shut lines.** Dark 4 mm seams on both sides mark the front door and the rear door (rear shut line at z −0.79). The right-hand and rear doors do not open.
- **Lamp optics.** Headlamps get five vertical and two horizontal flutes and a chrome bulb shield. Each rear stop lens gets three ribs.
- **Inner door hardware.** On the door card: a pull handle in a chrome cup near the front, a window winder (boss, crank arm, knob) and a cloth pull strap between two end blocks, at most 38 mm proud of the card. They are cut into `doorFLTrim` with the rest of the door, 96 triangles. Design values. A check strap is not modelled.
- **Paints.** Two options, `pine` and `cream`, from the study's palette. Only the paint colour changes.
- **Tyre contact.** `tyre_contact(lift, steer)` gives each contact point straight below its hub. The tyre is rigid and does not deform.

## Measured (`report.json`)

| Check | Result |
| --- | ---: |
| Triangles, all 14 batches | 9,310 (7,185 vertices) |
| Driver's door, 3 batches | 454 (96 of them inner hardware) |
| Reversed triangles / min normal length | 0 / 1.0 |
| Aperture rays across the opening, x −1.2 → −0.76 | 261, 0 blocked |
| Door sweep 0–68° in 2° steps: intrusion into the wing or A-pillar ahead of the hinge | 0.000 m (smallest outboard margin 0.089 m) |
| Door (any opening) to the front-left tyre swept ±24° steer, −0.090…+0.075 m travel | 0.107 m minimum |
| Open-door swept envelope | x down to −1.790; z −0.203…0.905 |
| Study steering and suspension sweep (unchanged geometry) | arch ceiling gap 22.2 mm, inner liner 46.8 mm |
| Traffic box 0.90 × 2.15 m half-sizes, door closed and tyres steered | fits |
| Lowest wheel point at static ride height | 0.000 m |

## Player clearance

[`clearance.py`](clearance.py) checks the real walking player: the stock `WalkModel` square of half-size 0.28 m that stays aligned with the world axes (`WalkContacts.cs`, `Half`, at `a845ffa`). A parked car can face any way, so in the car frame the square turns with the car. Turned through every angle it fills a disc of radius 0.396 m, so "clear at any yaw" means at least 0.396 m from the obstacle. The square is also tested at 0°, 45° and 90° and in 5° steps. Obstacles are the stock parked box the walker collides with (half 0.915 × 2.12 m, `DriveModel` at `a845ffa`), the closed coachwork footprint and the door footprint padded by the stock `DoorSweepPad` 0.032 m. Every point keeps a 0.02 m reserve (design value). Points are also within the stock `Reach` of 1.35 m from the door point `CanEnterFrom` uses. Results are in [`clearance.json`](clearance.json); the plan proof is [`clearance.png`](clearance.png) (offline drawing).

![Plan: waiting and exit points with the door swept to 68° (left); wall 0.30 m from the box, door stops at 26°, right-side fallback (right)](clearance.png)

| Point (car frame x, z) | When | Clearance 0° / 45° / 90° / any yaw |
| --- | --- | ---: |
| Waiting (−1.60, −0.44) | before entry while the door opens; after exit while it closes | 0.039 / 0.090 / 0.039 / 0.021 m to the swept door and car |
| Exit (−1.34, 0.02) | start of the discrete seat change; where the player appears on exit, door at 68° | 0.087 / 0.029 / 0.087 / 0.024 m to the open door and car |
| Walk exit ↔ waiting | door held at 68° | 0.024 m any yaw |
| Fallback (1.331, 0) | right side, door closed, when the left side is blocked | 0.136 / 0.020 / 0.136 / 0.020 m |

- **The door never clips a waiting player.** Over 0–68° in 1° steps and every 5° of square yaw, the closest the padded door gets to the player at the waiting point is 0.021 m.
- **Swept door bounds (plan, car frame).** Unpadded x −1.790…−0.663, z −0.203…0.905; padded x −1.822…−0.631, z −0.235…0.937. The padded convex hull is in `contract.json` (`door_front_left.swept_bounds`).
- **Exit pocket.** Centres clear at any yaw with the door at 68° and within reach: 0.957 m², bounds x −2.265…−1.331, z −1.284…1.284.
- **Stock exit landing does not fit.** `WalkModel.TryExit` puts the player 0.72 m outside the box, at (−1.635, 0). With this door open the square touches the door at 45° (0.000 m) and the any-yaw disc overlaps it by 0.037 m. The saloon integration should land the player at the exit point above instead.
- **Blocked door.** A wall parallel to the left side, at a gap from the stock box side of: 0.30 m → door stops at 26° (2° steps, like `WalkDoors`); 0.50 m → 38°; 0.70 m → 50°; none of these has room for the any-yaw disc, so use the right-side fallback. 0.90 m → 66°, exit (−1.34, −0.01), waiting (−1.37, −0.55). 1.10 m and more → full 68° flow. The stock code already tries the passenger side when the driver's side fails; the saloon's right door does not open, so that is a discrete transfer with the door shut. If both sides are blocked there is no exit.
- **Ducking proxy (design measurement only).** The aperture runs from the sill at y 0.24 to the roof edge at 1.375 m, a clear height of 1.135 m. The walk model has no height test at the door, so this is not part of the plan check.

## Assembled car and study bake

Use the [assembled installer](../Assembled/README.md) for the player shell and detailed cabin. The following command reproduces the original stand-alone coachwork study.

[`install.py`](install.py) writes one new pack, `unity/Assets/PragueDrive/Resources/Car/Saloon.bytes`, with the shared PD01 writer. It edits no existing file, refuses to overwrite without `--force`, and `--check` only prints "example, not installed" and exits 0, because the shipped `Saloon.bytes` comes from `../Assembled/install.py` (#413). In a scratch output, the pine pack is 14 batches, 9,310 triangles and 80,671 bytes. Run `python3 unity/Tools/metadata.py` afterwards for the `.meta`.

## What it still needs

- Runtime: land the player at the contract's `exit_point_left` (not the stock 0.72 m landing) and wait at `waiting_point_left` while the door moves. A view that loads the pack, drives `doorFL` about the leaning axis (the GT swing uses a vertical axis) and applies the paint override to the door batches. The collider needs to include the open door, which reaches 0.89 m beyond the 0.90 m traffic half-width.
- The rear doors and the right front door are seams only. There is no hinge or check-strap geometry.
- The tyre is rigid: no sidewall bulge or contact flattening.
- Cabin interior (389–391) replaces the study's block seats and dashboard.
- Vehicle roll and pitch are ignored here; the stock `DoorLeanPad` adds to the door pad at runtime.
- Unity editor or player check: not run.

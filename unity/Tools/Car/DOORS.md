# GT doors

The bake cuts the two doors of the 1974 Vltava GT out of the coachwork from `src/coupe.js` and stores each one as a separate part, `doorL` and `doorR`. Each door turns about a vertical hinge at the foot of the A-pillar. [doors.mjs](doors.mjs) holds the outline, the cutting and the swing. [bake.py](bake.py) checks the result and writes [doors.json](doors.json). `GtView` drives the doors in the game through [GtDoorSwing.cs](../../Assets/PragueDrive/Runtime/GtDoorSwing.cs).

All figures come from the game model. The car is fictional, so none of them describes a real vehicle.

## What belongs to a door

The outline follows the shut lines that `src/coupe.js` already draws on the body:

- **Lower door.** The drawn seam (`SEAM`) runs from z −0.789 to +0.566 in Three.js metres. Its upper edge is a straight line 17 mm above the belt.
- **Window.** The window runs from the A-pillar line (`front(t)`) back to the centre of the divider between the door and quarter glass (`pillar(t)`), and up to the roof rail.

A primitive can belong to a door when it lies wholly more than 0.6 m outboard. On large shells that span the car, such as the enamel, each triangle is tested on its own and must lie more than 0.74 m outboard. The dashboard and seats stay on the body. The mirror stalk, housing, gasket and reflector are assigned together before the outline cuts. [door-aperture.mjs](door-aperture.mjs) identifies these pieces in the merged source geometry and replaces the solid cabin tub with a low footwell, seat cushions and sill returns.

| Moves with the door | Stays on the body |
| --- | --- |
| Outer skin and shoulder between the shut lines | A-pillar, roof, quarter panel, sill and coach stripes |
| Door glass, including the vent pane and its bar | Quarter glass and sail louvres |
| Belt moulding from the hinge line back | A 17 cm stub of the belt moulding ahead of the lower shut line, with the glass under it |
| Complete mirror assembly, outer handle and lock | Footwell, dashboard, seats, wheels, calipers, lamps, driver |
| Door card, top rail and inner pull | Rear of the card behind the shut line |
| The door half of each shut-line, frame and divider tube | The body half of the same tubes |

Tubes that lie on a shut line are cut lengthwise along their centre, leaving a half-round edge on both sides of the gap.

## Closed fit

A triangle that crosses the outline is cut along it. Normals, UVs and vertex colours are interpolated, so the copper gradient continues across the cut. `bake.py` checks that the split preserves each material's surface area and that each door carries all four mirror pieces. A door's transform equals the body's when it is shut, so the closed outer silhouette and paint are unchanged.

`GtView` copies the body's paint override to both doors. Each door renderer samples light and reflection probes at the centre of the body enamel's bounds, where the enamel samples them, so a shut door is lit like its frame.

Every batch outside the four body materials is byte-identical to the previous bake. That covers the lamps, headlamps, lettering, driver, wheels, calipers and contact shadow.

## Hinge and swing

| Item | Unity car frame (+X right, +Z forward) |
| --- | --- |
| Hinge axis | x = ±0.870 m, z = +0.881 m, vertical |
| Full opening | 60°, trailing edge outward |
| Setter | `GtView.SetDoor(bool right, float open)` with `open` from 0 (shut) to 1 (60°), independent per side |

The inner edge of the lower door tapers 0.09 m for each metre inboard of the hinge line. Without this bevel, a card cut square at the shut line passes through the quarter panel in the first degrees of opening (`doors.test.mjs`). `bake.py` sweeps every door vertex from 1° to 60° in 1° steps against the analytic outer skin. The deepest point stays 1.1 mm outside the skin.

## Opening envelope

These figures are for the right door. The left door is its mirror image. Outer reach is measured from the car's centreline. The body enamel is 0.909 m wide on each side at its widest, across the wheel arches.

| Opening | Outer reach | Rearmost point (z) | Foremost point (z) |
| --- | --- | --- | --- |
| 0° (mirror) | 1.033 m | −0.566 m | +0.858 m |
| 15° | 1.241 m | −0.550 m | +0.838 m |
| 30° | 1.590 m | −0.453 m | +0.820 m |
| 45° | 1.891 m | −0.265 m | +0.847 m |
| 60° | 2.121 m | +0.001 m | +0.912 m |

The door spans 0.280 m to 1.284 m above the road at every angle. At 60°, the mirror head swings 3 cm ahead of the hinge.

## Cost

The door bake went from 28 batches and 71,938 triangles to 36 batches and 77,497 triangles. The fitted front wells and cabin trim bring the current total to 77,541 triangles in the same 36 batches. Each door has four renderers for paint, chrome, trim and glass.

## Rebake

```sh
npm ci
python3 -m pip install playwright
python3 unity/Tools/Car/bake.py --chromium /path/to/chromium
```

Before the door change, this bake reproduced `Resources/Car/Vltava.bytes` byte for byte on Linux. `Lettering.png` rasterises its fonts differently between machines, so keep the committed texture unless the lettering itself changes. Until `Vltava.bytes` is rebaked, `GtView.HasDoors` is false and `SetDoor` stores the value without moving anything.

## Controls and sound

The [six-second door study](../../../docs/unity/Vltava-GT-door.mp4) isolates the moving door against a stationary Anděl scene. The camera is 4.47 m to the left and 3.68 m behind the car centre. The opening begins at 0.75 s and the door swings shut from 3.4 s. The offline render samples the same rates as `GtDoorMotion` at 30 Hz. Its 48 kHz stereo mix comes from the game code, with a 16 dB presentation gain and edge fades. No recorded effects were used. Map data © OpenStreetMap contributors, adapted terrain © ČÚZK, 2026.

```sh
dotnet run -c Release --project unity/Checks/GtDoors
dotnet run -c Release --project unity/Checks/Walking
dotnet run -c Release --project unity/Checks/GtDoorSound
dotnet run -c Release --project unity/Checks/Sound -- --gt-door-wav parked.wav
```

On foot, E holds the nearest door if there is at least 6° of space. The door closes when you leave. The sound follows the actual hinge, check strap and catch events. A partial last frame at the latch keeps the closing speed from the preceding swing. A pause, reversal or settled hold clears that history.

## Open points

- In the seat view, `GtView.SetSeat` hides the door panels along with the rest of the exterior, as `GtCabin` does for the body. The cockpit (`Cabin/Cockpit`) has no door of its own, so an open door does not show from the driver's seat.
- The cut ends of the door card and belt moulding are open, like every other tube end on the car. They are visible only with the door open.
- The swing is capped by the current walker, scenery, pedestrians and traffic. It closes immediately if space disappears. There is no physical push or damage response. F still switches between the seat and sidewalk immediately, followed on exit by a short swing when there is room.

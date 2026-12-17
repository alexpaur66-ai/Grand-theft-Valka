# ReverseView: an interior mirror for the crossover (tasks 377–379)

## In the game

[See the mirror in sun, rain and the Pod Děvínem garage](../../../../docs/unity/Crossover-mirror.jpg). These matched offline Vulkan images use the game’s camera and meshes. The comparison uses four samples per pixel. The Unity rear camera uses one.

Press **I** to toggle the live centre mirror from either car's driver's seat. The session toggle follows the selected car. The crossover keeps its static mirror finish in chase, photo and replay, and when the live view is off. Gloves still belong to the GT.

The 192 × 48 mm crossover mirror uses the glass plane to reflect the actual driver eye. The rear camera clips at that plane and keeps the crossover's real rear glass, pillars and bench. The existing URP single-camera pass hides the centre mirror's housing and face for the capture, then restores their renderer state. The rear view uses the scene's fog, weather and nearby lights, with the same shadow and post-processing budget as the GT pass. Both front wipers and the front pane remain in the main seat view. The rear pane has its regular tint.

The mirror fills a 28.91° × 8.29° rear field of view at 384 × 108. At the straight-ahead 16:9 seat pose the glass is fully visible. The assembly covers 6.94% of sampled frame rays and leaves all 1,298 cluster sample points visible. The glass and housing clear the wet screen by at least 5.9 mm outside the mount. Of 576 sampled reflection rays, 81.1% reach the rear window and the rest hit the cabin. The road first appears about 11.4 m beyond the back bumper on level ground. [Measured results](results.json) · [Sightline plot](sightline.png)

When the glass is visible and the live view is active, it refreshes up to 15 times a second. The optional pass adds a 384 × 108 target with 4 bytes of colour and at least 2 bytes of depth per pixel. The crossover releases the target backing on exit, swap, replay and toggle-off. An off-screen glance skips capture. A lost target, jump or failed request falls back to the static glass until a fresh capture is ready. The shipped graphics preset and the GT lens retain their existing settings.

```sh
dotnet run -c Release --project unity/Checks/Cabin
dotnet run -c Release --project unity/Tools/Cabin/ReverseView/fixture
dotnet run -c Release --project unity/Tools/Cabin/ReverseView/check -- --dump /tmp/reverse-view.json
python3 -B -m unittest discover -s unity/Tools/Cabin/ReverseView -p 'test_*.py'
```

The checks exercise the generated geometry, camera math and render-request lifecycle. The sightline plot uses the baked vehicle. Unity Roslyn compiled the project, and the visual comparison uses the game shaders in an offscreen Vulkan renderer. Live URP presentation and GPU timings remain for a native player run.

## Original proposal

The crossover has no interior mirror. From its seat the driver has no view behind:
the look-around is clamped to ±40° yaw, **B** is an exterior chase view, and the wing
mirrors use a static reflective material. The GT's live mirror ([CabinMirror](../../../Assets/PragueDrive/Cabin/CabinMirror.cs))
is limited to the GT (`PragueGame` passes `!Car.IsCrossover`; **I** in the crossover shows
"Gloves and live mirror are available in the GT").

This folder adds a centre mirror to the crossover and reuses the GT's live-mirror pipeline
for it. Base: main `5c8d8d5` (includes #278's crossover instruments). Nothing here changes a shared file;
[hooks.diff](hooks.diff) is the integration. Nothing ran in Unity.

## What it is

- **Geometry** ([Runtime/ReverseMirrorShape.cs](Runtime/ReverseMirrorShape.cs)): 220 × 60 mm glass in an
  eight-sided ebonite housing (12 mm rim, 26 mm deep), a 7 mm hexagonal stem and a 46 × 26 × 8 mm button
  on the inner face of the windscreen. 162 triangles (glass 96, housing 66). Original design.
- **Why on the glass:** the crossover's eye (`CrossoverCabin.Eye`, z = 0.247 m) is only 0.15 m behind
  the top of the windscreen. A roof-hung mirror sat 64° right of straight ahead and above the seat view
  (first try, discarded). Hung from the glass at (−0.080, 1.255, 0.505), it is 0.393 m from the eye.
- **Lens:** a true flat-mirror image. The camera sits at the driver's eye reflected in the glass plane
  (virtual eye (−0.095, 1.280, 0.897)), 29.75° × 9.96°, near plane 0.338 m (just short of the glass),
  384 × 126 image. Glass UVs are the projection of each vertex into that camera, on a 12 × 4 grid, so
  the image needs no flip and the rasteriser's interpolation stays within 0.198 px of the exact mapping.
  The centre reflection aims at the lower middle of the rear window (0, 1.12, −1.58).
- **Runtime** ([Runtime/CrossoverRearMirror.cs](Runtime/CrossoverRearMirror.cs)): builds both meshes once
  under the crossover's `cabin`, using the cockpit's own `ebonite` and `alloy` materials. With the live
  mirror on and the driver seated it adds the existing `CabinMirror`, configured with the lens above.
  Otherwise the glass keeps the satin `alloy` (reflection probe only): the low-cost fallback.
- **Pipeline reuse:** `CabinMirror` gains `Configure(face, position, rotation, fov, near, width, height)`;
  unconfigured it keeps the GT's exact lens (checked). Same 15 Hz single camera request, same hiding of
  the whole vehicle during capture, same failure fallback. No permanent camera: the camera exists only
  after the driver turns the live mirror on, and renders only while seated.

## Prototype measurements

| | |
|---|---|
| Rear view from the seat, before | none |
| Mirror image width 10 m behind the bumper | 6.57 m (−13.6° to +15.0° about straight back) |
| Nearest road in the game image | 5.55 m behind the rear bumper |
| Nearest road a real mirror would show here | 9.66 m (the tailgate and rear bench block lower rays) |
| Reflected rays: through the rear window / side glass / onto the cabin | 47.0 % / 21.0 % / 31.8 % |
| Sky above the horizon in the image | 8.3 % |
| Seat view (16:9, 68° vertical, 13° down) hidden by the mirror | 6.24 % of the frame, 11.05 % of the part that sees outside |
| #278 cluster points hidden by the mirror | 0 of 1,298 |
| Glass on screen by look yaw 0° / 10° / 20–40° | 47.9 % / 86.8 % / 100 % |
| Gap to the wet pane: housing and glass / button face | ≥ 5.9 mm / −0.2 to +1.8 mm (along +Z) |
| Wet-pane droplets drawn over the mirror | 0 of the mirror's vertices |
| Image mapping error | ≤ 0.198 px |
| Memory while on | 193,536 B colour + 96,768 B depth (GT: 156,672 B colour) |

**Reversing into the three parking places** (`ParkingPlaces.cs`; car centred across the place, rear
edge of the place sampled at 41 points):

| Place | Rear edge behind bumper at the final pose | In the mirror image at 0 / 2 / 4 m before the final pose |
|---|---|---|
| Radlická kerb (2.2 × 6.0 m) | 1.02 m | 0 / 0 / 100 % |
| Pod Děvínem kerb (2.2 × 6.0 m) | 1.02 m | 0 / 0 / 100 % |
| Ženské domovy SC03 (2.5 × 5.0 m) | 0.52 m | 0 / 0 / 0 % |

An interior mirror cannot show the last metres behind this car: no ray reaches the road closer than
5.55 m (game) or 9.66 m (real). It helps lining up and watching traffic; the final metre still needs the
exterior view, a parking aid or a live wing mirror. Aiming lower (0, 1.05, −1.58) brings the road to
3.93 m and shows all three rear edges 4 m before the final pose, but loses the horizon and 43.4 % of a real
mirror's rays would land on the cabin.

## Findings and limits

- **The game image sees through the car.** Like the GT, the whole vehicle is hidden for the capture, so
  31.8 % of the image shows street where a real mirror would show the cabin (seats, pillars, tailgate),
  and the road appears 4.1 m closer than it physically could. A static silhouette mask would fix this; not done.
- **Rain:** the mirror sits inside the wet pane (no droplets over it) and clear of the wiper sweep (the
  blades are outside the glass). The rear window has no rain layer, so the image is always dry. Not run in rain.
- **Looking around** turns the view, not the eye, so the reflection does not change. At rest only 47.9 % of
  the glass is on a 16:9 screen; a 10–20° glance shows all of it. The mirror still renders when off screen.
- Not compiled by Unity: `CrossoverRearMirror`, the patched `GtView` and `PragueGame`. The shim fixture
  compiles and runs the patched `CabinMirror` with `CrossoverRearMirror`; no frame was rendered.
- Not modelled: mirror dipping (night), adjustment, vibration, and the side mirrors.

## Audit tools

From the repository root with Python 3, NumPy, Pillow and .NET 8:

```sh
dotnet run -c Release --project unity/Tools/Cabin/ReverseView/check -- --dump /tmp/reverse-view.json
python3 -I unity/Tools/Cabin/ReverseView/reverse_view.py /tmp/reverse-view.json   # --write updates results.json (~12 s)
python3 -I unity/Tools/Cabin/ReverseView/sightline.py /tmp/reverse-view.json       # sightline.png
python3 -B -m unittest discover -s unity/Tools/Cabin/ReverseView -p 'test_*.py'      # 4 tests, ~14 s
```

The current build checks exercise the integrated runtime. [The original hooks](HOOKS.md) document the prototype's historical base.

```sh
dotnet run -c Release --project unity/Tools/Cabin/ReverseView/fixture
dotnet run -c Release --project unity/Checks/Cabin
python3 -B unity/Tools/metadata.py
```

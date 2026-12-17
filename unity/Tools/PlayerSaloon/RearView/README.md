# RearView: the saloon's interior mirror (tasks 434–436)

What the city saloon's interior mirror shows from the driver's eye, an aimed version of it, a compact lens for the existing live-mirror pass and an installer. Pinned inputs: the cabin from [PR #311](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/311) at head `4001b7a` (eye, mirror case and glass, sun visors, seats) on the #280 body (digest `be67e1f7…`, the body #308 at `2cbda45` builds on), and the crossover live mirror from #296, which is on main (`CabinMirror.cs`, `ReverseMirrorShape.cs`). Base: main `bc47eca`. Nothing here ran in Unity.

![Mirror images: as built, aimed with a car 8 m behind, aimed at a garage wall](views.png)

`views.png` is a flat-shaded offline render through each lens (`raster.py` from #311, perpendicular near plane instead of the oblique clip, no textures or lighting). It is the camera image; the glass UVs place it so the driver's left shows on the glass's left end.

## Findings

**As committed in #311 the mirror shows only the cabin.** Its glass faces straight back (−Z) while the eye sits 0.38 m to the left, so the reflection looks up and across the car (lens forward `(0.66, 0.26, −0.70)`). Of 1,280 image rays, 100% hit the headliner, right-hand pillar or passenger sun visor; none reaches the back window.

**Aimed version** (this packet's design): the glass is turned so the centre reflection passes through the middle of the back window (aim point `(0, 1.23, −1.18)`; back-glass centroid measured from the pinned body at x 0.00, z −1.18), and the head sits 20 mm further back so the turned case clears the windscreen.

| | Result ([results.json](results.json)) |
| --- | --- |
| Image | 384 × 106, 21.50° × 6.00°, near 0.493 m, oblique clip 3 mm behind the silvering |
| Rays: car parts / through back window / side glass | 0% / 100% / 0% |
| Sky in the image | 25% |
| Nearest road visible | 13.3 m behind the rear bumper (−2.131 m) |
| Car 1.7 m wide following in the same lane: share of image at 2 / 5 / 10 / 20 / 40 m gap | 89 / 53 / 31 / 11 / 2.8 % |
| Car in the next lane on the driver's side (x −3 m) | 0 at 2 m, 7% at 5 m, 18% at 10 m, 14% at 20 m |
| Garage wall 0.30 m behind the bumper | fills 100% of the image; 3.33 m from the camera, well beyond the 0.493 m near plane |
| UV interpolation error on the 12 × 4 glass grid | ≤ 0.116 px |
| Turned case to the body (windscreen) / to the cabin | 11.0 mm / 67.5 mm |
| #311 stalk end to the new case back | 22.7 mm: the stalk needs re-pointing |

Tuning by aim height (32 × 10 rays, aim x 0, z −1.18): y 1.20 shows no sky and road from 10.3 m; y 1.26 is 45% sky and road from 20 m; y 1.30 shows 12% cabin. 1.23 is the compromise chosen; it is a design value, not a measurement.

**Glass on screen from the seat** (#311 seat camera, 68° vertical FOV, 8° down; share of the 65 glass grid points inside the frame and not hidden; nothing in the cabin hides them):

| Look yaw | 0° | 10° | 20–40° |
| --- | ---: | ---: | ---: |
| 4:3 | 26% | 69% | 100% |
| 16:9 | 62% | 100% | 100% |
| 21:9 | 92% | 100% | 100% |

The mirror sits on the car's centre line, 44° right of the driver's straight-ahead view, so at rest it is cut by the right edge of a 16:9 or 4:3 frame (as built: 75% and 28%). A 10° glance (16:9) or 20° glance (4:3) shows all of it. Getting it fully on screen at rest would mean moving the mirror or the eye, which #311 asked to keep stable; not done. The existing pass already skips captures while the glass is outside the frame.

**Orientation:** a point 1.5 m to the driver's left and 12 m back maps to image u 0.77; the glass vertex with that UV is on the glass's left end (x −0.067), so the image is not flipped (camera right is world −X when looking back).

## Run

```sh
python3 -I -B -m unittest discover -s unity/Tools/PlayerSaloon/RearView -p 'test_*.py'   # 9 tests, ~10 s
python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py --check      # ~12 s; --write refreshes results.json
python3 -B unity/Tools/PlayerSaloon/RearView/rear_view.py --views /tmp/views.png
```

NumPy, Shapely (the Fleet coach module) and Pillow. `rear_view.py` reads the #311 files from git at `4001b7a` and checks their SHA-256 (`pinned.py`); in a clone without that commit, `git fetch origin 4001b7a` first. Without it the result test skips; the lens and installer tests still run.

.NET 8, against a scratch copy with the installer applied:

```sh
python3 -B unity/Tools/PlayerSaloon/RearView/install.py --apply --root /tmp/scratch
dotnet run -c Release --project unity/Tools/PlayerSaloon/RearView/Check -p:UnityRoot=/tmp/scratch/unity
dotnet run -c Release --project unity/Tools/PlayerSaloon/RearView/Check -p:UnityRoot=/tmp/scratch/unity -- --dump lens_cs.json
```

## Files

- `lens.py`: NumPy twin of the C# lens. `Runtime/PlanarMirrorLens.cs`: the lens (pure `System.Numerics`, same construction as `ReverseMirrorShape`) plus `SaloonRearLens`, the saloon instance, and its glass (96 triangles, projective UVs) and case (12 triangles, #311's 230 × 64 × 26 mm box turned with the glass). This is the glass-only bake: built in code like the crossover mirror, no new pack.
- `Runtime/SaloonRearMirror.cs`: adapter like `CrossoverRearMirror`. Builds the head under the saloon cabin with the #311 Trim and Mirror materials and, only when the driver turns the live view on, adds the existing `CabinMirror` configured with the saloon lens.
- `install.py`: copies the two runtime files into `unity/Assets/PragueDrive/Cabin/` and makes four anchored edits to `CabinMirror.cs` (a `ConfigureLens` method and a `lens` branch in `Prepare`; `lens` is null for the GT and crossover) plus one `<Compile>` line in each check project that compiles `CabinMirror.cs`. Exact match counts, dry run by default, refuses a second run, CRLF and overwrites.
- `Check/`: .NET check, `lens_cs.json`: its lens dump, `results.json`, `views.png`, tests.

## Checks run

- 9 Python tests pass (C# and NumPy lens agree within 2e-6 on normal, virtual eye, forward, clip plane and all 65 glass UVs; FOV within 0.001°).
- Saloon check on a scratch copy with the installer applied: all assertions pass (229 counted, including those inside the render callbacks): lens position, aim, FOV, near and clip; orientation; static finish when off with no camera component; off-screen glass allocates nothing; 15 Hz throttle; 0 B over 100 warm captures; inactive (replay, chase, pause, swap) restores the static glass and releases the target; an interrupted capture restores, then releases; a failed capture falls back.
- Same scratch copy: `unity/Checks/Cabin` (9 PASS lines, as on unpatched main) and `Tools/Cabin/ReverseView/fixture` (crossover lens, clip, lifecycle, allocations) still pass, so the GT and crossover paths are unchanged.
- Installer on the scratch copy: `git diff --check` clean; 3 files changed, 23 insertions, 3 deletions; second run refused. `metadata.py`: 0 GUIDs added on this branch.

## Not done / still needed

- Unity editor or player: not run. Real URP frames, GPU cost and the oblique clip on hardware are unverified.
- Integration: hide #311's interior mirror glass and case (the `Mirror` batch also holds the door-mirror glass; keep those) and re-point #311's stalk to the new case back (22.7 mm). The door mirrors and paint are untouched.
- The car does not exist in the game yet; the call site (`SaloonRearMirror.Attach` and `UpdateView` once per LateUpdate from the seat view) follows the crossover's and depends on the saloon integration (#305, #308, #311).
- The back window has no rain layer, as for the crossover; the night dip, adjustment and vibration are not modelled.
- The 21.5° horizontal field is set by #311's 216 mm glass at 0.56 m from the eye; a wider view needs larger glass.

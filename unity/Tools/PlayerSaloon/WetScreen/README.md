# Saloon wet screen and wipers (tasks 428–430)

Rain on the player saloon's windscreen: two tandem wiper linkages fitted to the real #308 windscreen, a seat-only wet screen for the existing rain shader, a separate pack with the four moving parts, a C# pose table and a wet-state binding. The crank is the shared `WiperDrive`; the glass is `PragueRainGlass.hlsl` with a third arc set. Nothing here is applied to the game: `install.py` is a tested, anchored handoff.

![Seat view from the #311 eye: no wiper after 6 s, mid stroke, just after the first stroke](rain-demo.jpg)

The image is a flat-shaded software render (`rain_demo.py`), 256 × 144 per panel, from the #311 eye with the production rain mapping ported in `unity/Tools/RainGlass/rainglass.py`. It is not a Unity frame.

## Pinned sources

| | Commit | Used for |
| --- | --- | --- |
| #308 Coachwork | `2cbda45` (contract v3) | windscreen glass, body, door closed |
| #311 Cabin | `4001b7a` | eye (−0.38, 1.13, −0.02), 8° down, dash, wheel at ±540° |

`pinned.py` reads both trees with `git archive` into a cache folder (shared tools such as Fleet and Smichov are linked from the checkout); their branches are not touched. Once both land on main, the working-tree copies are used. If Astra's opaque-gauge-glass fix lands on #311 or main, it does not affect this packet: glass from the cabin (`kind == 1`) is never used as an occluder here.

## Run

From the repository root, Python 3 with NumPy, Shapely and Pillow (as for PlayerCar), and .NET 8 for the check:

```sh
git fetch origin 2cbda4508690eab20292ef24168eb5029263ac71 4001b7a55ba7cc46e4e09fb71337722cfaeebdf3
python3 -B unity/Tools/PlayerSaloon/WetScreen/wetscreen.py            # layout.json, SaloonWipers.cs, SaloonWet.bytes (~45 s)
python3 -B unity/Tools/PlayerSaloon/WetScreen/wetscreen.py --check
python3 -B unity/Tools/PlayerSaloon/WetScreen/rain_demo.py            # rain-demo.json and rain-demo.jpg
python3 -B -m unittest discover -s unity/Tools/PlayerSaloon/WetScreen -p 'test_*.py'
dotnet run -c Release --project unity/Tools/PlayerSaloon/WetScreen/Check
python3 -B unity/Tools/PlayerSaloon/WetScreen/install.py              # dry run; --apply --root <unity dir> to install
```

## Windscreen

The glass is the seven-row, 13-column bowed grid that `city_saloon.py` builds (rows at v = .035 … .965 between the cowl at z 0.95 and the header at z 0.30). `wetscreen.py` rebuilds it from the same formulas and checks every vertex against the built Coachwork `Glass` batch: largest difference 1e-7 m. Area inside the pane edges: 1.136 m². The crossover's `Pane`, fit, part shapes and seat-view helpers (`unity/Tools/PlayerCar/WetCabin/wetcabin.py`) are reused unchanged.

## Result (design values from a deterministic search, not measurements of any car)

| | Driver | Passenger |
| --- | ---: | ---: |
| Pivot (car frame, m) | (−0.075, 0.902, 0.905) | (0.600, 0.894, 0.898) |
| Sweep | 110° | 90° |
| Arm (pivot to hinge) | 0.38 m | 0.38 m |
| Blade | 0.52 m | 0.52 m |
| Share of pane swept | 33.6 % | 27.7 % |

Together 61.3 % of the pane. The straight-ahead seat ray from the #311 eye meets the glass 0.80 m away at pane (x −0.380, s 0.225), inside the driver's arc. The fit's search ranges are those of the crossover tool; the passenger pivot sits at the top of its range (0.60 m).

### Full range against body, cowl, header, dash and eye (`layout.json` → `clearance`)

Both linkages at 101 sweep samples each, body and door from #308, cabin from #311:

- No arm or blade vertex is inside the glass at any sample; the straight lip never cuts the crown and hovers at most 7.1 mm (the GT check allows 28 mm).
- Smallest gaps to the body: cowl 26.3 mm (the rubber spindle socket sits on the cowl by design and is excluded), header 82.7 mm, A-pillars 58.3 mm.
- Nearest cabin vertex 24.3 mm (the glass lies between), nearest point to the eye 0.503 m.
- The two linkages stay ≥ 35 mm apart in the pane.

### Seat view (`layout.json` → `seat`)

Rays from the #311 eye to 2 cm cells of the pane, against the opaque #308 body and #311 cabin, with the #311 wheel at nine angles from −540° to +540°, `CabinLook` yaw at −limit/0/+limit and pitch −8°/+5° (the limits read from `CabinLook.cs`), at 16:9, 4:3 and 21:9: 162 poses.

- The straight-ahead sightline is never hidden.
- 51.1–76.1 % of the glass in view is swept; worst pose 4:3, yaw −40°, pitch −8°, wheel −540°.
- 22.6 % of the parked linkage vertices are hidden from the eye by the bonnet, cowl or dash, so most of the parked blades stay visible low in the screen, as on the crossover.
- Seat look in the current code is a mouse drag (`DriveCamera.cs` calls `CabinLook.Step` with the left button); no keyboard look binding was found. The poses above cover the full `CabinLook` range, which bounds any input that drives it.

### Rain mapping (`rain-demo.json`)

Python port of the shader at rain 0.8, crank stepped at 60 Hz, saloon arc constants substituted for the crossover set (what the installed shader does when `_PragueRainWipe.w` is 2). Share of the 0.5 × 0.24 m sightline patch (30,000 cells of 2 mm) with water above 0.05:

| | Wet share |
| --- | ---: |
| Same patch, 6 s of rain, no blade (control) | 2.10 % |
| Just after the first stroke | 0.45 % |
| Steady rain, mean over 4–8 s | 0.52 % |
| Unswept glass, same frames | 2.02 % |

With rain 0 every output is exactly zero (shader `rain == 0` path).

### Crank, binding and allocation (`Check/`, .NET 8, 12 pass)

`SaloonWetScreen.cs` is pure System.Numerics. It wraps `WiperDrive` and `SaloonWipers` and returns the two shader vectors with flag 2. Checked with the production `WiperDrive.cs`:

- sweep clamped to 0…1; poses continuous (hinge ≤ 0.37 mm per 1/2000 sweep), unit quaternions;
- dry and drizzle below 0.02: never moves, never binds the shader (zero-rain fallback);
- rain 0.8: full range, 8 strokes in 10 s; out of the seat the block is cleared;
- vehicle swap (`restart`) mid-stroke parks and forgets earlier strokes; a backwards drive clock resets too;
- same sweep at 30, 60 and 144 Hz at 6 s (0.4760);
- 0 B allocated over 100,000 frames.

## Pack

`SaloonWet.bytes` (PD01, 4,109 bytes, 5 batches, 424 triangles): `spindleL`, `spindleR` (origin at the pivot, +Y along the arm, +Z off the glass) and `bladeL`, `bladeR` (origin at the hinge, +Y along the blade), the same original part shapes as the crossover linkages; and `wetScreen`, the forward glass 0.5 mm inside, alpha 0, with pane (x, s) metres in UV0. Attach the four mounts under the saloon body and set them from `SaloonWipers.Pose`, as `CrossoverCabin.PlaceWipers` does.

## Integration (`install.py`, not applied)

Dry run by default; 12 anchors, each must match exactly once; LF only; a second run is refused:

- `PragueRainGlass.hlsl`: adds `RG_SALOON_*` constants after the crossover arc, a `saloon` flag (`_PragueRainWipe.w > 1.5`) and a third choice in the seven arc ternaries. GT (w 0) and crossover (w 1) take the same branches as before.
- `unity/Checks/Cabin/Cabin.csproj`: compiles `SaloonWipers.cs` and `SaloonWetScreen.cs`.
- New files: `Assets/PragueDrive/Cabin/SaloonWipers.cs`, `Assets/PragueDrive/Cabin/SaloonWetScreen.cs`, `Assets/PragueDrive/Resources/Car/SaloonWet.bytes`.

Tried on a scratch worktree of `bc47eca`: applied cleanly, `git diff --check` clean, second run refused, `metadata.py --write` added 3 GUIDs and its check then passed, `unity/Checks/Cabin` exits 0, RainGlass tests 27/27 and WetCabin tests 9/9 pass.

## Still needed

- A saloon seat view in Unity: there is no `SaloonCabin` yet. It must call `SaloonWetScreen.Step` with the shared rain, drive time and speed, pass `restart` on F5 and resets, copy `Uniforms` into the wet screen's property block, and move the four mounts when `PoseChanged()`.
- Exterior: the #308 body glass keeps its own material; rain on the exterior screen and the moving arms seen from outside need the same mounts on the exterior model.
- The shader edit is not compiled and no Unity editor or player was run. Rendering numbers are from the Python port.
- Blade, arm and socket shapes are the crossover's original parts; a period saloon would likely have narrower, more upright arms. Not modelled: washer jets, blade chatter, the rear screen.

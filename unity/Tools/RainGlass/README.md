# Rain on the GT windscreen (tasks 191–193)

An offline study and a shader include for water on the GT's own windscreen, seen from the driver's seat. Nothing here is wired into the game. [RainGlass.hlsl](RainGlass.hlsl) is original code. [rainglass.py](rainglass.py) mirrors it in float32 and reads its constants from the HLSL, so both use one set of numbers. [test_rainglass.py](test_rainglass.py) holds the checks.

```sh
python3 -I -m unittest discover -s unity/Tools/RainGlass -p 'test_*.py'   # 17 tests
python3 -I unity/Tools/RainGlass/rainglass.py --check
python3 -I unity/Tools/RainGlass/rainglass.py --preview /tmp/rain.png     # flat coverage map, do not commit
```

Needs Python 3 and NumPy (Pillow only for `--preview`). Tested with NumPy 2.5.3. No Unity editor, player or shader compiler was available, so the HLSL has **not** been compiled. Treat the first Unity import as the compile check.

## What is there today

- The glass is the `lens` grid in [Tools/Cabin/bake.py](../Cabin/bake.py), drawn by `PragueSurface.shader` in its glass branch (`_Mode == 2`). The lens batch also holds the dial and radio lenses, so they share one renderer and material.
- The baked grid lies exactly on `WiperDrive.Pane`: the check finds the 299 grid points at most 0.0006 mm off it in float32. So pane coordinates (X across, S up the rake, metres) can be recovered from the object-space position. The shader does that and ignores any pixel more than 6 mm off the windscreen, which keeps the dials dry.
- [WindscreenWater.cs](../../Assets/PragueDrive/Cabin/WindscreenWater.cs) draws 1,900 small domes as one mesh: 17,100 vertices and 15,200 triangles. Every seat frame in rain, the CPU walks all 1,900 sites and uploads 68,400 bytes of vertex colour. Drops do not move, and there is no runoff or film.

## Four options on this glass

| Option | Where | Cost per frame | Behaviour |
|---|---|---|---|
| A. Current mesh (control) | `WindscreenWater.cs` | 1,900-site CPU loop, 68,400 B colour upload, 15,200 extra transparent triangles | Static drops, cleared by the blade's swept interval. Upper-bound coverage 1.22 % of the pane |
| B. Moving droplets | `RainGlassEvaluate`, drop block | No CPU work, no vertices. Per windscreen pixel: 5 arithmetic hashes, 2 `atan2`, 2 `acos` (shared with C and D) | 1.20 % coverage at rain 0.8 in the mirror, close to A. Above 8 m/s drops creep up the rake |
| C. Thin runoff | runoff block | 1 hash, 1 `sin` | Rivulets 2.2 mm wide down the rake below 3 m/s, about four in ten 43 mm columns. Off when driving |
| D. Damp trailing wipe | film term | 1 `exp` | A film right behind each blade pass, fading with a 0.45 s time constant |

Suggestion: try B and D in place of A on the target machine, with C on. A's frame time is known. Compare it with B to D in the player before removing A. Nothing in the include needs a new keyword, so it adds **zero shader variants**. It uses no textures, no loops, no derivatives and no render targets. Target shader model 3.5, the same as `PragueSurface.shader`.

### What is measured and what is assumed

- **Measured or exact:** pane mapping round trip (largest error 0.006 mm over the pane at 4 mm steps). Wipe timing against a port of `WiperDrive.Step` at 10, 60 and 144 Hz: for 400 random points per blade, the shader's time since the last pass agrees with the stepped wipers' cleared interval within one frame. Drop timing constants (0.12 s + 2.6 s delay, 1.3–4.8 s life, 0.8–2.9 mm radius) come from `WindscreenWater.cs`. Blade pivots, reach and 105°/90° travel come from `WiperDrive.cs`. The tests check these source lines, so a change there fails the test.
- **Assumed (labelled `assumed` in the HLSL):** creep rate 2.2 mm/s per m/s above 8 m/s, the rivulet speed (35 mm/s), width, spacing and 30 s cycle on unswept glass, the 0.45 s film decay and the colour weights in `RainGlassApply`. These are starting values to tune by eye.

## Checks in the tests

- Dry control: with rain 0 the include returns the window colour and alpha unchanged (the mirror returns the same arrays). `RainGlassApply` starts with `if (_PragueRainGlass.x <= 0) return;`. The same holds at night light levels.
- Wet night stays bounded: on a 0.01 window with 0.02 reflections, colour stays at most 0.52 and alpha at most 0.45.
- Freshly wiped glass (younger than 0.12 s) shows no drop and no rivulet, and its film is above 0.7.
- The film decays monotonically after a pass.
- Same inputs give identical output. The per-cell hash passes a 10-bin chi-square test for five salts, and two salts are uncorrelated.
- Each drop stays inside its 12 mm cell, so one cell lookup per pixel is enough.
- Creep is a pure shift up the rake on unswept glass.
- Runoff appears when stopped and not at 5 m/s.
- Budget: no texture sample, keyword, loop or derivative. Two blade tests, one `sin` and one `exp` per pixel. Two global `float4` uniforms.

## Integration (for the integrator, not done here)

1. Copy `RainGlass.hlsl` to `unity/Assets/PragueDrive/Resources/Shaders/` and run `python3 unity/Tools/metadata.py` for its `.meta`.
2. In `PragueSurface.shader`, Properties block, after `_Contact`:
   ```
   [HideInInspector] _RainGlassTarget("Windscreen rain", Float) = 0
   ```
   and in `CBUFFER_START(UnityPerMaterial)`, change `float _Finish, _ProbePass;` to `float _Finish, _ProbePass, _RainGlassTarget;`.
3. In the Forward pass, after `#include "PragueRoom.hlsl"`, add `#include "RainGlass.hlsl"`.
4. In the `_Mode == 2` branch, between `half alpha = saturate(opacity * (1.30 + .88 * grazing));` and its `return`, add:
   ```hlsl
   if (_RainGlassTarget > .5) RainGlassApply(window, alpha, env, TransformWorldToObject(pos));
   ```
   This changes only the cabin lens material. Other glass, including traffic windscreens, keeps the current code path.
5. In `GtCabin.Wipe()`, where the lens renderer is found, give it its own material once: `glass.sharedMaterial = new Material(glass.sharedMaterial) { name = "GT windscreen" }; glass.sharedMaterial.SetFloat("_RainGlassTarget", 1);` (destroy it in `OnDestroy`). The `MeshLibrary` cache is shared, so do not set the flag on the cached material.
6. `WiperDrive` needs the start times of the current and previous strokes. When `moving` becomes true, record `start = Time - elapsed` and keep the previous one. Then each seat frame:
   ```csharp
   Shader.SetGlobalVector("_PragueRainWipe", new Vector4(start, previousStart, WiperDrive.Stroke, 0));
   ```
   Use −1000 for a start that has not happened. On reset, set both to −1000.
7. In `PragueGame`, next to `gt.SetRain(rain, DriveTime);`:
   ```csharp
   Shader.SetGlobalVector("_PragueRainGlass", new Vector4(InSeat ? rain : 0, Mathf.Abs(Car.Speed), DriveTime, 0));
   ```
   `Car.Speed` is ground speed. Wind is ignored. Pausing stops `DriveTime`, so drops, rivulets and film freeze with the wipers.
8. To compare with option A, keep `WindscreenWater` and set `_RainGlassTarget` to 0, then 1 with the mesh hidden.

## Source review

Two open GitHub projects were reviewed at page level (README, file list, licence, latest commit). No code was executed, and nothing was copied. Details and pinned commits are in [sources.csv](sources.csv).

- **atg-simulator/realtimedynamicwindshieldwaterfx** at `ec01ec6` (2021-01-15). MIT code. It needs the Shader Forge editor plugin and records CPU spheres with a second camera, then projects them onto the glass. That adds a camera and a render target, which this project avoids. Archived by its owner on 2026-04-01.
- **smkplus/RainDrop** at `f1c6f73` (2019-03-04). MIT code. It includes an image-effect script, which suggests a screen effect. The brief rules out whole-screen effects. Its texture, model and material folders were not reviewed, so their licence is unknown.

Neither fits better than per-pixel math on the existing glass, so neither is used.

## Open limits

- The HLSL has not been compiled by Unity or by any shader compiler. A typo would show on first import.
- Nothing was rendered in Unity, so the look, the colour weights and the cost on the target GPU are unverified. The mirror only shows coverage.
- Drops have no refraction of the street behind them. They tint towards the existing reflection, like option A.
- Runoff ignores the car's slope and wind.
- `TransformWorldToObject` in the fragment uses the renderer's object matrix. The windscreen does not move relative to the cabin, so this holds for the GT cabin only.

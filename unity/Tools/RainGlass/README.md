# Rain on the GT windscreen (tasks 191–193)

Water on the GT's own windscreen, seen from the driver's seat. The shader include is [PragueRainGlass.hlsl](../../Assets/PragueDrive/Resources/Shaders/PragueRainGlass.hlsl), original code, spliced into the glass branch of `PragueSurface.shader` (tasks 218–220). It stays dark until the cabin publishes two global vectors, so the game looks the same until the C# hooks below land. [rainglass.py](rainglass.py) mirrors the include in float32 and reads its constants from that file, so there is one source of numbers. [test_rainglass.py](test_rainglass.py) holds the checks.

```sh
python3 -I -m unittest discover -s unity/Tools/RainGlass -p 'test_*.py'   # 24 tests
python3 -I unity/Tools/RainGlass/rainglass.py --check
python3 -I unity/Tools/RainGlass/rainglass.py --preview /tmp/rain.png     # flat coverage map, do not commit
```

Needs Python 3 and NumPy (Pillow only for `--preview`). Tested with NumPy 2.5.3. No Unity editor, player or shader compiler was available, so neither the include nor the edited `PragueSurface.shader` has been compiled. Treat the first Unity import as the compile check.

## What is there today

- The glass is the `lens` grid in [Tools/Cabin/bake.py](../Cabin/bake.py), drawn by `PragueSurface.shader` in its glass branch (`_Mode == 2`). The lens batch also holds the dial and radio lenses, so they share one renderer and material.
- The baked grid lies exactly on `WiperDrive.Pane`: the check finds the 299 grid points at most 0.0006 mm off it in float32. So pane coordinates (X across, S up the rake, metres) can be recovered from the object-space position. The shader does that and ignores any pixel more than 6 mm off the windscreen, which keeps the dials dry.
- [WindscreenWater.cs](../../Assets/PragueDrive/Cabin/WindscreenWater.cs) draws 1,900 small domes as one mesh: 17,100 vertices and 15,200 triangles. Every seat frame in rain, the CPU walks all 1,900 sites and uploads 68,400 bytes of vertex colour. Drops do not move, and there is no runoff or film.

## Four options on this glass

| Option | Where | Cost per frame | Behaviour |
|---|---|---|---|
| A. Current mesh (control) | `WindscreenWater.cs` | 1,900-site CPU loop, 68,400 B colour upload, 15,200 extra transparent triangles | Static drops, cleared by the blade's swept interval. Upper-bound coverage 1.22 % of the pane |
| B. Moving droplets | `RainGlassEvaluate`, drop block | No CPU work beyond one float, no vertices. Per windscreen pixel: 5 arithmetic hashes, 2 `atan2`, 2 `acos` (shared with C and D) | 1.22 % coverage at rain 0.8 in the mirror, close to A. Above 8 m/s drops creep up the rake |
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

## In the shader (done in tasks 218–220)

- `Resources/Shaders/PragueRainGlass.hlsl` (with its `.meta`) is the only copy. It is included once in the Forward pass, after `PragueRoom.hlsl`.
- In the `_Mode == 2` branch, after `alpha` and before the `return`:
  ```hlsl
  UNITY_BRANCH if (_PragueRainGlass.x > 0 && _Finish == 0)
      RainGlassApply(window, alpha, env, TransformWorldToObject(pos), TransformWorldToObjectNormal(input.normalWS));
  ```
  No new material property, keyword or variant. The cabin lens is plain glass (`_Finish` 0, item `lens` in `Tools/Cabin/forms.py`); traffic and GT body glass is 12 and never enters. Other packs may share the plain-glass material, so the include also requires the object-space point within 6 mm of the windscreen surface and a normal within about 25° of its rake (`RainGlassFacing`). Dials and the radio lens fail the first test.
- Coordinate frame: `MeshLibrary` loads the cockpit with every child at the identity, and `Tools/Cabin/forms.py` writes positions in metres (`* .001`). So object space is the bake frame of `WiperDrive.Pane`, the frame the current water mesh uses when it parents to the cabin with no offset.
- Shader target 3.5 is unchanged. Wet cost is gated by one uniform branch, so dry frames skip the whole block.

### Codex finding: unswept glass froze

Outside both blades the wipe age is always 1000, so the old drop lifecycle and creep never changed. Now:

- The drop clock is the wipe age on swept glass and drive time on unswept glass, so drops there form and fade.
- Each new drop in a cell takes a fresh size and presence (`h0` and `h3` salted by the drop cycle, 64 cycles before a repeat), so a long dry stretch does not loop one pattern.
- Creep is a distance integrated on the CPU and passed in `_PragueRainGlass.w`. The old `speed × min(age, 8)` jumped whenever speed changed and stopped after 8 s. Hash rows repeat every 128 cells (1.536 m, taller than the pane), so wrapping the distance by 1.536 m moves no drop.
- Tests: `test_unswept_glass_changes_at_same_speed` (two times at 0 and 12 m/s), `test_drop_cycles_reshuffle`, `test_speed_change_does_not_jump`, `test_creep_wrap_is_seamless`, `test_long_drive_time` (a day of drive time in float32), `test_wired_into_glass_branch`, `test_facing_matches_baked_lens`.

## Hooks for the integrator (C#, not done here)

GT scripts are outside this task. Until these land, both vectors are zero and the glass renders exactly as before.

1. `WiperDrive` needs the start times of the current and previous strokes. When `moving` becomes true, record `start = Time - elapsed` and keep the previous one. Then each seat frame:
   ```csharp
   Shader.SetGlobalVector("_PragueRainWipe", new Vector4(start, previousStart, WiperDrive.Stroke, 0));
   ```
   Use −1000 for a start that has not happened. On reset, set both to −1000.
2. In `PragueGame`, next to `gt.SetRain(rain, DriveTime);`, integrate the creep distance and publish:
   ```csharp
   creep = (creep + .0022f * Mathf.Max(0, Mathf.Abs(Car.Speed) - 8) * dt) % 1.536f;
   Shader.SetGlobalVector("_PragueRainGlass", new Vector4(InSeat ? rain : 0, Mathf.Abs(Car.Speed), DriveTime, creep));
   ```
   `dt` is the drive-time step of that frame (zero when paused). `Car.Speed` is ground speed; wind is ignored. Pausing stops `DriveTime` and the creep, so drops, rivulets and film freeze with the wipers. The constants match `RG_CREEP_RATE`, `RG_CREEP_START` and `RG_CREEP_WRAP`; `creep_step` in the mirror is the same accumulator.
3. Leaving the seat or a dry day: publish rain 0. That returns before any work.
4. To compare with the current mesh (option A), keep `WindscreenWater` and publish rain 0 to the shader, then hide the mesh and publish the real rain.

## Source review

Two open GitHub projects were reviewed at page level (README, file list, licence, latest commit). No code was executed, and nothing was copied. Details and pinned commits are in [sources.csv](sources.csv).

- **atg-simulator/realtimedynamicwindshieldwaterfx** at `ec01ec6` (2021-01-15). MIT code. It needs the Shader Forge editor plugin and records CPU spheres with a second camera, then projects them onto the glass. That adds a camera and a render target, which this project avoids. Archived by its owner on 2026-04-01.
- **smkplus/RainDrop** at `f1c6f73` (2019-03-04). MIT code. It includes an image-effect script, which suggests a screen effect. The brief rules out whole-screen effects. Its texture, model and material folders were not reviewed, so their licence is unknown.

Neither fits better than per-pixel math on the existing glass, so neither is used.

## Open limits

- Neither file has been compiled by Unity or by any shader compiler. A typo would show on first import.
- Drive time is a float: at a day of driving its step is about 8 ms. Drops still form and change (tested), but the integrator may prefer to wrap `DriveTime` for the shader.
- Nothing was rendered in Unity, so the look, the colour weights and the cost on the target GPU are unverified. The mirror only shows coverage.
- Drops have no refraction of the street behind them. They tint towards the existing reflection, like option A.
- Runoff ignores the car's slope and wind.
- `TransformWorldToObject` in the fragment uses the renderer's object matrix. The windscreen does not move relative to the cabin, so this holds for the GT cabin only.

# ValleyView: the dusk seam behind Na Konvářce (tasks 422–424)

At blue hour, looking out of the Na Konvářce flat window, you see squared dark shapes high above a flat pale strip in the distance. This packet finds out what those are, measures where the defect is, and proposes a one-line shader fix. The fix is not applied.

![Offline comparison](views.jpg)

Rows from top to bottom: flat window, garden below the window, hill road. Columns from left to right: afternoon, overcast, blue hour stock, blue hour with the fix. Bearings 30–100° clockwise from north, pitch +4.5° to −9°. These are offline NumPy renders, not Unity frames (see Limits).

## What the shapes are (measured from installed data)

Rays were cast from the window eye (Hill flat local (−3.392, 1.62, 1.20), 0.4 m outside the clipped street wall, district (3.25, 62.10, −2085.26)) through every static pack the street loads (`Tools/PhotoWalk/world.py`, 2,562,836 triangles). The layers from top to bottom are:

| Pitch on bearing 62° | Drawn by | What it is |
| --- | --- | --- |
| +1.3° to +0.15° | `PragueSky.shader` `EasternSkyline()` | Grand Hotel Prague Towers slabs (`Horizon/TOWERS.md`). These are the **squared dark shapes**. Body = haze × (.24, .33, .45). On bearing ≈ 99° the Pankrác group plays the same role. |
| +0.1° to −4.9° | `Terrace()` 1620 / 1390 / 1150 m layers | Painted valley housing from `ValleyAtlas.png`. |
| −4.9° to −5.0° | `edge` band in `EastBank()` | Haze band at the far-clip depression. |
| below −5.0° | `Architecture/Distance` "Smíchov outer terrain" at 766–778 m, Y ≈ −6 | Real geometry under full EXP2 fog. This is the **flat pale strip**. |

These come from geometry hits and shader layer labels, not from pixel colours. `PragueSurface.shader` `Atmosphere()` thins the fog toward the east for cameras above Y 16 and south of Z −850, then brings back full scattering just before the 780 m far clip (`1 - smoothstep(2.85, 3.34, fog)`). The scene therefore ends in a band that is entirely fog-coloured. The painted valley just beyond it is drawn with a lot more contrast (blue hour pigment `fog*(.34a + .38paint)`, terrace contrast .78 at 1150 m). The result is a far band darker than the nearer ground, which reverses aerial perspective. From the street eye the hill hides most of this seam. From the flat and the garden at Y ≈ 60–62 it shows across the whole window.

No terrain hole was found on bearings 40, 50, 62, 75 and 90° from any of the three eyes: every ray that leaves the scene is picked up by a sky layer within 0.05° of pitch. At bearing 40°, the seam sits on `Architecture/Distance` "Roof 1 1 0" at 747 m (pitch −3.75°), and it is the largest step.

## Fix (proposed, `install.py`)

In `EastBank()`, start the fade into haze at `.40` rather than `.88` of the far-clip depression when `_PragueWeather >= 2` (blue hour and night):

```hlsl
float edge = smoothstep(_PragueWeather >= 2 ? .40 : .88, 1.015, -ray.y*775/clamp(above, 12, 94));
```

Afternoon and overcast are unchanged. The towers sit above the crest, where `edge` is 0, so they are unchanged in every look (tested). There is no new texture, mesh or runtime system, so this is compatible with #292's batch-only cell split. `.40` is a design value chosen by eye from the renders.

## Measured (`results.json`)

Largest luminance step across the seam (|fogged geometry just below − sky layer just above|, linear) over bearings 40/50/62/75/90°:

| Eye | Blue hour stock → fix | Night stock → fix | Afternoon / overcast |
| --- | ---: | ---: | --- |
| Flat window | 0.1122 → 0.0474 | 0.0193 → 0.0111 | unchanged (0.3957 / 0.1179) |
| Garden below the window (6 m out, 1.65 m above walking ground) | 0.1084 → 0.0465 | 0.0177 → 0.0110 | unchanged (0.3720 / 0.1114) |
| Hill road (`Horizon/RIDGE.md` eye 34.2, 54.157, −2108.19) | 0.0370 → 0.0022 | 0.0064 → 0.0015 | unchanged (0.1271 / 0.0356) |

The afternoon step is larger still, but the brief named blue hour and the afternoon view was already reviewed in `RIDGE.md`. It is left as an open question.

## Run

Python 3 with NumPy and Pillow, from the repository root:

```sh
python3 -I -B -m unittest discover -s unity/Tools/Architecture/ValleyView -p 'test_*.py'   # ~10 s
python3 -I -B unity/Tools/Architecture/ValleyView/valley_view.py --check     # ~1 min, results.json current
python3 -I -B unity/Tools/Architecture/ValleyView/valley_view.py --views /tmp/views.jpg   # ~4 min
python3 unity/Tools/Architecture/ValleyView/install.py            # dry run; --apply to edit the shader
```

## Limits

- This is an offline port of `EastBank()` and `Atmosphere()` at `73f4963`, not Unity. It leaves out the sky above the bank (it uses fog colour × 1.05), cloud, facade panels and lit office windows on the towers (shade averaged), `River()`, and real surface lighting: geometry is 0.25 × the look's ambient equator colour. The afternoon equator is not set in code, so 150 grey is assumed. Luminance numbers are comparative only.
- The game has no dawn look (`PragueAtmosphere.Look` is Afternoon, Overcast, BlueHour, Night). Afternoon stands in for daylight, overcast for haze and blue hour for dusk.
- Unity editor or player: not run. The shader edit has not been compiled.
- Not checked: whether the wider haze band hides lit-window detail of the 1150 m terrace that someone wants to see at night.

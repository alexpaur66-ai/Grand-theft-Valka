# Shop glass: one Anděl storefront (tasks 356–358)

This is the original single-pane proposal. The
[installed treatment](../../Architecture/README.md) applies the display response before blending
across the whole bakery. The archived measurements retain the proposal's
original material and comparison.

A low-cost thin-glass treatment for **one** shopfront: the corner bakery bay
on Zlatý Anděl's Plzeňská front (`andel-bays.json` edge 32, U 0.167–6.500 m,
the first shopfront a player sees at the crossing). It is an isolated HLSL
include and a three-line hook for the original checkout. These files record
the experiment. The active version lives in `PragueSurface.shader`. All
other glass retains its original material.

```sh
python3 -I unity/Tools/MaterialStudy/ShopGlass/shopglass.py            # rewrite results.json (about 1.5 s)
python3 -I unity/Tools/MaterialStudy/ShopGlass/shopglass.py --check    # exit 1 if results.json is stale
python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy/ShopGlass -p 'test_*.py'   # 7 tests
```

Needs numpy and Pillow (to read the existing `AndelGlass.jpg`). No network, no Unity.

## Files

| File | What it is |
| --- | --- |
| [ShopGlass.hlsl](ShopGlass.hlsl) | The treatment. Original code, no texture fetch |
| [integration.diff](integration.diff) | Zero-context diff against main `9be6478`: adds the include and its `.meta`, and three lines in `PragueSurface.shader` |
| [shopglass.py](shopglass.py) → [results.json](results.json) | numpy copy of today's glass branch and of the new include: angle sweep, four lighting cases, gasket and streak coverage, storefront bounds |
| [repos.csv](repos.csv) | Public references with pinned commits and licences |
| [test_shopglass.py](test_shopglass.py) | Bounds, bake match, Fresnel, no texture, stability, diff shape |

## The real panes

Looked at on 2026-12-17: two Panoramax pictures already listed in
`Architecture/ShopSurvey/sources.csv` (`px-afaac3b5`, `px-65b0d3a0`, taken
2025-11-22, CC BY-SA 4.0), at 2048 px, for appearance only. Nothing saved
or traced. What they show:

* Clear, untinted storefront glass in slim dark frames under the soffit.
  Displays and the interior read through it in the shade of the soffit.
* Reflections of people and the street are visible on the lower panes but
  do not hide the displays in these views from the crossing.
* The upper curtain wall reads as a mirror. That is a different material
  (`Curtain wall`, solid) and is not touched here.

The pane thickness, glass type and any coating are unknown. The absorption,
gasket width and streaks below are design values, not measurements.

## Today's shader

`Shop glass` uses `AndelGlass.jpg` with `_Mode 2` (alpha blend), so it is
`_Finish 9`. The baked vertex alpha is 54/255 = 0.212 and the JPG has no
alpha, so today: alpha = 0.212 × (1.30 + 0.88 (1 − cos)⁴), and colour =
painted atlas × 0.21 + street reflection × tint × (0.33 + 1.08 (1 − cos)⁴)
+ capped sun highlight × 0.35.

* Displays are seen through 72.5 % at every angle up to about 45° and still
  59.5 % at 85°. Real clear glass passes about 90 % square-on and much less
  at grazing.
* The painted atlas term is unlit. It is the same at noon and midnight. At
  night it is 92 % of everything the pane adds in front of the displays
  (`results.json` `today_painted_share`, assumed night scene).

## The treatment

* **Fresnel.** Schlick with F0 0.04 (IOR 1.5), then the thin-slab sum
  R = 2r / (1 + r) for the two faces. Square-on R 0.077, 0.131 at 60°,
  0.406 at 75°, 0.787 at 85°.
* **Transmission** (1 − R) × a slight green-neutral body loss
  (0.972, 0.984, 0.978) raised to 1 / cos of the refracted angle. Square-on
  0.906.
* **Thin edge.** An 8 mm dark gasket line beside every frame bar (jambs,
  mullions, kick plate, door header, transom, head). Coverage is box-filtered
  by the pixel footprint and fades below one pixel, so it thins out rather
  than shimmering.
* **Streaks.** Within 16 cm of each vertical bar, a hash of 5.5 mm columns
  marks one in three; strongest at the floor, 35 % at 2.9 m; 1.6× in rain.
  They add up to 0.022 reflectance haze and take up to 6 % off transmission.
  Beyond the pixel scale the pattern averages to its mean.
* **Blend.** Unchanged (SrcAlpha / OneMinusSrcAlpha). The include sets alpha
  = 1 − transmission and divides its colour by alpha.
* The sun highlight keeps today's head-on weight (0.276 × the capped term).

Frame positions are the baked `Shop aluminium` bars. The test reads
`Andel.bytes` and checks both faces of all five bars within 3 mm.

## Results (`results.json`)

**Angle sweep** (luminance-weighted; "reflect" is the share of the
mirrored street, excluding today's unlit painted term):

| View from the normal | Today reflect | Today through | New reflect | New through |
| --- | --- | --- | --- | --- |
| 0° | 0.071 | 0.725 | 0.077 | 0.906 |
| 35° | 0.072 | 0.725 | 0.077 | 0.904 |
| 60° | 0.090 | 0.713 | 0.131 | 0.849 |
| 75° | 0.171 | 0.669 | 0.406 | 0.579 |
| 85° | 0.343 | 0.595 | 0.787 | 0.208 |

**Display contrast** = display seen through ÷ what the pane adds on top.
The scene luminances are my assumptions in the shader's linear units, not
game captures: day street 0.30 / display 0.12; dusk 0.035 / 0.30; rain
0.20 / 0.10; night 0.008 / 0.30.

| Case | 0° today → new | 35° | 60° | 75° |
| --- | --- | --- | --- | --- |
| Day | 3.1 → 4.7 | 3.1 → 4.7 | 2.5 → 2.6 | 1.4 → **0.6** |
| Dusk | 24 → 101 | 24 → 100 | 22 → 56 | 15 → **12** |
| Rain | 3.5 → 5.9 | 3.5 → 5.8 | 2.9 → 3.2 | 1.6 → **0.7** |
| Night | 31 → 441 | 31 → 439 | 29 → 243 | 22 → 54 |

Displays read better from the pavement and from a driver looking across;
at a glancing view along the frontage the street reflection now wins, as
it does on real glass. That is the intended Fresnel change, but it is the
one visible risk: a driver passing at 75°+ sees less of the displays than
today.

**Gasket** (1080 rows, 60° vertical field of view): 15 px wide at 1 m,
1.5 px at 10 m, 0.6 px at 25 m. Mean cover of the open pane 1.6–2.5 %.
Over 16 sub-pixel shifts at 25 m the mean varies by 1.6 %.

**Streaks:** 24 % of the pane area lies in a jamb band; mean strength
0.017, peak 0.76 at the floor beside a jamb (haze ≤ 0.017 reflectance).

**Bounds:** 81 interior samples on each of the 29 `Shop glass` quads: all
81 of the bakery quad are inside the box, none of the other 28 are.
`_Finish 9` with `_Mode 2` is only `Shop glass` (the curtain wall shares the
atlas but is solid). Car glass (`_Finish 0` / `12`), the rain-glass path and
every other material never reach the call.

**Cost:** 0 texture fetches, 0 extra passes, cameras or render targets.
Every other `Shop glass` pixel pays one `fwidth` and one box test. Storefront
pixels add an unrolled six-step loop, two `sin` hashes, a `pow` and a divide.
Not profiled on a GPU.

## Integration

```sh
git apply --unidiff-zero unity/Tools/MaterialStudy/ShopGlass/integration.diff
python3 unity/Tools/metadata.py    # 295 GUIDs, 0 added: the .meta is in the diff
```

Checked in a scratch checkout of `9be6478`: `git apply --check` passes, the
copied include is byte-identical to `ShopGlass.hlsl`, `git diff --check`
passes, and `test_andel_bays.py` still passes (12 tests).

## Limits

* **Not compiled or rendered in Unity.** No day, dusk, rain or night
  screenshots; the comparisons are the numpy model with assumed
  luminances. The street probe is not modelled.
* `fwidth` sits before the position test so derivatives stay in uniform
  control flow. Check the include compiles on every target the project builds
  (D3D11, Vulkan, Metal).
* The storefront is hard-coded by world position. If `andel.mjs` moves that
  bay, `test_shopglass.py` fails on the bake check and the constants must
  follow.
* The streak pattern and gasket width are invented for the game.

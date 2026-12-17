# Anděl bedside lamp shadows

Switch on the bedside sconce with **E**. The headboard and bedding block light near the pillows, and the radio and console cast separate shadows across the parquet and wardrobe.

![Three matched views from the Anděl bedroom at night](Bedside-shadows.jpg)

## Production bake

[bedside_shadow.py](bedside_shadow.py) traces the installed City room mesh from 24 points inside the frosted bulb. It stores the visible fraction on a 112 × 80 × 64 grid in the flat's local frame. Each RGBA tile carries four consecutive slices, with a shared endpoint between tiles. The shader's existing texture slot supplies one bilinear sample, which it interpolates between channels along the third axis. The linear 784 × 240 RGBA8 mask has no mipmaps and occupies 735 KiB at RGBA32. Its PNG is under 15 KiB.

The main City room draw carries the mask. The adjacent print mount and the separate lamp draw keep their existing bindings. The shader samples the mask only when the switch and the direct bedside term are active. It preserves the lamp's existing shade, reach, partition fade and ambient fill. The City pack's geometry and light transfer data match the original payload byte for byte.

The Vulkan comparison uses the production packs and HLSL from walking height. All 518,400 pixels matched in each switch-off, living-room doorway, Hill flat, Fotografie and exterior control. Afternoon and night were tested. DXIL and SPIR-V both gained one guarded texture sample with the existing sampler and bindings. Native Unity playback and hardware GPU frame time remain unverified.

Across 9,500 lit surface probes on the installed mesh, mean absolute direct-light error against 64 traced bulb samples was 0.0294 for the original light, 0.0083 for the six-box study and 0.0042 for the installed mask. The sets equally weight vertices, sampled faces and faces weighted by area. The grid softens sub-cell detail and represents static furniture.

## Reproduce

Use Python with NumPy and Pillow, and Blender 4.3.2 for regeneration. `BLENDER` can point to the local Blender executable. The City flat build also uses Shapely and regenerates the mask against the same geometry it writes.

```sh
python3 -B -m unittest discover -s unity/Tools/Flats/LampOcclusion
python3 -B unity/Tools/Flats/LampOcclusion/bedside_shadow.py --check
python3 -B unity/Tools/Flats/build.py --flat City --check
python3 -B unity/Tools/metadata.py
```

Use `bedside_shadow.py --write` to refresh just the mask from the existing City pack. The mask uses the project's fictional room, furniture and lamp geometry.

## Archived six-box study

Tasks 416–418 proposed six analytic box occluders for the original [CityLamp](../CityLamp/README.md) shader. The original lamp study found 14% of bedroom vertices too bright by more than 0.05, worst around the radio and console. The original study and its results follow.

![Two close views at night: installed term, with boxes, traced reference](views.jpg)

Left to right in each row: installed term, with the six boxes, 16-sample traced reference. Rows: the right pillow from the bedside, the radio and console. Offline ray-cast frames of the real room triangles with vertex colours and a dim fill, not Unity frames, no textures or tone curve.

## What it does

- [occlusion.py](occlusion.py) holds the boxes, the NumPy port of the shader function, a NumPy ray-traced reference (Möller–Trumbore against the 169,902 room triangles from `light.room()`, 64 points inside the frosted bulb oval, same falloff and shade cone as the installed term) and the report. It also generates [occlusion.hlsl](occlusion.hlsl).
- The boxes are axis-aligned in the flat's local frame, stored relative to the bulb: headboard, bed and mattress, right pillow, radio, radio console, wardrobe. Their sizes come from the calls in `dressing.py` and `joinery.py`; a test checks every face against the furniture vertices inside it (within 2.1 cm; the pillow is turned 6° and keeps its unturned size).
- Shader: one segment from the surface (lifted 1 cm along the normal) to the bulb centre, a slab test per box, and `1 - smoothstep(0, 0.06 m, chord inside the box)` so grazing rays fade. A point on a box is never shadowed by that same box (the pieces are convex, and their back faces already get no light).
- No texture, no new uniform, no rebake, no new geometry. The frame comes from the existing `_PragueRoomLamp` (bulb) and `_PragueRoomLampZone.xy` (outward vector), so it follows the flat's placement.

## Measured (`results.json`, 2,652 room vertices)

| Set | Vertices | Installed mean abs error | With boxes | Too bright > 0.05 (installed → boxes) | Too dark > 0.05 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bedroom (lit vertices, every 7th) | 2,493 | 0.0272 | 0.0066 | 402 → 65 | 0 → 9 |
| Right pillow top | 16 | 0.0000 | 0.0022 | 0 → 0 | 0 |
| Bedroom threshold | 1,262 | 0.0000 | 0.0000 | 0 | 0 |
| Living room within 4.5 m | 159 | 0.0000 | 0.0000 | 0 | 0 |

- Bedroom 99th percentile error 0.3075 → 0.2208. The pillow mesh has only 16 top vertices, so the pillow row is thin; the views show the pillow per pixel.
- Fade width fit: mean error 0.00629 / 0.00611 / 0.00620 / 0.00645 for 0.02 / 0.04 / 0.06 / 0.10 m. 0.06 m is kept as a design choice for a softer edge at near-equal error.
- The remaining largest overestimates are on the radio's own rounded corners and the console edge under the radio (for example x −1.44, y 1.04, z 8.35: boxes 0.600, traced 0). Those are self-shadowing on bevels and small feet between radio and console that the boxes do not cover.
- Threshold and living room: the installed mask already brings the term to (near) zero there; the box term only multiplies the lit term, so they are unchanged (`living_room_max_change` 0.0, tested on all vertices).
- Lamp off and the other flat: the shader only evaluates `BedsideLamp` when `_PragueRoomLamp.w > 0`, which `CityLamp.Light` sets only for the switched-on Anděl flat. The installer changes nothing outside that function, so those frames use the same code path as today. Checked by reading the code and the installed diff; no GPU frame was compared.

## Cost (counted from the generated HLSL, not profiled)

- 0 texture fetches, 0 new uniforms, 0 new vertices or masks. Constants: 12 `float3` (144 B) in a static array.
- About 35 ALU per box (2 × 3 subtract-multiply, 6 min/max, 4 reductions, saturate, compare-select, smoothstep, multiply) → roughly 210 per lit pixel plus ~20 setup, only where the bedside term is above zero.
- Geometry and mask budgets unchanged: the 12,198-byte lamp pack, `City.bytes` and the zone mask are not touched.

## Overlap checks (`test_lamp_occlusion.py`)

- Every box clears the bulb oval and shade (0.092 m radius) on at least one axis.
- Every box lies past the bedroom partition (z > 5.28), left of the hall wall (x < 0.395) and in front of the back wall (z < 8.75).
- The term with boxes is never brighter than the installed term and never negative.
- The console top right of the radio (−0.66, 0.654, 8.40) is in shadow (< 0.05); the radio top itself is fully lit.
- The installer finds both anchors once, refuses a second run and CRLF files, and its dry run writes nothing.

### Reproduce the box study

Python 3 with NumPy (Pillow for the views). From the repository root:

```sh
python3 -B unity/Tools/Flats/LampOcclusion/occlusion.py --check      # about 30 s; --write refreshes results.json and occlusion.hlsl
python3 -B unity/Tools/Flats/LampOcclusion/views.py                  # about 2.5 min, writes views.jpg
```

The archived [installer](install.py) was tested on `73f4963` and rejects the current shader.

### Original study limits

- Unity editor or player: not run. The HLSL is not compiled here. It uses a component-wise vector `?:`, which older HLSL accepts; under HLSL 2021 rules it would need `select()`.
- Visual check of the pillow and console in the real shader with the `Expose` curve and the baked daylight.
- The boxes are hand-set constants. If the bed, radio or wardrobe move in `dressing.py`, `occlusion.py --write` must be rerun; the box-fit test fails when they drift by more than 2.1 cm.
- Not covered: the left pillow, the duvet folds, the radio feet and knobs, and the lamp's own arm. The views use one bulb-centre segment for the boxes, so edges are softened by the chord fade only, not a true penumbra.

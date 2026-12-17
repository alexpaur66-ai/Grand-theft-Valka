# Dusk over Na Konvářce

From the Hill flat and its garden, the Prague Towers rise above the painted east-bank neighbourhoods. The line across the bottom of the painted valley comes from the 780 m scene limit. Near that limit the terrain is almost entirely fog-coloured, while housing immediately beyond it used to retain its full contrast at blue hour.

![Offline comparison](views.jpg)

The original offline study shows the flat, garden and hill road, with bearings 30–100° clockwise from north and elevations +4.5° to −9°. The columns show Afternoon, After rain, original Blue hour, and fitted Blue hour. The measurements below use the corrected sampler.

## Valley and fog

| Pitch at the flat, bearing 62° | Source | Visible feature |
| --- | --- | --- |
| +1.3° to +0.15° | `PragueSky.shader`, `EasternSkyline()` | Grand Hotel Prague Towers slabs, documented in [TOWERS.md](../Horizon/TOWERS.md). Pankrác appears near bearing 99°. |
| +0.1° to −4.9° | `Terrace()` | Housing painted into `ValleyAtlas.png`. |
| Around −5° | `EastBank()` and `PragueSurface.shader` | The sky's valley fade meets the fogged edge of the world meshes, which reach around 773 m on this bearing. |

The terrain rays start outside the clipped street wall for the flat and at eye height in the garden and on the hill road. On each open bearing sampled, the sky takes over within 0.05° of the last geometry hit. The strongest measured blue-hour step is farther left at bearing 40°, over an outer-district roof at 747 m.

The shader eases the painted valley and river into the existing fog colour over a wider band. Blue hour starts at .40 of the far-clip depression. Night starts at .70 for a subtler change. Afternoon and After rain retain the .88 start. The end stays at 1.015 in every look. The crest and tower silhouettes sit above this band in the tested views. The shader names Blue hour and Night explicitly so a future Morning preset can choose its own fade. The change uses the existing single sky pass and atlas.

The offline slope sampler uses PNG columns for radar posts and rows for the eight transverse sections. Its regression test interpolates elevations directly from [ridge.csv](../Horizon/ridge.csv) for every section and checks the same world datum as the shader.

## Offline measurements

Maximum absolute linear-luminance step across the mesh-to-sky boundary over sampled bearings 40°, 50°, 62°, 75° and 90°. The [full results](results.json) record the boundary pitch and geometry hit for each bearing.

| Eye | Blue hour before → after | Night before → after | Afternoon / After rain, both versions |
| --- | ---: | ---: | ---: |
| Flat window | 0.1122 → 0.0474 | 0.0193 → 0.0183 | 0.3957 / 0.1179 |
| Garden, 6 m outside the flat | 0.1084 → 0.0465 | 0.0177 → 0.0168 | 0.3720 / 0.1114 |
| Hill road, [RIDGE.md](../Horizon/RIDGE.md) eye | 0.0370 → 0.0022 | 0.0064 → 0.0009 | 0.1271 / 0.0356 |

The model uses the installed packs, a simplified sky above the bank, averaged tower shading, and ambient-only surfaces. It omits clouds, the river and office lights. Its luminance values support comparison within each view. Shader captures are useful for inspecting those finer details.

## Shader captures

Matched 704 × 396 Vulkan captures at the same three positions measured the mean absolute linear-luminance step immediately across the visible mesh-to-sky edge. A separate sky coverage render identifies that edge. The metric samples undisturbed pixels two to three rows on either side.

| Eye | Blue hour before → after | Night before → after |
| --- | ---: | ---: |
| Flat window | 0.0519 → 0.0122 | 0.00641 → 0.00522 |
| Garden | 0.0495 → 0.0132 | 0.00665 → 0.00574 |
| Hill road toward Pankrác | 0.0632 → 0.0456 | 0.00813 → 0.00774 |

Afternoon and After rain matched pixel for pixel, including a separate After rain capture with the rain shader active. The crest, tower silhouettes and pixels outside the fade band were also exact matches in the tested views. The sky fragment shader kept the existing 18 texture sample instructions. The captures used the shipping HLSL compiled with DXC and rendered on Vulkan through llvmpipe.

## Reproduce

Run from the repository root with Python 3, NumPy and Pillow.

```sh
python3 -I -B -m unittest discover -s unity/Tools/Architecture/ValleyView -p 'test_*.py'
python3 -I -B unity/Tools/Architecture/ValleyView/valley_view.py --check
python3 -I -B unity/Tools/Architecture/ValleyView/valley_view.py --views /tmp/valley-model.jpg
```

`install.py` preserves a read-only preview of the original proposal for pre-integration shaders.

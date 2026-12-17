# Close asphalt detail

The Na Konvářce climb uses a 4.7 m asphalt repeat at 768 pixels, or 6.12 mm per texel. The game adds a second 0.64 m tile at 256 pixels for chippings and binder voids that show up beside the car and in close photo views. It uses district coordinates on a lattice rotated 23° from the base texture grid. The chipping size, height and colour are procedural estimates for fine asphalt.

[Compare the dry and wet road at walking height](../../../../docs/unity/Na-Konvarce-asphalt.jpg) in matched Vulkan frames from the installed slope.

## Game material

[MeshLibrary](../../../Assets/PragueDrive/Packs/MeshLibrary.cs) assigns the extra layer to ordinary asphalt batches in `Smichov/Street`. Both mapped asphalt footway strips, the Pod Děvínem garage floor and the road strip in `Architecture/Distance` retain their original asphalt finish. Mosaic, setts and road markings use their existing finishes. The same base colours, relief, wetness mask and gloss are used for the carriageway. The detail's height goes through the existing wet relief damping. Geometry and collision packs come from the existing district bake.

[PragueSurface](../../../Assets/PragueDrive/Resources/Shaders/PragueSurface.shader) makes at most one extra texture fetch per eligible fragment and reuses the repeating base sampler. The sample uses explicit gradients and fades from 5 to 12 m and from a projected width of 2 to 8 texels. Reflection capture skips it. The texture stores its albedo and height channels as linear data centred on code 128. Its uncompressed RGBA32 mip chain occupies 349,524 bytes. No new shader keyword is needed.

## Bake and check

Use NumPy and Pillow from the repository root.

```sh
python3 -I -B unity/Tools/StreetMaterials/ContactDetail/install.py
python3 -I -B unity/Tools/StreetMaterials/ContactDetail/install.py --check
python3 -B unity/Tools/metadata.py
python3 -I -B unity/Tools/StreetMaterials/ContactDetail/contact.py
python3 -I -B unity/Tools/StreetMaterials/ContactDetail/contact.py --views unity/Tools/StreetMaterials/ContactDetail/views.jpg
python3 -I -B -m unittest discover -s unity/Tools/StreetMaterials/ContactDetail -p 'test_*.py'
```

The tile generator reuses the repository's periodic value noise with seed 4041. Exposed chips use 5 and 10 mm noise cells, interspersed with 2.5 mm binder voids. Both channels approach neutral at the end of the nine-level box mip chain. The metadata check requires a linear, repeat-wrapped, mipmapped, uncompressed import. The [tool research](RESEARCH.md) compares three open-source alternatives.

## Offline measurements

![Close and oblique views of the NumPy study. Each row compares afternoon base, afternoon detail, wet base and wet detail.](views.jpg)

The [NumPy study](results.json) decodes base RGB from sRGB before building mips and applying bilinear or trilinear filtering. Base alpha and the two detail channels are linear. A black/white filter test checks that both bilinear sampling and mip construction return 0.5 in linear RGB while averaging alpha directly. The study uses a ground plane, isotropic sampling and simpler lighting than the district shader.

| Measure | Base asphalt | With detail |
| --- | ---: | ---: |
| Centre texel size | 6.12 mm | 6.12 mm and 2.5 mm |
| Oblique RMSE vs 4×4 reference, 8-bit | 3.171 | 3.231 |
| Oblique mean change on a 2 cm camera step, 8-bit | 1.013 | 1.013 |
| Oblique RMSE past 15 m, 8-bit | 1.417 | 1.417 |
| Close RMSE vs 4×4 reference, 8-bit | 0.424 | 2.728 |
| Correlation between adjacent 4.7 m repeats | 1.000 | 0.932 |

The close shot shows finer energy that a supersampled frame averages. In the offline Vulkan comparison on the actual slope, the eligible close road changed by a mean absolute 3.55 RGB code values in afternoon light and 2.61 on the wet setting. The average signed shifts were −0.23 and −0.03. The sampled pavement and paint stayed pixel-identical, as did the distant road in the oblique view and the full 1280×720 crossing and reflection-capture controls. The production shader compiled to DXIL and SPIR-V with one additional gradient sample and the existing sampler. The Windows Mono and editor C# reference compiles passed. Interactive Unity, texture import on a live player and frame timing on physical hardware remain unverified.

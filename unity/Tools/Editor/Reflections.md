# District reflections

The polished GT, glass and damp streets sample the surrounding buildings, trees and sky from [Reflections.jpg](../../Assets/PragueDrive/Resources/Shaders/Reflections.jpg). The game includes this atlas. Driving needs no capture tools, network access or extra scene cameras.

[PragueSurface.shader](../../Assets/PragueDrive/Resources/Shaders/PragueSurface.shader) selects neighbouring captures by position along the corridor. Height separates the switchback from the lower road. A bounded local offset moves the reflected skyline over the bodywork as the car passes a capture. Rough surfaces use progressively softer mip levels. This is an approximation for the district. Moving traffic, passing people and changes in the clouds do not update the stored reflections.

**Map credit** — © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). See [geographic sources](../Smichov/data/SOURCES.md) and [building provenance](../Smichov/Houses.md). The images show the game's own models and textures. No outside street photographs or HDR sky images are required.

## Material inputs

[MeshLibrary](../../Assets/PragueDrive/Packs/MeshLibrary.cs) selects finishes by texture key or part name. GT body batches named `paint` use amber enamel with a neutral top coat. Batches named `chrome` use a metallic response and `glass` selects the windscreen tint. Headlamps use the unlit mode so the car can vary their brightness. Most other surfaces read the environment above a gloss of 0.50. The window atlas uses linear alpha near 0.15 for glazed panes and 1 for matte trim.

The surface shader reads [StreetMask.png](../../Assets/PragueDrive/Resources/Shaders/StreetMask.png) as a separate linear, clamped map. Its red channel scales ambient light, green records wear and blue controls dampness. Pavement height comes from the linear alpha of the asphalt, setts and mosaic textures. The normal perturbation fades between 17 m and 32 m to avoid distant shimmer. Missing alpha on these textures means a flat surface.

## Refresh after changing the street

When the route changes, run `python3 -I unity/Tools/Editor/probe_positions.py --write` from the repository root before opening the editor. Both the shader and capture script need the new origins. The road heights now come from adapted DMR 5G terrain, ČÚZK, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). See the [elevation notes](../Smichov/data/ELEVATION.md).

Use the project's [Unity 6 and URP setup](README.md) for image capture. The packing step uses Python, NumPy and Pillow. The offline tests were run with Python 3.12, NumPy 2.3.5 and Pillow 13.0.0. An equivalent environment with these libraries already installed is sufficient.

1. Copy [ReflectionCapture.cs](ReflectionCapture.cs) into `unity/Assets/Editor/` while the editor is out of Play mode. Leave the original in this directory. Wait for compilation.
2. Choose **Prague Drive → Open Street**, enter Play and wait for the GT to appear at Anděl. Then choose **Prague Drive → Capture District Reflections**. The editor renders 48 square images and prints the output path under `unity/Library/PragueReflections/` in the Console. Keep the editor open while the progress bar is visible.
3. Leave Play. Inspect the new folder before packing. A full capture has six PNGs per station. Check that the four horizontal views meet, the sky is above the street and no player car or HUD appears. The tool temporarily hides moving objects, disables camera post-processing and sets `_ProbePass` on static materials to break any feedback from the old atlas. A cancelled capture leaves an incomplete folder and restores the scene.
4. From the repository root, pack the images and run the offline tests. Replace the timestamp in the example with the one printed by the editor. The command replaces the destination JPEG after it has successfully read all the images.
5. Let Unity reimport the JPEG. Keep its existing `.meta` file with sRGB enabled, maximum size 4096, clamp wrap, trilinear filtering and mipmaps. Remove the temporary copy of `ReflectionCapture.cs` from the Project window. Drive from Anděl to Pod Děvínem and check the windscreen, wet stones and chrome in motion. Watch for sudden changes at junctions or seams where the road bends uphill.

Windows PowerShell commands for step 4

```powershell
py -3 -m venv "$env:TEMP\prague-reflections"
$python = "$env:TEMP\prague-reflections\Scripts\python.exe"
& $python -m pip install numpy Pillow
& $python unity/Tools/Editor/reflections.py unity/Library/PragueReflections/20261216-150000-0000 unity/Assets/PragueDrive/Resources/Shaders/Reflections.jpg
& $python unity/Tools/Editor/test_reflections.py -v
```

With an existing Python environment on macOS or Linux

```sh
python3 unity/Tools/Editor/reflections.py unity/Library/PragueReflections/20261216-150000-0000 unity/Assets/PragueDrive/Resources/Shaders/Reflections.jpg
python3 unity/Tools/Editor/test_reflections.py -v
```

## Projection and capture settings

Each camera is 1.55 m above the interpolated road height in [Route.csv](../../Assets/PragueDrive/Resources/Smichov/Route.csv). X runs east, Y up and Z north. The eight stations in metres from Anděl are 40, 168, 361, 760, 1410, 2148, 2506 and 3000. The alignment test compares their actual positions in the shader and the capture tool to the route table. If those points move, update both sets of coordinates and the position weights in the shader.

Capture a 90° square view at 512 × 512 for each face, with the same time of day across a set. Save opaque sRGB PNGs as `probe-I-J.png`, where I is the zero-based station and J is the face in this table.

| J | Camera direction | Top of image |
|---|---|---|
| 0 | +Z north | +Y |
| 1 | +X east | +Y |
| 2 | −Z south | +Y |
| 3 | −X west | +Y |
| 4 | +Y sky | −Z |
| 5 | −Y ground | +Z |

The packer decodes an octahedral direction for each texel, chooses the dominant cube face and bilinearly samples it in linear light. Each station occupies one 1024 × 1024 tile of a 2048 × 4096 JPEG. Probe 0 starts at the lower left and probe 1 at the lower right. Subsequent pairs progress upward. The top of a tile points north, the centre looks upward and the four corners meet under the ground. The shader keeps each mip sample inside the tile.

For the initial atlas, a separate offscreen Vulkan renderer ran the game's HLSL via DXC with the URP 17.3.0 headers, the authored PD01 scene meshes and the same capture positions. It rendered stationary geometry with four samples per pixel, a 90 m two-cascade shadow range, a 1024 × 512 shadow atlas and local mesh batches within 220 m. It used the afternoon sun and ambient values from `PragueGame.SetScene`, shader time 5 s and the probe pass described above. The optional editor capture tool has been compile-checked against Unity's assemblies. Its in-editor render still needs verification. A fresh capture may differ due to cloud motion, shadows, draw distance, imported textures or GPU settings.

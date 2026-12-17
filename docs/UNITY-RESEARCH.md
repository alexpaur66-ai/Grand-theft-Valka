# Which tools actually save time on Prague Drive?

**16 December 2026 · Unity 6000.3.30f1 · URP 17.3.0 · Windows x64, Mono**

The fastest improvement has been to turn a single, attributed Prague map extract into reusable streets and building outlines outside the editor. This lets one agent refine the car while another matches the houses. The next priority is a licensed Windows playtest. Use that result to decide whether we need another camera system, acoustic simulation or mesh reduction.

[Shared plan](PLAN.md) · [Data and attribution](../unity/Tools/Smichov/data/SOURCES.md) · [Hillside team](CLAUDE-TONIGHT.md) · [Windows handoff](WINDOWS.md)

## Decisions backed by a test

| Tool | What we tried | Decision |
| --- | --- | --- |
| [PMTiles][pm] with [mapbox-vector-tile][mvt] and [Shapely][sh] | Rebuilt 984 road features including 75 tram sections, 633 building outlines, 36 parts, 112 land-use areas and 645 street points from a hash-checked 48 MB archive. All six JSON files and the separately rebuilt elevation CSV matched the published files byte for byte. | **Use offline.** The player needs no live maps or API key. Keep the spatial data openly accessible with attribution. |
| [Shapely][sh] and NumPy | Unioned roads, triangulated the pavement and projected each tyre onto the same geometry the player sees. Ten scripted trips in both directions passed on the first complete district. A two-wheel curb climb tilted the car about 5.4° and it drove back off. | **Use for geometry.** A passing simulation establishes clearance on the chosen lines. Real road widths and the feel of steering need separate checks. |
| [GameCI editor image][docker] | Verified the editor layer checksum, ran the Linux editor's version command and found the Windows Mono module. Unity's own Roslyn compiler compiled the initial vehicle, audio, mesh and editor code against real assemblies. A separate batch-mode project creation stopped with exit 198 and “No valid Unity Editor license found.” | **Use for preflight checks.** The image cannot provide activation. A licensed editor still has to import the project and build the EXE. |
| [Unity Graphics][urp] | Compiled 76 shader variants with DXC against the matching 17.3 includes. An independent Vulkan render exposed reversed triangles in the GT and Anděl exports. Corrected the writer, regenerated both and checked the normals again. | **Keep the bundled URP version.** Shader and mesh tests do not establish Unity import, scene startup or player frame rate. |
| [UnityMeshSimplifier][lod] | Ran its managed array API on copies of the GT and houses. A 39,786-triangle version of the 71,938-triangle GT reversed 287 faces. A more conservative version preserved winding at 52,560 triangles, with all 27 draw batches still present. In 24 offline views at 25–65 m, the two silhouettes overlapped by 99.55% on average. Protecting the building seams saved no triangles. Looser settings damaged the roofs and windows. | **Keep the full car.** Try the conservative version only for distant traffic if profiling shows a vertex bottleneck. Reducing the number of triangles does not remove draw calls. |

The [mapped route](maps/Smichov-drive.pdf) is 3,198.884 m long. Fitting the alignment to [ČÚZK DMR 5G ground heights](../unity/Tools/Smichov/data/ELEVATION.md) changed the hill climb from the initial radar estimate of 87.73 m to **92.30 m**. A mapped outline helps place the walls. Paint, entrances and window spacing still need references. The game allows directions of travel that are restricted in real Prague.

### Can an open photograph verify a particular house?

The [StreetLab tool](../unity/Tools/StreetLab/README.md) screens camera positions and headings against the building outlines. Try the five Ženské domovy references without a download. It finds the same two displaced cameras and the grazing view as the manual study. The [wider catalogue run](../unity/Tools/StreetLab/summary.json) found a facing view for just 18 of 159 frontages and three of the 104 hillside targets. Inspect a match before modelling. Trees, occlusion on a slope and image blur can all hide detail that the plan view predicts. The catalogue links are for reference and do not add third-party pictures to the game.

[Replay](../unity/Tools/StreetLab/Replay/README.md) checks coverage against a local metadata cache. The source review matched all 169 shortlist rows with a fresh query. The integration checks used synthetic records and verified rejection counts, cache integrity and missing field of view, including strict mode. The photo catalogue was inaccessible here. Its metadata and images stay outside the repository.

### Would a different plaster tile help?

The [material study](../unity/Tools/MaterialStudy/README.md) compared seven open tools and tested an original tile against the existing plaster. The replacement showed a stronger pattern at a distance and less contrast up close. Keep `FacadeLime` and use the new offline test for the next candidate. All seven commit identities were checked. No external binaries were installed.

### Can a second city model improve the hillside?

The [offline comparison](../unity/Tools/HillModel/README.md) checks [104 hillside targets](../unity/Tools/Survey/targets.csv) against a pinned copy of the 3D model in Prague Semmering. The script can reject overlapping shapes, incomplete roofs and matches that change when the map shifts half a metre. A mesh base may extend underground. Compare the roof against the street before using the full height of a solid as a guide.

The city's original sheet, capture dates, vertical reference and reuse terms for the combined data still need verification. Keep downloaded files and comparison tables outside the repository. This research changes no buildings in the game.

### Can we simplify the GT for distant traffic?

![GT from five angles at a simulated distance of 25 metres. Four columns show the original car, conservative reduction, aggressive reduction and a difference image.](maps/GT-distance-test.png)

The columns show the original, the conservative 52,560-triangle car, a more aggressive reduction and the fourfold-amplified difference between the first two. Each row is a different angle at 25 m in an offline CPU rasterizer. The trial also sampled 40 m and 65 m. We measured silhouette intersection over union and RGB error, then rejected meshes with invalid faces. No third-party simplifier has been added to the game.

## Shortlist for the next test

The dates below describe repository activity seen on GitHub, including pushes to branches. Each project link pins the inspected source. Version and compatibility statements come from the upstream package or README unless marked as tested above.

| Project and licence | Recent evidence | When it is worth adding |
| --- | --- | --- |
| [Khronos UnityGLTF][gltf] · MIT | 2.25.1, December 2026. Package floor 2022.3. README includes Unity 6. | First choice for a new, licensed GLB storefront. Import one local file in a disposable project. Check scale, normals, lightmaps, materials and texture budgets. Inspect JSON, Shader Graph, mathematics and extension dependencies. No unrestricted remote asset loading. |
| [OSM2World][osm] · MIT code | Active December 2026. Java tool exports GLB and 3D Tiles. | Compare one unbuilt block with our generator using the same OSM features. Useful for quick distance scenery. Check the separate [default style][style] and all texture rights before reusing its output. |
| [Steam Audio][steam] · Apache-2.0 | 4.8.1, December 2026. Upstream lists Unity 2017.3+ and Windows x64. | First spatial-audio trial once we can drive the street. Compare one passing tram, an open plaza and a sharp corner with the current stereo mix. Review the native plugin and its third-party notices, then profile the audio thread on Windows. Keep the original engine synthesizer. |
| [Cinemachine][cine] · Unity Companion | December 2026 branch reports 3.1.9-pre.1, requires Splines and IMGUI. | If the chase camera clips on Pod Děvínem, test a stable editor-compatible version against the same recorded turns. The custom obstacle map needs a physics or camera adapter. |
| [Unity Input System][input] · Unity Companion | 1.20.2 release, 6000.0 minimum on the inspected branch. | Add with the first controller or wheel test. Retain the keyboard path until steering dead zone, reverse, rebinding and focus loss work. |
| [UnityDataTools][tools] · Unity Companion | v2.7.0, December 2026. | Inspect the first Windows build for assets pulled in through Resources, duplicate textures and unused art before expanding the district. |
| [GameCI Builder][builder] and [Test Runner][runner] · MIT | v6.0.1 and v4.4.1, December 2026. | Reconsider after successful local play and activation. Use a protected, licensed runner and pinned action revisions. Keep untrusted PRs on checks that need no secrets. See [activation requirements][activation]. |

Unity Companion software is for Unity-dependent projects. The linked MIT and Apache licences cover the named software. They do not automatically license the map, a hosted service, an editor, the imported artwork or a separate SDK.

## Options screened out for this block

| Option | Reason |
| --- | --- |
| [Cesium for Unity][cesium] · Apache-2.0 | v1.27.0, December 2026. Streaming and georeferencing become useful at city scale. Here the local plane suffices. Check native plugins, service rights, credits and any ion token separately before a trial. |
| [PLATEAU SDK][plateau] · MIT | v4.3.0 targets Unity 6000.3 and adds FBX, Splines and Addressables dependencies. Its primary datasets cover Japan. First obtain a permitted Prague CityGML sample and verify the schema. |
| [Randomation Vehicle Physics][rvp] | README says MIT for code and last tested on Unity 2019.2.9. Last push November 2022. Project settings and bundled audio carry separate risks, including mixed sound licences. No files imported. |
| [Visual Effect Graph samples][vfx] · Unity Companion | The inspected manifest selects HDRP 17.0.3. Importing the whole sample would add the wrong pipeline to this URP project. Use URP samples from the matching package for road spray or mist. |
| [FMOD integration][fmod] · MIT integration | GitHub provides integration code. FMOD binaries and applicable usage terms are separate. The procedural car sound already responds to gear, surface and wheel slip. |
| [Clipper2][clip] · Boost Software License 1.0 | The [archived original][oldclip] directs development to PolyClipping's C++ project. Avoid adding a native bridge when the existing offline polygon process passes. |
| [pyproj][pyproj] · MIT | Good candidate for a future Czech S-JTSK elevation dataset. Its native PROJ library and grid resources add no benefit to our already local WGS 84 tangent plane until that input arrives. |

## Security and reproducibility

- Inspected repository metadata, current source revisions, available licences and release notes. Examined file listings and available package or action manifests and queried public repository advisories for 22 shortlisted projects. This is a dependency screen. It cannot certify code or third-party binaries as safe.
- Verified eight exact Python package versions against the GitHub Advisory Database on 16 December 2026. No matching reviewed advisory was returned for the tested versions below. As a control, querying the older Pillow 12.3.0 returned twelve matches. Upstream [Pillow][pillow] lists fixes including [GHSA-654x-cwwv-5j9c](https://github.com/advisories/GHSA-654x-cwwv-5j9c) in 13.0.0. Repeat at installation time. These queries do not cover every bundled native library or private report.
- Keep data conversion isolated. Shapely includes a native GEOS dependency and wheels can include native code. Use trusted wheels, pin versions and verify hashes per platform. The project keeps the map archive hash in the [rebuild procedure](../unity/Tools/Smichov/data/SURROUNDINGS.md). Never import an unknown Unity project, editor extension or binary just to view its art. Editor code can run on import.
- OSM-derived spatial data is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), via Protomaps, under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). PMTiles implementations use BSD-3-Clause, mapbox-vector-tile uses MIT and Shapely uses BSD-3-Clause. Retain dataset-specific credits with exports.
- GameCI image tested was `unityci/editor:ubuntu-6000.3.30f1-windows-mono-4.0.0`. The extracted editor layer SHA-256 was `7b6f01e317a9a5208b70b707867ff80adac5d05d9e67716f947594e50006a270`. Digest comparison checks identity. Keep activation and sign-in on an authorized machine. Never commit an editor installation, license file, password or service token.

To repeat the Python version check with the GitHub CLI, inspect the output for each package. A request error is an unknown result.

```sh
for pkg in pmtiles@3.8.2 mapbox-vector-tile@2.3.0 shapely@2.2.0 numpy@2.3.5 \
  protobuf@7.37.0 pyclipper@1.4.0 pillow@13.0.0 fonttools@4.61.1
do
  echo "$pkg"
  gh api -X GET advisories -f ecosystem=pip -f "affects=$pkg" --jq '.[].html_url' || exit 1
done
```

[pm]: https://github.com/protomaps/PMTiles/tree/2a924423ca7db9a17157e5b17cb50437ac2c5f62
[mvt]: https://github.com/tilezen/mapbox-vector-tile/tree/a0456c4596474e012d6c28ee6b212eb1018afc3d
[sh]: https://github.com/shapely/shapely/tree/243d410180d4b1a79464ad057b50348659ef966d
[docker]: https://github.com/game-ci/docker/tree/3e6cdc9fc2858b7a6da08d2dbbcc8d1adc4ed433
[lod]: https://github.com/Whinarn/UnityMeshSimplifier/tree/53fdb3122645bcd3ad2c258235200dff3dfbaa9b
[gltf]: https://github.com/KhronosGroup/UnityGLTF/tree/83f59f16035fc4c45343b16ca65088573a12f671
[osm]: https://github.com/tordanik/OSM2World/tree/8a1c17e6a25f5238ca532c9460f69401151b4fd7
[steam]: https://github.com/ValveSoftware/steam-audio/tree/b93101c9dc1c80c7489b15755aea3e2b69873077
[cine]: https://github.com/Unity-Technologies/com.unity.cinemachine/tree/db5799b417f935c83f3035e8bf8e166579d58e06
[input]: https://github.com/Unity-Technologies/InputSystem/tree/2fdaceac36f14640cfd84705f6a1066ea8fcc1a8
[tools]: https://github.com/Unity-Technologies/UnityDataTools/tree/1eb37f9a9046be34a6a7cc5c2683f8a0a0e7c33a
[builder]: https://github.com/game-ci/unity-builder/tree/0f5bb589bc44895b88a5ce023182e4271420cf54
[runner]: https://github.com/game-ci/unity-test-runner/tree/bc6f9fd0366fedf9f18b938c5e7a8e9d9714269a
[cesium]: https://github.com/CesiumGS/cesium-unity/tree/911ea912e59c11f492956d7756fa46c7f5ce74cd
[plateau]: https://github.com/Project-PLATEAU/PLATEAU-SDK-for-Unity/tree/a9830e9a86e8c5b28486ab0e318714ca4a20364c
[rvp]: https://github.com/JustInvoke/Randomation-Vehicle-Physics/tree/192ba860c3c92a16363ffe87fb943dc282e62398
[vfx]: https://github.com/Unity-Technologies/VisualEffectGraph-Samples/tree/bcd800405c1b019654a0af3b4b8bd68fec590b4b
[fmod]: https://github.com/fmod/fmod-for-unity/tree/da38d508a55f50e9d002d69619ac0f92276dd991
[clip]: https://github.com/PolyClipping/Clipper2/tree/7f9b3ac6161372e73c741c08b7342a96367a4170
[oldclip]: https://github.com/AngusJohnson/Clipper2/tree/4be4655694d7e15e76ac6bfe9024fa534eed3428
[pyproj]: https://github.com/pyproj4/pyproj/tree/64ad8058a370cf86a2f3a0b9dc3a18474656ffcd
[pillow]: https://github.com/python-pillow/Pillow/tree/033fe7eeb5e6249b54590a1231083683e62582d2
[urp]: https://github.com/Unity-Technologies/Graphics/tree/557f6ac22b948284f57ffae6a789751fd1f63620/Packages/com.unity.render-pipelines.universal
[style]: https://github.com/tordanik/OSM2World-default-style
[activation]: https://github.com/game-ci/documentation/blob/1e598e78da0384ae319f4d55454c6d9b010ab5a1/docs/03-github/02-activation.mdx

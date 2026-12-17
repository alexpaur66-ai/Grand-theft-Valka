# StreetLab · Visibility

## Baked distance batches

[Compare matched street, valley and residential views](../../../../docs/unity/Distance-equivalence.jpg) rendered offline with the same camera and lighting.

`Architecture/Distance.bytes` has 51 opaque batches, up from 40. The
[baker](../../Architecture/distance_batches.py) groups the two long terrain
strips into 1,350 m bands and bisects wall batches of at least 9,000
triangles along their longest horizontal axis. The split balances
triangle counts and keeps whole buildings together. The existing Unity
loader gives each group its own renderer bounds.

The audit compares the same 190,805 triangles with exact position, winding,
normal, UV and colour bytes. It checks material and shadow metadata, batch
order and face order within each partition. Sharing identical vertices brings
the mesh streams from 12,757,090 to 12,235,254 bytes, excluding renderer
overhead. The largest batch's decode buffer falls from 1,804,464 to
877,500 bytes. The compressed pack grows by 5,988 bytes.

| Distance pack only | Views | Mean submitted triangles | Mean visible renderers |
| --- | ---: | ---: | ---: |
| Route chase camera | 320 | 83,408 → 63,894 (−23.4%) | 14.14 → 15.28 |
| Pavement views | 308 | 77,240 → 58,484 (−24.3%) | 11.71 → 13.20 |

Every sampled view retains the same potentially visible triangles. The
camera audit uses frustum bounds and measures submitted geometry.
Fourteen matched Vulkan views in daylight and dusk had identical pixels.
Six daylight views also matched with one draw per visible mesh. In the
largest sampled drive view, the forward pass submitted 41,132 fewer
triangles with one extra draw, and the two shadow cascades submitted
44,316 and 50,492 fewer triangles with three fewer draws in total.
Windows frame times require a native run.

```sh
python3 -I -B -m unittest discover -s unity/Tools/StreetLab/Visibility -p 'test_*.py'
python3 -I -B unity/Tools/StreetLab/Visibility/audit_bake.py /path/to/original/Resources
```

Supply the unsplit `Architecture/Distance.bytes` from the parent bake
under the original resource root to check exact equivalence.

## Original study and reproduction

The archived counts and prototype below are from main at `5c8d8d5`.
Point the scripts to that revision's resources to regenerate the published
data. The console check accepts the same resource directory as its argument.
[Tasks 380–382](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7796935026)

```sh
export STREETLAB_RESOURCES=/absolute/path/to/5c8d8d5/unity/Assets/PragueDrive/Resources
python3 -I unity/Tools/StreetLab/Visibility/trace.py --step 10 --csv trace.csv --json trace.json   # ~21 s
python3 -I unity/Tools/StreetLab/Visibility/evaluate.py --step 10 --cell 256 --packs Architecture/Distance --json results-distance.json   # ~2.5 min
python3 -I unity/Tools/StreetLab/Visibility/evaluate.py --step 10 --cell 128 256 --json results-all.json   # ~5 min
dotnet run --project unity/Tools/StreetLab/Visibility/check -c Release -- "$STREETLAB_RESOURCES"
```

Python 3 with numpy (already used by HillHeights); .NET 8 SDK for the check. Times are from this 4-core cloud container.

## What was traced (380)

`MeshLibrary.Load` makes one `MeshRenderer` per pack batch, and Unity frustum-culls each renderer by its whole bounding box. A batch is therefore drawn in full whenever any corner of its box is in view. [packs.py](packs.py) reads the 19 street packs that `PragueGame` loads for the free drive (753 batches, 2,555,362 triangles; cars, cabins, flats, crowd and traffic templates are left out). [trace.py](trace.py) replays camera poses and counts, per pose:

- **submitted**: triangles in batches whose box meets the view frustum (what Unity draws);
- **needed**: triangles whose own box meets the frustum (a conservative upper bound of what could appear; occlusion by buildings is ignored, so the real need is lower).

Poses, from the code at `5c8d8d5` unless marked:

- **Drive**: every 10 m along `Route.csv` from Anděl (s = 0) to the end of Na Konvářce (s = 2,427 m), 243 poses. Chase view 0 of `DriveCamera` at rest: 6.05 m behind, 2.45 m up, looking 4.2 m ahead at 0.9 m, vertical FOV 57°, near 0.08 m, far 780 m (`PragueGame.SetScene`). Aspect 16:9 is assumed. Road grade, orbit and wall pull-in are ignored.
- **On foot**: every 10 m on s = 0–400 m (Anděl, Plzeňská, start of Radlická) and s = 2,068–2,427 m (Na Konvářce), 6.5 m to the right of the drive line at 1.65 m eye height, looking ahead, back, left and right: 308 poses. The offset and eye height are assumptions, not the walking model.

Results ([trace.json](trace.json), per pose in [trace.csv](trace.csv)):

| | Drive | On foot |
| --- | --- | --- |
| Renderers drawn, mean | 214.8 | 140.4 |
| Submitted triangles, mean / max | 793,626 / 1,235,495 | 572,074 / 1,305,809 |
| Needed triangles, mean / max | 527,934 / 963,777 | 301,871 / 861,302 |
| Submitted outside the view | 33.5 % | 47.2 % |

By street, the share outside the view is highest on Plzeňská when driving (67 % over 22 poses) and on Plzeňská and Radlická on foot (58 %). By pack, `Architecture/Distance` causes the largest share when driving (23.5 %), followed by `Smichov/Houses` (21.7 %), `Smichov/Street` (17.8 %) and `Smichov/Foliage` (17.6 %). The worst single batches are the two `Smíchov outer terrain` meshes (850 × 4,052 m boxes, 4.8 % and 4.5 % of the waste) and `Block 2 0 0` (690 × 529 m). When driving, 74 % of the Distance pack's submitted triangles are outside the view.

## Prototype (381): split wide batches into 256 m cells at load

[cluster.py](cluster.py) (reference model) and [Runtime/MeshCells.cs](Runtime/MeshCells.cs) (runtime version) split a batch whose plan box is wider than 160 m into world-aligned 256 m squares by triangle centroid. Each cell keeps the batch's material, part and streams; vertices on a cell border are copied; triangle order inside a cell is unchanged. The runtime version only splits `Architecture/Distance`, the largest single hotspot, and never a `shadow` part.

Measured on the same poses ([results-distance.json](results-distance.json)):

| | Today | Distance split at 256 m |
| --- | --- | --- |
| Renderers in the scene | 753 | 1,053 |
| Drive: submitted triangles, mean / max | 793,626 / 1,235,495 | 744,260 / 1,156,328 (−6.2 % / −6.4 %) |
| Drive: renderers drawn, mean | 214.8 | 245.2 |
| Foot: submitted triangles, mean / max | 572,074 / 1,305,809 | 527,047 / 1,235,328 (−7.9 % / −5.4 %) |
| Foot: renderers drawn, mean | 140.4 | 173.3 |
| Largest saving at one pose | | 81,519 (drive), 88,251 (foot) |
| Poses that submit more | | 0 |
| Missed-visible triangles | | 0 (needed counts identical at every pose) |
| Mesh memory (positions, normals, UV, colour, 16/32-bit indices) | 152,706,648 B | 152,962,860 B (+256,212 B, +0.17 %) |

The split cannot hide a triangle: each cell's box contains every triangle in it, and the tests and the evaluation check the needed counts pose by pose.

Splitting every wide batch in all 19 packs saves more but draws many more renderers ([results-all.json](results-all.json)):

| All 19 packs, limit 160 m | Renderers | Drive submitted / drawn, mean | Foot submitted / drawn, mean |
| --- | --- | --- | --- |
| Today | 753 | 793,626 / 214.8 | 572,074 / 140.4 |
| 256 m cells | 1,587 | 700,293 (−11.8 %) / 360.4 | 466,388 (−18.5 %) / 245.5 |
| 128 m cells | 2,931 | 665,014 (−16.2 %) / 559.8 | 433,198 (−24.3 %) / 389.6 |

Both have 0 missed-visible triangles and no pose that submits more. It is recorded as an option, not proposed here, because the cost of extra draw calls on the target PC was not measured.

**C# check** ([check/Program.cs](check/Program.cs)) compiles `MeshPack.cs` and `MeshCells.cs`, reads the real `Distance.bytes` and `Konvarce.bytes`, and checks that every source triangle comes out exactly once with identical position, normal, UV and colour, and that a pack outside the list passes through untouched. Result: Distance 40 → 340 batches, 190,805 → 190,805 triangles, 328,233 → 335,350 vertices (+2.2 %), split time 101.7 ms in Release on this container (load time only; nothing per frame). Konvarce 5 → 5 batches, unchanged.

## Archived load-time experiment (382)

[hooks.diff](hooks.diff) records the experiment against `5c8d8d5`.
It adds `Packs/MeshCells.cs` and redirects the pack consumer through
`MeshCells.Each`. The shipped pack uses the baked batches described above.

Verified in a scratch checkout of `5c8d8d5`: applies cleanly, `git diff --check` passes, `python3 unity/Tools/metadata.py` passes (297 unique GUIDs, references intact; the new `.meta` GUID occurs once), and `unity/Checks/Packs` passes. `MeshLibrary.cs` itself was not compiled (it needs UnityEngine). Renderers in Distance get one child per cell with the same batch name, so anything that looks up Distance children by name would see repeats; nothing in `Assets/` does at `5c8d8d5` (`MeshLibrary.Load`'s `onBatch` callback is not used for that pack).

## Projects reviewed (380)

Checked 2026-12-17 by `git clone` at the commits below (the GitHub API refused other repositories from this container, so advisories could not be queried; none of the three has a `SECURITY.md`).

| Project | Commit, date | Licence | Dependencies | Maintenance | Use here |
| --- | --- | --- | --- | --- | --- |
| [zeux/meshoptimizer](https://github.com/zeux/meshoptimizer/tree/67a14bf4845963b35b67f857234ab3baf62260d9) | `67a14bf`, 2026-12-12; latest tag `v1.3` (2026-09-25) | MIT | Library in `src/` needs only C/C++ standard and SIMD headers; `extern/` holds glTF/OBJ loaders for its tools | Active; CI and fuzzing workflows | `meshopt_buildMeshletsSpatial` / `meshopt_buildMeshlets` cluster for GPU meshlet or ray-tracing culling. Native C++, so adopting it needs a build step or a native plugin; not done. Its small fixed-size clusters fit GPU-driven pipelines, not one-renderer-per-batch Unity culling |
| [nvpro-samples/nv_cluster_builder](https://github.com/nvpro-samples/nv_cluster_builder/tree/2c5634b1b51e1fb2e43cfc630c590d6807372ce0) | `2c5634b`, 2025-11-11 | Apache-2.0 | C++20 standard library | **Archived**; README says core ideas moved to meshoptimizer | Not used |
| [zeux/niagara](https://github.com/zeux/niagara/tree/4a6e611ffe68ecdead6ca86b665dd9cf0093b472) | `4a6e611`, 2026-12-08 | MIT | Vulkan 1.4 SDK; submodules glfw, volk, meshoptimizer, glm, fast_obj, cgltf | Active (streamed) | Reference for GPU frustum, cone and depth-pyramid occlusion culling (`src/shaders/drawcull.comp.glsl`, `clustercull.comp.glsl`). Vulkan renderer, not portable to URP without a custom pipeline |

Conclusion: no package is needed for the measured hotspot. A plain grid split, written here from scratch, removes most of the Distance waste. Occlusion culling (the remaining gap between "needed" and what is really visible behind buildings) would need either Unity's baked occlusion, which this runtime-built scene cannot use, or a GPU approach like niagara's; neither was prototyped.

## Original study limits

- Triangle counts are a proxy for vertex work. Draw-call cost, the SRP batcher and GPU time were not measured, and no native frame rate is estimated.
- Shadow casting uses its own culling against the light; not modelled. Distance batches cast shadows, so the split may also cut shadow-pass work, unmeasured.
- Plan-view poses only; road grade, the high and hood views, orbiting and the real walking path are not replayed.
- Occlusion by buildings and terrain is ignored in "needed".
- Cars, traffic, trams, crowd and the flats are not included.

# Third-party code in `Vehicles/Damage/`

## soft-mesh (SoftMeshLight)

| | |
| --- | --- |
| Repository | https://github.com/JohannHotzel/soft-mesh |
| Commit | `1a2772ffad6fa2a42751a8f64a2b5d73624c49e6` (2026-09-13, "Init"), the only commit on the default branch when read on 2026-12-19 |
| File ported | `Assets/SoftMesh/Scripts/SoftMeshLight.cs` (the CPU, permanent-dent version). The GPU `SoftMesh.cs` and `SoftMesh.compute` are not used. |
| Licence | MIT, `LICENSE` in the repository root, read in full on 2026-12-19 |
| Copyright | Copyright (c) 2026 Johann |
| Upstream Unity version | 6000.5.6f1 (per the packet brief; the upstream `ProjectSettings` were not checked). This project is on 6000.3, so the Unity side is untested there. |

### What was taken

The deformation loop: for every vertex within `maxDistance` of the impact
point, push it along the impact direction by `strength * smoothstep(1 → 0 over
distance / maxDistance)`. The clone-the-mesh-at-start idea (`Instantiate`
the shared mesh so the original is never edited) is also from upstream.

### What was changed

See the header of `DentModel.cs`. In short: no UnityEngine types, no
`Task.Run`, no allocation per hit, a cap on total travel per vertex, analytic
normals instead of `RecalculateNormals`, depth and radius scaled by impact.
Numbers (`MinImpact`, depths, radii, `MaxTravel`) are design values chosen
here, not upstream values. No `MeshCollider` is rebuilt, because the car's
contacts come from `DriveModel`, not from Unity physics.

### Licence text (MIT)

```
MIT License

Copyright (c) 2026 Johann

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Credit line for `unity/Notices/CREDITS.txt` (the officer merges credits; that file is held by #382 and #384)

```
Body dents: derived from soft-mesh by Johann (MIT), https://github.com/JohannHotzel/soft-mesh
```

# Graphics plan for the RTX 4060

Target: Unity 6000.3.30f1, URP 17.3.0, Windows PC with i5-12400F and RTX 4060 (8 GB), 16:9.
Only measurement we have: median frame time 1.2 to 2.1 ms (p95 up to 2.7 ms) at 1600x900, vsync off, at Na Konvářce (project notes). Everything below about cost is **unmeasured**; the doc quotes only what Unity's docs say. Measure each step on the PC.

## What the project already has (read from the files)
- Forward renderer, depth priming off, SSAO renderer feature present (PragueRenderer.asset); MSAA 4x, render scale 1, HDR on, soft shadows on (quality Medium), main-light shadow map 2048, 2 cascades, 90 m (PragueURP.asset).
- F4 present-day look (PresentLook.cs) already sets 4 cascades to 260 m, a larger shadow map and turns SSAO on.
- QualitySettings: mip streaming budget 512 MB, lodBias 1, anisotropic = per-texture.

## Options, biggest visual gain first
| Feature | Unity 6.3 URP facts (source) | Expected cost |
|---|---|---|
| Shadow cascades, distance, map size | Up to 4 cascades; "Increasing the number of cascades reduces the performance"; higher resolution is sharper, lower if memory or time is an issue [1]. Conservative Enclosing Sphere "is likely to improve performance" [1]. | Not measured. F4 already uses the far setting. |
| SSAO | Downsample halves the pass resolution (a quarter of the pixels): "reduces the load on the GPU significantly" but less detail. After Opaque "can increase performance" with Depth source but may over-darken. Docs rate Downsample and Blue Noise "Very high", After Opaque "Medium" impact [2]. | Not measured. |
| MSAA | 2x/4x/8x, no cost statement given [1]. | Not measured. 8x is the Ultra preset. |
| Upscaling | URP 6.3: Bilinear, Nearest, FSR 1.0, STP. DLSS and FSR 2 are marked supported only in HDRP [3][1]. STP forces TAA. | None needed at present frame times; DLSS is not an option in URP 6.3. Use render scale above 1 (supersampling) instead if headroom stays. |
| Decals | Decal renderer feature: DBuffer or Screen Space technique; screen space is recommended for tile-based GPUs [4]. | Not measured. Useful for grit, stains on roads (Anděl). |
| Volumetric fog | No first-party URP volumetric fog found. Third-party: open-source URP Volumetric Light (CristianQiu), URP Fog Volumes (sinnwrig); paid assets exist [5]. Licences not checked. | Unknown; check licence before adopting. |
| Reflection probes | URP asset has probe blending, box projection, atlas toggles (all on in the asset). Needs probes placed in the scene. | Not measured. |
| Texture streaming (8 GB) | QualitySettings.streamingMipmapsMemoryBudget (now 512 MB). Textures currently uncompressed per earlier audit; compression PR exists in project files. | Memory, not frame time. Compress first. |

## Order to try on the PC
1. F12 Ultra preset (MSAA 8x, high soft shadows, lodBias 1.5, forced anisotropic, 1 GB streaming budget): read frame time.
2. Render scale 1.25 to 1.5 via a camera/asset change once PR 367 owners agree (asset edit).
3. Decals for Anděl grit.
4. A volumetric fog candidate, after a licence check.
5. Reflection probes along the route.

## What was implemented
`QualityPreset.cs` plus F12: sets MSAA, soft-shadow quality, lodBias, anisotropic filtering and mip streaming budget at run time through URP's live asset properties. It does not edit PragueURP.asset or the global settings, and leaves shadows to PresentLook. Not compiled or run: no Unity editor in this environment.

## Sources
1. https://docs.unity.com/en-us/engine/6000.3/manual/render-pipelines/universal-render-pipeline/urp-reference/universalrp-asset
2. https://docs.unity3d.com/Manual/urp/ssao-renderer-feature-reference.html
3. https://docs.unity3d.com/Manual/resolution-scale-introduction.html
4. https://docs.unity.com/en-us/engine/6000.3/manual/visual-effects/decals/renderer-feature-decal/reference
5. https://github.com/CristianQiu/Unity-URP-Volumetric-Light , https://github.com/sinnwrig/urp-fog-volumes

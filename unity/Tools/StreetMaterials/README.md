# Street materials (tasks 233–235)

Can a free open-source project, or a small original generator, give the hill pavements a more truthful and cheaper surface than today's? This folder holds a two-project review, an original deterministic footway tile, and a measured comparison with the district's existing `Smichov/Mosaic.png` and `Smichov/Asphalt.png`. It does not repeat the façade lime study in [`../MaterialStudy`](../MaterialStudy/README.md); it reuses that study's periodic noise and measures.

**Decision: use the original tile on two directly matched hill sidewalk stretches.**

```sh
python3 -I unity/Tools/StreetMaterials/footway.py            # rewrite results.json (under 1 s)
python3 -I unity/Tools/StreetMaterials/footway.py --check    # exit 1 if results.json is stale
python3 -I unity/Tools/StreetMaterials/footway.py --preview /tmp/footway.png   # RGBA tile, outside git
python3 -I unity/Tools/StreetMaterials/footway.py --bake     # regenerate the runtime Footway.png
python3 -I -B -m unittest discover -s unity/Tools/StreetMaterials -p 'test_*.py'
```

The study requires NumPy and Pillow. It reads `Mosaic.png` and `Asphalt.png` and records its measurements in `results.json`. The separate `--bake` command writes the original runtime texture.

[Walking-height comparisons](../../../docs/unity/Na-Konvarce-asphalt.jpg) · [Material joins](../../../docs/unity/Na-Konvarce-joins.jpg)

These matched Vulkan views use the previous mosaic on the left and hill asphalt on the right. Day and wet frames use the same game geometry, light and camera for each pair. The material transition follows existing pavement edges, so the camera and tyres meet the same surface height. Map data © OpenStreetMap contributors (ODbL 1.0), adapted terrain © ČÚZK, 2026 (CC BY 4.0).

## Production pilot

The pinned [direct OSM extract](../Smichov/SouthGardens/osm-extract.json) provides the way geometry and the asphalt tags. The [archived roads](../Smichov/data/roads.json) establish which sidewalk lines went into the scene. The two overlap on the stretches described below. The street bake assigns the finish to connected groups of existing pavement triangles. Each transverse join follows a 6 m edge in the original mesh. Map data © OpenStreetMap contributors, ODbL 1.0. The sidewalk width follows the existing bake estimate.

| OSM way | Version | Game northing limits | Centreline | Pavement area |
| --- | ---: | --- | ---: | ---: |
| 141708285 | 5 | −1998 to −1974 m | 25.23 m | 44.83 m² |
| 743436349 | 4 | −1836 to −1800 m | 39.93 m | 66.49 m² |

The existing mesh only represents about 37 m of 1499269528 and flattens footbridge 1418295987 into the terrain. The crossing 1418295989 has tags in the study but its geometry is absent from the pinned direct extract used here. These features and the untagged sidewalk 909102634 are outside this pilot.

`Smichov/Footway` repeats every 2.85 m on the existing world UVs. Its alpha carries relief. The runtime uses asphalt finish 4 for the 1.2 mm relief and the existing wet-asphalt response. The bake adds two render batches by remapping 42 triangles after it writes collision and markings. The new texture uses a further 1,398,100 bytes for a full RGBA32 mip chain. For verification, keep a copy of the original `Street.bytes`, `Ground.bytes` and `Overhangs.csv` together in a baseline directory.

```sh
python3 -B unity/Tools/Smichov/street.py
python3 -B unity/Tools/Smichov/check_hill_footway.py --baseline /path/to/original/Smichov
python3 -B unity/Tools/metadata.py
```

## Target: what Na Konvářce's pavement is

From a live OpenStreetMap API read on 2026-12-17 (bbox 14.4020, 50.0520 – 14.4060, 50.0548), kept in [`osm-target.csv`](osm-target.csv) with way versions (© OpenStreetMap contributors, ODbL 1.0):

- Both Na Konvářce ways (36146454, 1475113265) are `surface=asphalt`.
- Four sidewalk/footway ways are `surface=asphalt`; two of them (1418295987, a footbridge, and 1499269528) are also `smoothness=bad`. One sidewalk (909102634) has no surface tag.
- The two mapped retaining walls (542664294, 542664297) carry only `barrier=retaining_wall`, no material, so a wall material could not be targeted from evidence. The pavement was chosen instead.

The comparison bake drew these pavements with `Smichov/Mosaic`. That placed a small-stone mosaic pattern on footways that OSM records as asphalt. The tags are mapper data. A photograph or site visit would help establish the finish more precisely.

## 233 · Two projects

Full table: [`repos.csv`](repos.csv).

| Project | Licence | What we checked | Decision |
| --- | --- | --- | --- |
| [Auburn/FastNoiseLite](https://github.com/Auburn/FastNoiseLite/tree/785f37a9ad76e283586a379675085f2063ae03f7) `785f37a` (2026-06-21) | MIT, code only | Partial clone, nothing built. `CSharp/FastNoiseLite.cs` (2,506 lines) imports only `System` and `System.Runtime.CompilerServices`; `HLSL/FastNoiseLite.hlsl` (2,324 lines) has no includes. | **Reference.** A copy-in file with no dependencies, so low risk, but the footway needs only the periodic value noise we already have. Its noise does not wrap a tile by itself. Its cellular noise is the candidate if someone later generates setts or mosaic. |
| [ambientCG](https://ambientcg.com) asphalt materials, e.g. [Asphalt033](https://ambientcg.com/a/Asphalt033) | CC0 1.0 for files and previews ([licence page](https://docs.ambientcg.com/license/)) | Licence page and the public API listing; **nothing downloaded** (task rule). 1K JPG zip 9.7 MB, 2K 35.9 MB. | **Hold.** Legally usable, but it is a photo of an unstated location, so not more truthful for Na Konvářce than an original tile, and it brings large source zips and a DirectX-to-OpenGL normal step. Useful as a visual reference for aggregate size. |

Earlier review of Material Maker, texture-synthesis, ArmorTools and others is in `../MaterialStudy/repos.csv` and is not repeated.

## 234 · Candidate and comparison

`footway.py` `footway()` builds an original 2.85 m tile (the same metres per tile as Mosaic) at 512 px, 5.57 mm per pixel. Layers: weak binder mottling (0.1–0.7 m), 4.5 cm binder tone, 1–2 px aggregate with independent chip heights, ravelled zones at 0.36 m and finer (the `smoothness=bad` look: darker, lower, pitted), and five meandering hairline cracks. Everything is periodic and fixed by seed 2331. Height goes in alpha, as the paving textures use it. It generates in about 0.1 s.

No patch or drain is drawn into the tile, because it would repeat every 2.85 m. Gullies and asphalt patches are bake decals that `Tools/Smichov/details.py` (`lay()`, lines 207 and 211) only places on the road and asphalt layers, never on pavements, so a footway material neither hides nor misaligns them.

Numbers from [`results.json`](results.json):

| Measure | Mosaic (existing pavement) | Asphalt (existing road) | Candidate footway |
| --- | --- | --- | --- |
| Tile, px, mm/px | 2.85 m, 680, 4.19 | 4.7 m, 768, 6.12 | 2.85 m, 512, 5.57 |
| Luminance mean / std | 123.6 / 54.0 | 89.1 / 17.3 | 104.3 / 11.6 |
| Seam ratio, luminance (≈1 seamless) | 2.44 † | 1.05 | 0.94 |
| Close repeat, max autocorrelation 0.25 m to half tile | 0.599 ‡ | 0.044 | 0.049 |
| Period visible at range: 0.5 m block share | 0.153 | 0.041 | 0.148 |
| Same, 1 m block share | 0.049 | 0.019 | 0.018 |
| Height/albedo correlation | 0.48 | 0.66 | 0.49 |
| Normals at shader relief: mean tilt, p99, max | 0.0007°, 15.05°, 22.81° (2.9 mm) | 0°, 2.21°, 3.65° (1.2 mm) | 0°, 1.84°, 3.40° (1.2 mm); at 2.9 mm 0°, 4.43°, 8.17° |
| Contrast kept at mip 1 / 2 / 4 | 0.89 / 0.79 / 0.60 | 0.62 / 0.40 / 0.16 | 0.85 / 0.62 / 0.32 |
| Full mip chain, RGBA32 | 2,465,840 B | 3,145,720 B | 1,398,100 B (BC3: 349,525 B) |

† Mosaic's wrap edge falls on a joint line between stones. A 2 × 2 tiled view showed no visible seam; the regular joint grid confounds this measure. ‡ Expected for a regular stone grid; it is the mosaic pattern, not an error.

Reading it:

- **Truth:** the candidate matches the mapped surface (asphalt, partly bad), where Mosaic does not.
- **Tiling:** at 1 m the candidate's period shows as little as the road Asphalt (0.018 vs 0.019) and less than Mosaic (0.049). At 0.5 m it is level with Mosaic and above Asphalt: the ravelled zones and cracks are the features that could reveal the 2.85 m period from walking height. The shader's world-space `_StreetMask` darkening and wetness (768 × 2,352 m, `PragueSurface.shader` around line 564) varies across tiles and should mask much of it; not checked in Unity.
- **Mips:** the candidate keeps more contrast deeper in the chain than Asphalt (0.32 vs 0.16 at mip 4), because the ravelling sits at 0.36 m. Normals fade to under 0.1° by mip 3, as intended by the shader's own 17–32 m relief fade.
- **Normals and roughness:** unbiased, gentler than Mosaic. The shader derives gloss from the wetness mask, not from a texture channel, so the tile changes roughness only through height-driven puddle terms that today apply to setts (`stone`) only.
- **Cost:** 43 % fewer bytes than Mosaic uncompressed at the same import settings; 86 % fewer as BC3. Same material path, sampler count and shader branch.

## 235 · Decision and hook

- **Adopt neither project.** FastNoiseLite: nothing to gain for this tile; keep as reference. ambientCG: not location-true, heavy, nothing downloaded.
- **Use the original tile on the production pilot.** The two specified stretches have both matching pavement geometry and asphalt tags. Separate render batches allow them to use asphalt finish 4 while sharing the existing pavement geometry.
- Keep Mosaic for Anděl and Plzeňská; this study says nothing against it there.

## Limits

The original study uses luminance and box-filtered mips. It tuned the tile against the same measures it reports. A 2 × 2 tile view showed faint lattice-aligned flecks from the 2 px noise cells. In the production pilot's offline Vulkan views at walking eye height, the flecks read as fine aggregate in daylight and after rain. The production review still needs a native Unity import and player look. Aggregate size and ravelling are design estimates.

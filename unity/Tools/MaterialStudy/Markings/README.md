# Road marking study (tasks 299–301)

Can a free open-source tool make Anděl's road paint read better at a distance, wear believably and stay cheap? This folder holds a source-only review of three projects, an original measurement of the shipped paint texture, and an original deterministic bake of a worn zebra from the real Plzeňská crossing next to the tram platforms.

[Compare the paint from a walking eye and at 31 m](../../../../docs/unity/Plzenska-crossing-wear.jpg). The offline Vulkan views use identical cameras, trilinear sampling and anisotropy 8. In this comparison all 788,544 distant RGB pixels match. The local change adds one draw and 421 compressed bytes to the street pack.

The production pass adds local pigment wear to the Plzeňská zebra beside tram platforms A and B. It uses the existing texture and cutout, with one dedicated mesh batch. The source-only review and mip study below document the alternatives.

```sh
python3 -I unity/Tools/MaterialStudy/Markings/study.py            # rewrite results.json (under 1 s)
python3 -I unity/Tools/MaterialStudy/Markings/study.py --check    # exit 1 if results.json is stale
python3 -I unity/Tools/MaterialStudy/Markings/study.py --preview /tmp/zebra.png   # R8 worn mask, outside git
python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy/Markings -p 'test_*.py'
```

Needs numpy, Pillow and shapely 2 (the street generator's dependencies). It imports `Tools/Smichov/markings.py` (`crossing_stripes`, unchanged) for the real zebra layout and `tactile.py` for the platform tactile strips. It reads the shipped `Paint.png` and `Asphalt.png`, writes only `results.json`, and commits no image.

## 299 · Repositories

Read on 2026-12-17 at the pinned commit (`git clone --depth 1 --filter=blob:none --no-checkout`, then `git show` / `git grep`; nothing built, installed or run). Full table: [`repos.csv`](repos.csv). The GitHub API for these repositories was not reachable from this session, so open issues and advisories were not read.

| Repository | Commit | Code licence | Decision | Why |
| --- | --- | --- | --- | --- |
| [FritzsHero/RoadArchitect](https://github.com/FritzsHero/RoadArchitect/tree/d7e049b3c5b910cc93cb1ccee6992641688ed599) | `d7e049b` 2026-10-09 | MIT | exclude | Builds its own road meshes; built-in pipeline surface shaders (no URP tag found); README targets Unity 2020.3; US federal marking layouts; 832 image/model files with no separate asset licence statement found. |
| [Chlumsky/msdfgen](https://github.com/Chlumsky/msdfgen/tree/32bd963d1377f107805ca7ab2b729ca54e0285fb) | `32bd963` 2026-12-14 | MIT | reference | Distance-field masks; core is dependency-free C++, default features pull freetype, tinyxml2, libpng, optional Skia. Our bars are rectangles, so `study.py` computes the exact signed distance with shapely instead. |
| [castano/nvidia-texture-tools](https://github.com/castano/nvidia-texture-tools/tree/aeddd65f81d36d8cb7b169b469ef25156666077e) | `aeddd65` 2020-12-21 | MIT (vendored codecs carry their own) | reference (idea) | Discontinued and archived. `FloatImage::scaleAlphaToCoverage` documents coverage-preserving alpha mips; Unity's importer already offers the same idea, so nothing needs installing. |

## 300 · What the shipped paint does at a distance (measured offline)

The 128 × 1,024 RGBA texture uses trilinear filtering, repeat wrap and anisotropy 8. The shader clips below 0.47. A zebra bar spans 0.51 m over 128 pixels, a lane dash 0.135 m. The complete box chain occupies 699,068 bytes, including the 1 × 4, 1 × 2 and 1 × 1 tail. For non-power-of-two masks, the filter includes partial edge texels.

At texel centres the alpha-test coverage is as follows. "Scale to target" uses the smallest multiplier that reaches the base coverage, subject to the available texel count.

| Mip level | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current | 0.832 | 0.873 | 0.880 | 0.900 | 0.961 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Scale to target | 0.832 | 0.832 | 0.832 | 0.832 | 0.832 | 0.836 | 0.844 | 0.875 | 1.000 | 1.000 | 1.000 |

For each distance, the experiment samples both neighbouring levels **bilinearly at the same normalised UV**, blends the two alphas and then applies the cutout. The sample grid uses the level-zero texel centres. The 68° vertical field of view, 1080 px height, estimated 1.1 m driver eye and 1.65 m walking eye set the footprint. Anisotropy limits the level estimate. This is a software comparison, with no claim of matching a particular GPU’s choice of taps.

| Driver | 5 m | 10 m | 15 m | 20 m | 30 m | 40 m | 60 m |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Zebra bar mip | 0.65 | 1.83 | 3.00 | 3.83 | 5.00 | 5.83 | 7.00 |
| Coverage relative to mip 0, current → scaled | 1.03 → 1.01 | 1.07 → 1.02 | 1.11 → 1.02 | 1.17 → 1.04 | 1.20 → 1.07 | 1.20 → 1.14 | 1.20 → 0.98 |
| Lane dash mip | 2.57 | 3.75 | 4.92 | 5.75 | 6.92 | 7.75 | 8.92 |
| Coverage relative to mip 0, current → scaled | 1.10 → 1.02 | 1.16 → 1.04 | 1.20 → 1.07 | 1.20 → 1.13 | 1.20 → 1.02 | 1.20 → 1.18 | 1.20 → 1.20 |

The original texture fills in with distance. The scaled texture can overfill too. At 60 m, a lane dash uses levels 8 and 9 and both versions cover 1.20 times their base area. In the scaled series, the lowest driver Weber contrast is 4.58 for a zebra at 60 m. The highest is 5.59 for a dash at 60 m. Scaling texel-centre coverage alone cannot guarantee equivalent results after filtering. The game keeps the shared texture importer unchanged and varies only the close-up pigment at this crossing.

## 301 · Prototype raster before street clipping

`bake_part()` takes the production layout of route crossing 8 (Plzeňská at route metre ≈98, beside tram platforms A and B): 16 bars, 29.376 m² of paint. It finds the 2 carriageways under it, places 4 estimated wheel paths (lane centre ± 0.78 m half track), and bakes an R8 mask at 2 cm/px (288 × 800):

- exact signed-distance edge (1 px antialiasing) from the bar polygons;
- wear: Gaussian wheel paths (σ 0.17 m, up to 55 % loss) modulated by two seeded value-noise octaves, plus 6 % overall grain. All constants are design choices, not measurements of the real crossing.

| Check | Result |
| --- | --- |
| Deterministic | two runs byte-identical; SHA-256 in `results.json` |
| Overlap with tactile strips / platform polygons | 0 m² / 0 m² |
| Paint left vs fresh | 96.4 % of fresh pixels still pass the clip |
| Contrast in the wheel paths | 3.26 vs 5.59 fresh (58 %, floor 50 %) |
| Coverage, level 0 → level 5 | current 0.308 → 0.280 (thin bars erode); preserved 0.308 → 0.311 |
| Storage | 307,189 bytes R8 with mips for this one crossing |

Shipping similar raster masks for all 13 route crossings would take about 4 MB. The production finish below uses the same four path estimates with the installed mesh and a shader pigment blend.

## Installed Plzeňská crossing

The zebra follows the crossing at route metre 97.96. Clipping to the road and clearing the rails produces 15 visible bars and 25.805 m² of paint. Two bars split around the rails. The sixteenth nominal rectangle lies almost entirely on the north sidewalk, and its remaining 0.015 m² of asphalt lies within the existing kerb setback. This was the case before applying wear.

`Smichov/markings.py` puts the zebra's 183 existing triangles in a single `Andel zebra` batch. The original positions, normals, UVs and colours go into that batch. `MeshLibrary` applies the local paint finish, and `PragueSurface` shades four estimated tyre paths between the two carriageways. The path edges fall off smoothly over about 0.3 m. A shallow irregular edge and the original paint grain vary the pigment. The effect begins to fade at 6 m and reaches zero at 18 m. The original alpha feeds the same 0.47 cutout in the visible, depth and shadow passes.

The installed patch adds one draw and 421 compressed bytes using the existing paint texture. The test checks the clipped footprint, all 15 bars and clearance from the platform and tactile polygons. A PD01 audit compared the selected and remaining paint triangles to the original batch and checked all 229 unrelated batches byte-for-byte. The PG01 contact map stayed byte-identical.

## Verification limits

- The paint wear shape and track widths are artistic estimates from the mapped carriageways.
- Matched frames use the shipped surface shader in an offline Vulkan harness. Unity importer and live Windows player behaviour remain unverified.
- Repository issue trackers, advisories and release binaries were outside the source-only review.

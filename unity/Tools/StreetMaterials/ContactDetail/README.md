# ContactDetail (tasks 404–406): asphalt chippings at arm's length

When the player crouches by the car or steps onto the Na Konvářce road, the asphalt (`Smichov/Asphalt`, 4.7 m per 768 px tile, **6.12 mm per texel**) is magnified: at 1.3 m from a 1920 × 1200 frame with a 60° vertical field of view one screen pixel covers **1.64 mm** of road (`results.json` `texel_density`), so each texel spans almost four pixels and the chippings blur. This packet adds an original second layer instead of a bigger base texture: a 0.64 m tile at 256 px (**2.5 mm per texel**) of fine chippings and binder voids, sampled in world space on a lattice turned 23° to the road grid. Geometry, UVs, joins and the base textures are unchanged; only finish 4 pixels shade differently.

Research on three open-source tools is in [RESEARCH.md](RESEARCH.md); none was adopted.

![Near (top) and oblique (bottom) rows; per row: day base, day with detail, wet base, wet with detail](views.jpg)

`views.jpg` comes from the numpy ground-plane renderer in `contact.py`, not Unity. Each cell is a 320 × 200 crop from the centre of a 1920 × 1200 frame: top row eye 1.0 m, pitched 50° down (road at 1.2–1.4 m); bottom row eye 1.7 m, pitched 9° down (road at 6.7–28 m).

## Run

NumPy and Pillow, from the repository root:

```sh
python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py            # rewrite results.json (about 15 s)
python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py --check    # exit 1 if stale
python3 -I unity/Tools/StreetMaterials/ContactDetail/contact.py --views /tmp/views.jpg --tile /tmp/ContactDetail.png
python3 -I -B -m unittest discover -s unity/Tools/StreetMaterials/ContactDetail -p 'test_*.py'
```

## How the layer works

- `detail()` builds the tile from `MaterialStudy/study.py` periodic value noise (seed 4041): exposed chips at 5 and 10 mm cells with their own colour and height noise, 2.5 mm binder voids, an 8 cm binder film. R is an albedo multiplier, G a height offset. Both are recentred to a mean of 128.0 (`albedo_mean` 128.0, `height_mean` 127.999), so the full box mip chain ends at neutral grey: the layer fades to no change at range without a distance fade or branch.
- Shader use (installer below): `paint.rgb *= 1 + 0.5 (2 R − 1)`; height for `TextureRelief()` becomes `texel.a × 1.2 mm + (G − 0.5) × 1.0 mm`. The existing near-view fade (17–32 m) and wet damping of the relief apply unchanged.
- The mip chain is built down to 1 × 1 (9 levels for 256 px) with a 2 × 2 box filter, and the renderer samples it trilinearly with bilinear taps. #243's `study.py` stopped at 1 × 8 and sampled nearest; this does not reuse that code.

## Measured (`results.json`, offline renderer)

| | Base only | With detail |
| --- | ---: | ---: |
| Texel size on the road | 6.12 mm | 6.12 + 2.5 mm |
| Oblique view, RMSE vs 4 × 4 supersampled reference (8-bit), all ground / beyond 15 m | 3.065 / 1.378 | 3.134 / 1.444 |
| Oblique view, shimmer for a 2 cm camera step (mean abs 8-bit), all / beyond 15 m | 0.961 / 0.112 | 1.008 / 0.119 |
| Near view, RMSE vs 4 × 4 reference | 0.421 | 2.686 |
| Albedo correlation of two neighbouring 4.7 m periods (1.0 = exact repeat) | 1.0 | 0.747 |
| Added texture memory, full chain | – | 349,524 B as RGBA32 (current import: `textureCompression: 0`); 174,762 B as RG16; 87,408 B as BC5 |
| Added per finish-4 pixel | – | 1 texture fetch, 0 samplers (reuses `sampler_BaseMap`), about eight ALU operations; not compiled |

Reading it: the layer costs almost nothing at range (oblique numbers move by under 0.07 in 8-bit) and breaks the base period by a quarter. Close up it adds real sub-texel detail; the near RMSE rise means some of that relief is finer than one pixel at 1.3 m, so a 4 × 4 supersampled frame differs. Energy kept per mip, albedo: 1.0, 0.81, 0.60, 0.48, 0.38, 0.30, 0.15, 0.08, 0 (base asphalt luminance: 1.0, 0.62, 0.40, 0.25, 0.16, 0.09, 0.05, 0.03, 0.01, 0). Tile seams: ratio 0.887 albedo, 0.928 height (≈ 1 is seamless). Albedo and height correlate at 0.89 because exposed chips are both lighter and higher; on wet near views this gives small glints on chip tops (right edge of the top-right cell).

## Integration (not applied)

[`install.py`](install.py) is an anchored installer against main `a845ffa`: eight exact anchors, each must occur exactly once or nothing is written; a second run refuses because the tile exists.

```sh
python3 -I unity/Tools/StreetMaterials/ContactDetail/install.py --dry-run
python3 -I unity/Tools/StreetMaterials/ContactDetail/install.py
python3 -B unity/Tools/metadata.py --write && python3 -B unity/Tools/metadata.py
```

It writes `Resources/Smichov/ContactDetail.png` (256 × 256 RGBA, B = 128, A = 255) and edits `PragueSurface.shader` (property, `TEXTURE2D`, an 11-line block before `TextureRelief` in the pavement branch, finish 4 only), `MeshLibrary.cs` (load and `SetTexture`, 3 lines) and `metadata.py` (`ContactDetail` linear and repeat). Tried in a scratch worktree at `a845ffa`: all anchors matched once, `git diff --check` passed, `metadata.py --write` added one GUID and the check passed (304 GUIDs, 114 resource keys), the meta reads `sRGBTexture: 0`, `wrapU: 0` (repeat), `enableMipMap: 1`, and the written PNG channel means are 128.0.

The block applies to every material with finish 4; per [`../README.md`](../README.md) that is the asphalt finish, which the Na Konvářce footway pilot (`Smichov/Footway`) also uses. Which other baked surfaces carry finish 4 was not traced here. The shader block reads `sampler_BaseMap`, whose wrap is repeat for both `Asphalt` and `Footway` in `metadata.py`.

## Still needed

- **Unity editor or player check: not run.** Shader compile, URP variant count, Unity's own mip generation (the neutral mean assumes a box-like filter) and a native look at 1.3 m, at 10–30 m and in rain.
- Anisotropic filtering (the base import uses aniso 8) would sharpen both layers at grazing angles; the offline renderer is isotropic, so its oblique frames are softer than Unity's.
- The chip size and colour are design estimates for a fine asphalt surface course, not measured on Na Konvářce. No photograph of the actual road was used.
- Setts (finish 5) and mosaic (finish 6) are left as they are.

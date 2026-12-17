# Material study (tasks 152–154)

Can free, permissively licensed open-source texture tools save art time on Smíchov surfaces (weathered timber, cut stone, plaster, painted metal)? This folder holds the repository review, a small offline tile maker and tester written here, and a measured comparison with the district's existing lime render `Smichov/FacadeLime.png`.

**Decision: hold.** Don't adopt any of the external tools, and don't replace `FacadeLime`. The reasons are below. The tester is useful as it stands for any future façade tile.

```sh
python3 -I unity/Tools/MaterialStudy/study.py            # rewrite results.json (about 3 s)
python3 -I unity/Tools/MaterialStudy/study.py --check    # exit 1 if results.json is stale
python3 -I unity/Tools/MaterialStudy/study.py --preview /tmp/plaster.png   # RGBA tile, outside git
python3 -I -B -m unittest discover -s unity/Tools/MaterialStudy -p 'test_*.py'
```

It needs numpy and Pillow, the same as `Tools/Smichov/buildings.py`. It needs no network, no Unity and nothing installed. It reads `FacadeLime.png` and writes only `results.json`. The candidate tile is never committed; `--preview` writes it where you ask.

## 152 · Repositories

Checked on 2026-12-17 against the pinned commit of each default branch (`git clone --depth 1 --filter=blob:none --no-checkout`, then `git show <file>`; nothing was built or run). The full table with dependencies, security notes and overlap is [`repos.csv`](repos.csv).

| Repository | Pinned commit | Code licence | What it is | Decision |
| --- | --- | --- | --- | --- |
| [RodZill4/material-maker](https://github.com/RodZill4/material-maker/tree/8ab66fa760e241a125cfcacf54a204778d349f51) | `8ab66fa` 2026-12-05 | MIT | Godot 4 node-graph material editor, exports PNG maps | reference |
| [EmbarkStudios/texture-synthesis](https://github.com/EmbarkStudios/texture-synthesis/tree/22825ec4ad259ce2abb238dbe83a53882bd79fd7) | `22825ec` 2023-01-22 | MIT or Apache-2.0 | Rust example-based synthesis (grow a texture from one photo) | hold |
| [armory3d/armortools](https://github.com/armory3d/armortools/tree/a91678154ecc13a9b1802dd6bed462241ba15284) | `a916781` 2026-12-16 | zlib | Native 3D texture-painting application | hold |
| [mxgmn/WaveFunctionCollapse](https://github.com/mxgmn/WaveFunctionCollapse/tree/de7d22e705e816b62b4d613199d0463820fcaef3) | `de7d22e` 2026-03-21 | MIT | Tile-layout generator from small pixel samples | exclude |
| [cpetry/NormalMap-Online](https://github.com/cpetry/NormalMap-Online/tree/b806a793581cd42e31c857a28eeea8079ee583f8) | `b806a79` 2026-10-30 | MIT | Browser page: brightness → height → normal map | exclude |
| [njbrown/texturelab](https://github.com/njbrown/texturelab/tree/9c9665f1a4afa10d9b1982871728b94d1076e0c2), [azagaya/laigter](https://github.com/azagaya/laigter/tree/017467047d0ebcb95f957a44560d88e00bedbc4e) | `9c9665f`, `0174670` | GPL-3.0 | Node texture editor; 2D sprite normal maps | exclude (not permissive) |

What decided it:

- **Material Maker** is the strongest tool, but it is a GUI application. Using it means running a third-party Godot binary or building Godot, committing exported PNGs as binaries, and re-exporting through the app on every change. The nodes we would need are periodic value noise and fbm (`addons/material_maker/nodes/fbm2.mmg`), which `buildings.py` `noise()` and `study.py` already do in a few lines of numpy. Keep it as a design reference.
- **texture-synthesis** needs an example photograph that we may remix. We hold none for Smíchov plaster, and the output would inherit the photo's licence. Its README carries a maintenance note: Embark is not actively developing the crates.
- **ArmorTools** is a painting application with a large C code base, not a batch generator. Its readme at this commit lists `/editor` and `/paint` and links to `armory3d/armory`, so its layout appears to be in transition (not investigated further).
- **NormalMap-Online** derives height from brightness. On `FacadeLime` that height correlates 0.9999 with the albedo, so every stain would also become a dent. The repository also ships `javascripts/extern/ganalytics.js` (a Google Analytics loader), although `index.html` at this commit does not reference it, and jQuery 2.1.1.
- **WaveFunctionCollapse** builds tile layouts, not surface detail. No per-sample licence statement was found for its 58 sample files.

A second review on 17 December 2026 confirmed all seven pinned revisions via GitHub’s repository and commit APIs. Embark archived `texture-synthesis`. The `armory3d/armortools` URL redirects to `armory3d/armory`. The other six projects were unarchived. This verification covers commit identity and repository status only. No package or release binary is required. Issue trackers, security advisories and release binaries remain unaudited.

## 153 · Prototype

`study.py` `plaster()` is an original four-metre lime plaster tile (1024 px, 3.9 mm per pixel, the same scale and UV mapping as `FacadeLime`: `buildings.py` maps wall metres / 4). It layers warped trowel undulation (0.3–1 m), raised repair patches, 4–16 mm aggregate, 0.1–0.4 m mottling, vertical runoff, rare pits and rare hairline cracks. Every field is periodic, so it tiles exactly, and the seed fixes every pixel. It returns a grey albedo (to be tinted by vertex colour like `FacadeLime`) and a linear height for the alpha channel, the same layout the paving textures use for `TextureRelief()` in `PragueSurface.shader`. It runs in about 1.3 s.

The same measurements run on both tiles:

| Measure (from `results.json`) | FacadeLime (existing) | Candidate | Better |
| --- | --- | --- | --- |
| Luminance std (0–255) | 10.36 | 8.02 | existing has more surface character |
| Seam: share of interior row pairs that differ more than the wrap edge | 0.52 | 0.318 | both seamless (a seam scores near 0) |
| Close repetition: max autocorrelation at 0.25–2 m | 0.0963 | 0.0779 | similar, neither repeats a motif inside the tile |
| Distant repetition: 0.5 m block contrast / full contrast | 0.2084 | 0.2701 | **existing**: less of its pattern survives to distance, where the 4 m period shows |
| Variance at wavelengths ≥ 1 m | 0.0556 | 0.0761 | existing |
| Contrast left at mip 1 | 0.8204 | 0.9353 | candidate keeps more at mip 1; about a third of FacadeLime's variance (0.8204² ≈ 0.67 left) is single-pixel grain |
| Height channel | none | yes, seamless, albedo correlation 0.4602 | candidate |
| Normals at 2 mm relief | n/a (brightness as height: p99 tilt 3.84°, max 12.13°) | mean (0, 0, 0.99984), p99 tilt 2.72°, max 7.41° | candidate: no bias, gentler |

Normal convention: tangent space, +X right, +Y up the image (+V), +Z out of the wall (OpenGL / Unity). A test copies `TextureRelief()` from the shader and checks that both give the same direction on a wall, so a height channel authored here would light the same way as the paving reliefs do.

Mip cost of a full chain at 1024 px, by arithmetic (not measured in Unity). `FacadeLime.png.meta` has `textureCompression: 0` (uncompressed):

| Layout | Bytes |
| --- | --- |
| RGB, 3 bytes per pixel (existing import) | 4,194,303 |
| RGBA, 4 bytes per pixel, height in alpha | 5,592,404 |
| BC1 RGB | 699,050 |
| BC3 RGBA with height | 1,398,101 |
| Separate R8 height | 1,398,101 |
| Separate BC4 height | 699,050 |

## 154 · Decision and limits

- **Hold the external tools.** None saves time this week for a code-generated pipeline: the useful one (Material Maker) adds an application and binary exports for nodes we already have; the others need rights to example photos, are not material tools, or are not permissive.
- **Hold the candidate albedo.** It is not better than `FacadeLime` at distance (0.2701 against 0.2084) and is flatter close up (std 8.02 against 10.36). `FacadeLime` stays.
- **What is ready if wanted:** a seamless 2 mm plaster height that lights the same way as the paving reliefs. Using it needs a façade branch in `PragueSurface.shader` that reads alpha as height (shader owner's decision) and at least +1.4 MB of texture memory uncompressed (+0.7 MB as separate BC4). It would need a visual check in Unity before any decision.
- **The tester is the reusable part:** run `measure()` on any 4 m tile before it enters a bake to catch seams, internal repeats, a pattern that survives to distance, and biased normals.

Limits: luminance only (both tiles are grey and tinted per vertex); box-filtered mips, not Unity's Kaiser filter; no lighting, camera or Unity import was run; the candidate was tuned by me against these same measures, so its numbers are not an independent test; "distant repetition" is a proxy for how visible the 4 m period is, not a perceptual study.

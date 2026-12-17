# Tree study: repeated crowns on Na Konvářce (tasks 257–259)

A study tool only. It writes no game resources, changes no shared file and keeps every existing tree point, trunk and collision box. The prototype is ready for a scratch bake by the integrator.

```sh
python3 -I unity/Tools/Smichov/TreeStudy/treestudy.py           # rewrite crowns.csv and results.json (about 40 s)
python3 -I unity/Tools/Smichov/TreeStudy/treestudy.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/TreeStudy
```

Same Python stack as [foliage.py](../foliage-design.md): NumPy, Shapely and Pillow. Everything runs offline on the installed inputs and `Resources/Smichov/LeafCanopy.png`.

## Open-source projects reviewed

Source read at a pinned commit through raw files only. Nothing was installed, built or run, and no executables or assets were downloaded into the repository. Details in [repos.csv](repos.csv).

| Project | Pinned commit | Licence | Finding |
| --- | --- | --- | --- |
| [ez-tree](https://github.com/dgreenheck/ez-tree) | `dcf309b` (2026-07-16) | MIT | Best maintained. Branch tubes with one or two crossed leaf quads per leaf and stride-based LOD. Runtime three.js geometry; the caller supplies leaf textures, and the demo app's textures were not checked. Reference only. |
| [unity-procedural-tree](https://github.com/mattatz/unity-procedural-tree) | `05374e1` (2019-03-19) | MIT | Branch meshes only, no leaves described, no commits since 2019. Not adopted. |
| [proctree.js](https://github.com/supereggbert/proctree.js) | `c1ea9dc` (2017-12-28) | BSD-style header in `proctree.js` | Trunk plus twig mesh in one small file. Unmaintained since 2017. Not adopted. |

None fits our offline Python PD01 bake without adding Node or a port. The useful idea from ez-tree, leaves clustered at branch ends instead of crown-sized cards, is what the original prototype below does within our existing atlas and budget.

## How the crowns are measured

* **Trees:** all 135 lindens and black locusts that `foliage.siting()` places between stations 2,068 and 2,430 m, the Na Konvářce climb used by the [frontage survey](../Konvarce/README.md). Tier 0: 28, tier 1: 80, tier 2: 27.
* **View:** side-on, horizontal, from the nearest route point. Leaf cards are rasterised with their real UVs and the LeafCanopy alpha cutoff 0.47. Mip levels keep alpha coverage as the texture import asks (`mipMapsPreserveCoverage: 1`).
* **Two distances:** 25 m and 60 m with the on-foot lens (67° vertical in `Runtime/PragueGame.cs`) on 1,080 rows, so 3.1 cm and 7.4 cm per pixel.
* **Repetition:** each outline is cropped and resampled to 24 × 24. A crown "repeats" when its best intersection-over-union with another crown in the window is at least 0.75. That threshold is a study choice, not a perceptual measurement.
* **Gap:** share of the crown's convex hull not covered by leaves.

## Result

| On the climb | Current 25 m | Current 60 m | Prototype 25 m | Prototype 60 m |
| --- | ---: | ---: | ---: | ---: |
| Crowns that repeat (of 135) | 131 | 129 | 31 | 27 |
| Tier 0 / 1 / 2 that repeat | 28 / 79 / 24 | 28 / 79 / 22 | 5 / 2 / 24 | 5 / 0 / 22 |
| Mean best match (IoU) | 0.807 | 0.795 | 0.696 | 0.691 |
| Mean crown gap | 0.290 | 0.276 | 0.391 | 0.374 |
| Mean visible leaf area | 27.6 m² | 27.4 m² | 32.6 m² | 32.5 m² |

**Closest repeated crown today:** a tier 2 black locust (row 62 in `crowns.csv`) at station 2,365.3 m, X −51.10, Z −1,908.81, 6.48 m from the centre line, 6.3 m tall, matching row 37 at IoU 0.791. The prototype leaves tier 2 alone, so it stays. The closest repeated tier 1 crown is a black locust at station 2,085.8 m, 20.8 m off the line (row 108, IoU 0.785, prototype 0.610). Every tier 0 crown on the climb repeats today.

**Seed sweep** (one plant, 24 seeds, side view, mean pairwise IoU): tier 0 0.746 → 0.632 at 25 m and 0.735 → 0.634 at 60 m; tier 1 0.692 → 0.518 and 0.676 → 0.511. Pairs at or above 0.75: tier 0 42 % → 2 %, tier 1 13 % → 0 % at 25 m.

## The prototype

[crown.py](crown.py) is original code. `LobedTree` subclasses `foliage.Tree` and changes only `broadleaf()` for tier 0 (beyond 53 m) and tier 1 (20–53 m):

* **Tier 1:** five seeded lobes at irregular azimuths, heights and reaches, each on its own scaffold limb and short twig. The 28 leaf cards are shared out by lobe size and radiate from inside each lobe, some hanging. Light shows between lobes.
* **Tier 0:** two or three lobes from the same four cards (one crossed pair on the largest lobe), instead of four crown-sized cards crossed on one axis.
* **Budget:** trunk call, bark triangles and vertices, leaf triangles and vertices, materials and atlas cells are the same per tree. The crown is grown once at unit scale, then rescaled so its leaf card area equals the production tree's, keeping overdraw. District totals for tier 0/1 broadleaves: 85,580 bark and 34,936 leaf triangles, 432,470 m² of cards, identical. The 80 m batches therefore keep their vertex counts before the bank-path clip.
* **Unchanged:** tier 2 trees, spruces, shrubs, hedges, grass, grates, every plant position and the trunk boxes (SHA-256 in `results.json`).

## Tests

`test_treestudy.py`: equal triangles, vertices and card area over 72 synthetic plants; the bake's winding, normal and area check; breeze rows (lower row of each card in the lower half of its atlas cell); determinism; trunk vertices identical; tier 2 and other species untouched; more distinct outlines across seeds at both distances; outputs current. `treestudy.py` also runs the bake's mesh check on every prototype tree in the district.

## Integration hook (not applied)

In `foliage.meshes()` replace `Tree(plant, wood, leaves)` with a call that builds `LobedTree(plant, wood, leaves, k)`, where `k` comes from `crown.build`'s two-pass scale, then run `python3 foliage.py --geometry-only` and the ground check. This rebakes the shared foliage pack, which is the integrator's call.

## Limits and unknowns

* Nothing ran in Unity. Shading, shadows, breeze motion and real aliasing are unchecked.
* Outlines are side views from the route only; views from the pavement and from above the hill were not measured.
* The prototype shows about 18 % more leaf pixels for the same card area, because lobes overlap less. Fill cost per pixel is unchanged, but more pixels pass the alpha test.
* `spray_clip` in the real bake may drop a different set of cards near the bank path.
* The closest repeated crown is tier 2, which this prototype does not change.

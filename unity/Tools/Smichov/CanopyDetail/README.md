# CanopyDetail: the Stroupežnického street lindens (tasks 437–439)

Base: main `bc47eca`. New files only in this folder. Nothing was baked, applied or run in Unity.

![Before and after, leaves (top) and bare branches (bottom)](views.png)

`views.png`: the five southern trees of the row (z −150…−183), seen side-on from the east. Left: today's bake. Right: walk crown. Bottom: bark only, as a stand-in for a bare winter tree. Flat vertex colours, leaf cards drawn opaque (no atlas alpha), not a Unity frame.

## Run

Python 3 with NumPy, Shapely and Pillow, from the repository root:

```sh
python3 -I -B unity/Tools/Smichov/CanopyDetail/canopy.py            # rewrite results.json (~1 s)
python3 -I -B unity/Tools/Smichov/CanopyDetail/canopy.py --check    # fail if stale
python3 -I -B unity/Tools/Smichov/CanopyDetail/views.py             # rewrite views.png
python3 -I -B -m unittest discover -s unity/Tools/Smichov/CanopyDetail -p 'test_*.py'
python3 -B unity/Tools/Smichov/CanopyDetail/canopy.py --audit       # district audit, ~25 s, also needs SciPy
```

`--audit` calls `foliage.siting()`, which needs SciPy through `DriveLinks/terrain.py`. SciPy was outside the repo for this run; the committed `selection.json` keeps everything else runnable without it.

## Audit: which roadside trees look flattest on foot

Tree tiers are set at bake time by distance from the **drive route** (`foliage.siting()`: tier 2 under 20 m, tier 1 under 53 m, tier 0 beyond). A tier 0 broadleaf is a bare 4-sided pole with four crossed crown-sized cards (24 triangles). Measured with the mapped footways in `data/roads.json` (footway, sidewalk, steps, pedestrian):

| | Tier 0 | Tier 1 | Tier 2 |
| --- | ---: | ---: | ---: |
| Trees within 3.5 m of a mapped footway (254 of 2,136) | 152 | 23 | 79 |
| of them mapped OSM street trees | 60 | 12 | 56 |
| Within 9 m of the Na Konvářce centre line | 2 | 0 | 5 |
| Within 9 m of the Stroupežnického centre line | 18 | 5 | 1 |

On the Na Konvářce climb the street is the drive route, so the trees beside it are already in the detailed tier and the [TreeStudy](../TreeStudy/README.md) crowns; its remaining flat trees are off the street. The concentrated problem is **Stroupežnického**, on the walk from Anděl towards Ženské domovy (the same street the AndelFronts survey walks): a mapped linden row, 1.0–7.0 m from the sidewalk line and 4.4–8.7 m from the street centre line, 15 of 20 at tier 0 and 5 at tier 1, because the drive route is 21–118 m away. In `views.png` (left) they read as flat boxes on bare poles.

The 20 trees are the mapped `natural=tree` points that `foliage.siting()` keeps within 9 m of the Stroupežnického centre line (`selection.json`). OSM tags read for four of them on 2026-12-17 (nodes 8869314820, 8869314821, 8869314827, 8869314836; these are the Karla Engliše avenue next to it) say `leaf_type=broadleaved` and no species. The bake's species choice (linden) is kept; nothing here claims a species.

## Walk crown

`WalkTree` (subclass of `foliage.Tree`) for these 20 trees only: the tier 1 trunk, two leaning curved leaders instead of four crossed cards, five limbs with a forked secondary each, and two curved sprays per limb whose widths vary limb by limb. Positions, seeds, species, tints, the leaf atlas, the breeze rows and the trunk contact boxes are unchanged (`trunk_boxes()` reads no tier). Crown randomness uses its own sequence, so the trunk is the same as today's tier 1 trunk. Fork height is at least 2.9 m (design value) for walking headroom under curved sprays.

## Measured (`results.json`, means over the 20 trees)

| | Today | Walk crown |
| --- | ---: | ---: |
| Bark / leaf triangles per tree | 48.5 / 20.0 | 146 / 48 |
| Leaf card area per tree (overdraw and shadow-caster proxy) | 146.8 m² | 92.7 m² |
| Side leaf silhouette (4 bearings, opaque cards) | 28.8 m² | 22.5 m² |
| Crown box gap (share of crown box with no leaf) | 0.192 | 0.418 |
| Spread of silhouette area over bearings | 3.87 m² | 5.40 m² |
| Bare branches above 2.4 m, side area | 2.19 m² | 3.00 m² |
| Outline repetition, mean best IoU (24 × 24) | 0.927 | 0.816 |
| Lowest leaf above trunk base (min over trees) | 2.249 m | 2.404 m |
| Lowest leaf or limb within 4 m of the street centre | 2.289 m | 3.489 m |

- **Budget:** district foliage pack 446,713 → 449,223 triangles (+2,510) against the 450,000 limit in `foliage.bake()`. 446,713 is this tool's recount with the bake's clip and grates and matches `foliage-design.md`. Only 777 triangles remain, so this is the most that fits without raising the limit.
- **Overdraw and shadows:** card area falls 37 % and opaque silhouette 22 %; every card still passes the alpha test per pixel, so real cost follows the atlas, which was not sampled here. Shadow casters: same material, +28 leaf triangles per tree.
- **Repetition:** still above the TreeStudy 0.75 threshold for all 20 (0.816 mean), so the outlines are less alike but not yet "distinct" by that measure.
- **Wind:** every card keeps its lower row in the lower half of its atlas cell (the `PRAGUE_BREEZE` pin rule), checked per tree.
- **Sightlines and contacts:** trunks and trunk boxes unchanged; leaves over the carriageway rise from 2.29 m to 3.49 m. "Within 4 m of the centre line" is a design stand-in for the carriageway edge, not a measured kerb.

## Integration (`install.py`, not applied)

One anchored edit in `unity/Tools/Smichov/foliage.py` (`meshes()`): mapped plants that `walk_tree()` finds in `selection.json` (5 cm tolerance) are grown with `WalkTree`. Dry run by default; `--apply` writes; it refuses a second run, CRLF files or an anchor count other than 1. Tried on a scratch copy of the `bc47eca` tools tree: applied cleanly, `git diff --check` clean, and the patched `meshes()` on the 20 trees gives exactly the 3,880 triangles measured here. Then rebake `Foliage.bytes` with `python3 foliage.py --geometry-only` and run `--check-ground` (shared bake, left to integration).

## Open-source tools reviewed

TreeStudy (#223) already read ez-tree, unity-procedural-tree and proctree.js at pinned commits. Re-read on 2026-12-17 through raw files only (the GitHub API for outside repositories is blocked in this session, so stars, releases, recent activity and advisories were **not** checked):

| Project | Read now | Finding |
| --- | --- | --- |
| [ez-tree](https://github.com/dgreenheck/ez-tree) | `LICENSE`: MIT, © 2024 Daniel Greenheck; `package.json` 1.1.0, no runtime dependencies, peer `three >=0.167`, dev tools vite/prettier | Runtime three.js generator. Its idea, leaves clustered on branch tips rather than crown-sized cards, is what `WalkTree` does with our atlas. Nothing copied or installed. |
| [proctree.js](https://github.com/supereggbert/proctree.js) | `proctree.js` header: © 2012 Paul Brunt, BSD-style redistribution terms | Trunk and twig mesh in one file. Not adopted. |

No tool was installed and no code was copied.

## Still needed / unknowns

- Unity editor or player: not run. The rebake and `--check-ground` were not run (shared pack).
- The views and coverage numbers treat cards as opaque; leaf alpha at 0.47 cutoff and mips were not sampled.
- Species and pruning of the real row are unverified (OSM: broadleaved only for the neighbouring avenue). No photograph was compared.
- 777 triangles of headroom remain. Extending the walk crown to the other 60 mapped tier 0 street trees next to footways (Karla Engliše avenue, Kováků, the Anděl sidewalks) needs either a higher limit or savings elsewhere.
- The 5 tier 1 trees in the row also get the walk crown (same triangle count; they lose their crossed fans).

Sources: tree points © OpenStreetMap contributors (ODbL 1.0) via the district extract; derived `selection.json` is ODbL. All geometry is procedural.

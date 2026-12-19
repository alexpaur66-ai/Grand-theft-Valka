# PlayerSaloon Finish (tasks 431–433)

Period materials for the player's city saloon: a fine check weave on the seats, vinyl grain on the door cards and seat backs, grained dash, ribbed rubber on the steering rim, pedal pads and tyres, brushed metal on the bright trim, loop carpet and a perforated headliner. It is a bake-time pass over two pinned sources and adds no shader feature, renderer setting or geometry movement.

![Before and after: driver eye ahead, driver eye towards the passenger seat, close front-left three-quarter; overcast and low light](views.jpg)

`views.jpg` comes from the numpy rasterizer in `measure.py` (perspective-correct UVs, box mip chain, bilinear sampling, hemisphere light, flat glass tint). It is not a Unity frame. Columns: overcast before / after, low light before / after.

## Pinned sources

| | PR | Head | Identity |
| --- | --- | --- | --- |
| Coachwork (shell, wheels, door) | #308 | `2cbda4508690eab20292ef24168eb5029263ac71` | contract v3 |
| Cabin | #311 | `4001b7a55ba7cc46e4e09fb71337722cfaeebdf3` | cabin batches sha256 `a8af1996…08e1` (checked in `results.json`) |

Neither branch is changed. Before both land, make a tree with `git archive` of the two heads over main and point `GTV_SALOON_SRC` at it; after integration the folders are found beside this one. The tests that need them skip otherwise.

```sh
mkdir /tmp/saloon && git archive origin/main unity | tar -x -C /tmp/saloon
git archive 2cbda45 unity/Tools/PlayerSaloon/Coachwork | tar -x -C /tmp/saloon
git archive 4001b7a unity/Tools/PlayerSaloon/Cabin | tar -x -C /tmp/saloon
export GTV_SALOON_SRC=/tmp/saloon
python3 -B unity/Tools/PlayerSaloon/Finish/finish.py --atlas /tmp/Finish.png
python3 -B unity/Tools/PlayerSaloon/Finish/measure.py --check
python3 -B unity/Tools/PlayerSaloon/Finish/measure.py --views /tmp/views.jpg     # about 15 s
python3 -B -m unittest discover -s unity/Tools/PlayerSaloon/Finish -p 'test_*.py'
```

Needs NumPy and Pillow, plus what the pinned sources import (Shapely for the Fleet modules).

## How it works

- **Atlas** `PlayerSaloon/Finish`: 1024 × 512 RGB, eight 256 px tiles in two rows: neutral white, weave, vinyl, dash, rubber, metal, carpet, headliner. Each tile is a near-grey modulator generated here from periodic patterns and seeded periodic noise; every tile repeats every 32 texels. Nothing is copied from photos or brands.
- **UVs**: each triangle is box-projected on the dominant axis of its face normal at a per-material density, then moved by whole 32-texel periods into its tile with an 8-texel gutter. Because the tile content is periodic, the move leaves no seam within a projection plane. Triangles too big for a tile are split in four at edge midpoints until they fit (192 splits in the cabin trim); positions are interpolated, so the surface stays where it was.
- **Colour**: `PragueSurface` multiplies `_BaseMap` by the vertex colour, so vertex colours are divided by the tile's mean in linear space. Area-weighted mean colour per batch changes by at most 0.8 % (`results.json`), with 0 clipped vertices.
- **Which surfaces**: chosen by the exact vertex colours of the pinned cabin palette (`CABIN_MAP` in `finish.py`). Unlisted colours (dial faces, switches, column, lamps) get the white tile and look as before. Tyres are the dark triangles (max channel ≤ 60) of the four coachwork wheel batches.
- **Metal**: chrome and bright steel trim (420 triangles) leave `Trim` for a new `TrimMetal` batch, smoothness 0.62, metallic 0.85 (design values).
- **Untouched**: `Markings`, `Mirror`, `Glass` and the three needles are byte-identical; the anchors, needle and pedal pivots and the wheel frame are not touched; the body `Paint`, `Inserts`, glass, lamp and door batches pass through, so pine and cream still differ only in paint (wheel output is identical for both paints). No glass, mirror or door dynamics change.

## Measured (`results.json`)

| | Before | After |
| --- | ---: | ---: |
| Cabin triangles | 5,430 | 6,006 |
| Cabin vertices | 4,525 | 16,080 |
| Cabin batches (draw calls) | 11 | 12 |
| Cabin pack, gzip / raw | 41,190 / 193,758 B | 97,570 / 647,950 B |
| Wheel vertices (four batches) | 1,400 | 3,218 |
| Texture fetches per pixel | 1 | 1 |

Vertices grow because each triangle carries its own period shift; identical vertices are shared again where possible.

**Atlas memory** with mips (699,051 texels): 2,097,153 B as RGB24, which is what `metadata.py`'s default import (`textureCompression: 0`) gives; 2,796,204 B if a platform expands it to RGBA32; 349,544 B if it were imported as BC1. Compression is an import-setting choice for the integrator.

**Texel density** (texels per metre, min / median / max over triangles): weave 629 / 640 / 640 (1.56 mm), rubber 534 / 615 / 640, vinyl 489 / 512 / 512, dash 431 / 512 / 512, metal 423 / 496 / 512, headliner 400, carpet 237 / 256 / 256. The minimum is below design where a face is slanted against its projection axis.

**Mip bleed** (atlas sampled bilinearly over each tile's usable area vs the same tile mipped on its own torus): 0 at levels 0–4 (footprint up to 16 texels). From level 5 the neighbours mix in: 0.159 (linear) at level 5, 0.252 at level 8, because the tiles' means differ (white 1.0, carpet 0.53). Head-on at 1080 rows and 68° vertical field of view, level 5 starts at about 40 m for the 640 texel/m weave and 100 m for the carpet; slanted faces reach it sooner.

**Instruments**: numerals and needles stay in the unlit `Markings` batch and the needle batches, unchanged, so they read the same in low light as before (see the low-light columns). No new dial lighting was added.

## Integration (`install.py`, not applied)

After #308 and #311 are on the branch:

```sh
python3 -B unity/Tools/PlayerSaloon/Finish/install.py           # dry run
python3 -B unity/Tools/PlayerSaloon/Finish/install.py --apply
python3 unity/Tools/metadata.py --write
python3 -B unity/Tools/PlayerSaloon/Cabin/install.py --apply
python3 -B unity/Tools/PlayerSaloon/Coachwork/install.py --paint pine
```

It writes `Resources/PlayerSaloon/Finish.png` and makes one anchored edit each in `Cabin/install.py` and `Coachwork/install.py`; each anchor must occur exactly once, a second run and Windows line endings are refused. Tried on a scratch copy of main `bc47eca` with both pinned folders: both edits applied, `git diff --check` clean, a second run refused, the two installers then wrote `SaloonCabin.bytes` (12 batches, 6,006 triangles, 97,570 B) and `Saloon.bytes` (14 batches, 9,310 triangles, 104,890 B), and `metadata.py --write` gave `Finish.png.meta` with mips, sRGB, clamp and trilinear (4 GUIDs added for the new texture, folder and two packs; a second `metadata.py` run passed).

`MeshLibrary.Finish` (`Packs/MeshLibrary.cs`) already loads a batch's `texture` from Resources; `SurfaceKind` maps an unknown texture to finish 0, as for the existing untextured trim.

## Still open

- Not run: Unity editor or player. The views are offline approximations without the game's sun, shadows, reflections or tone mapping.
- The tile choice follows exact pinned colours. If #311 or Astra's gauge-glass fix changes the cabin palette, unlisted colours fall back to white (no error); `test_cabin_source_is_pinned_build` will fail and `CABIN_MAP` should be reviewed. Astra's opaque-gauge-glass fix was not on main or #311 at `4001b7a` when this was made; this packet does not touch `Glass` or `Markings`, so it should carry over.
- Box projection leaves texture seams where neighbouring faces project on different axes (seat edges, rolled dash corners).
- No new geometry was added: in the views the obvious blank areas were the dial faces and switch blocks, which stay as they are. Seat piping, stitching and door-card pleats would be the next modest geometry.
- The atlas is 2 MB under the default import; BC1 would be 350 KB but changes a shared import convention.
- Pattern scales, contrasts, densities and the metal finish are design values.

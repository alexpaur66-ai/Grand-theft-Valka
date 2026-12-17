# Near wardrobe: crowd style 2 at conversation distance (tasks 371–373)

[Matched daylight poses](../../../../docs/unity/Wardrobe-paired.jpg) · [Blue hour](../../../../docs/unity/Wardrobe-blue-hour.jpg). Each pair uses the same simulated pose and camera in the offline Vulkan renderer.

This is the original geometry study. The game uses the same shoulder fit
with lighter detailing and a slate wool dye. The proposal hook and proof
are kept for comparison. [Fitted wardrobe](../README.md#tailored-jacket-at-walking-distance)

One original, higher-detail clothing variation for the existing crowd rig: style 2 (wavy hair, glasses, shirt and tie, tailored jacket, no bag). Everything is generated with the project's own `Tailor` primitives on the existing 20-joint rig. No people, clothes, rigs or textures were imported, and no portrait was used.

[Matched close view](preview.png): left is today's style-2 mesh, right the refined one, same pose (walk, beat 0.18) and camera; top at conversation distance, bottom the shoes. This is a small offline z-buffer render of the vertex colours with flat Lambert light (`preview.py`), not a Unity frame and without the cloth atlas.

## What changes

* **Natural shoulder** (both detail levels): a smooth displacement field lowers and rounds the padded shoulder line by up to 13 mm (5 mm at 17 cm from the centre line) and pulls the tip in by up to 5 mm. Normals are carried through the field's Jacobian. Applying it to the far mesh as well keeps the near/far switch from popping: the shoulder top at 17 cm is 0.489 m on both levels (was 0.494 on both).
* **Jacket collar** (near): a collar band that rolls over the back and sides of the shirt collar and meets the existing lapels, with a cord at the fall edge and roll line. Where it crosses the jacket front it is lifted 4 mm off the jacket's own surface, sampled by rasterising the torso triangles.
* **Cuffs** (near): a buttoned shirt cuff showing about 8 mm past the sleeve, a turned facing and stitch line at the sleeve hem, and four sleeve buttons instead of two.
* **Shoes** (near): the plain shoe is replaced by a derby with a waisted sole, separate heel stack, welt, toe-cap seam, quarters, tongue, four laces and eyelets. The sole keeps the rig's toe and heel pivot points (`rig.js`: toe 0.166 m, heel −0.066 m), so the foot roll is unchanged.

Hands and fingers are byte-identical. Other styles pass through `refine()` untouched.

## Results (`report.json`)

| | today | refined |
|---|---|---|
| Near triangles | 17,436 | 21,044 |
| Near vertices | 10,190 | 13,289 |
| Far triangles | 1,576 | 1,576 |
| Near batch in a pack | 244,057 B | 297,552 B |
| Far batch in a pack | 23,031 B | 23,065 B |
| Whole `Residents.bytes` (scratch bake) | 3,454,058 B, 241,422 triangles | 3,507,538 B, 245,030 triangles |

Estimated GPU mesh memory for the refined near batch: 730,932 B (positions, normals, UVs, colours, 32-bit indices; Unity may use 16-bit indices or other layouts).

Checks with the crowd rig (`src/citizens/rig.js`, which `Stride.cs` follows):

* **Walk, 48 phases of one stride:** lowest shoe point stays within 0.4 mm of today's shoe (today 0 mm, new −0.4 to 0 mm). The largest distance from a trouser-hem vertex to the nearest shoe vertex is 39.4 mm for both, i.e. the hem/ankle relation is unchanged.
* **Seated (seat 0.45 m):** shoe on the ground in both; hem-to-shoe distance 23.0 → 19.2 mm.
* **Umbrella** (`figure.js` `umbrella(3)` shaft and handle, carried on either side, 12 phases each): new cuff stays 64.0–69.5 mm from the umbrella; collar 232 mm.
* **Collar to head:** closest approach of the new collar to rigid head and jaw vertices over 24 walking phases is 66.2 mm.
* **Seam normals:** among coincident vertices with the same joints, the new pieces have 604 pairs, worst 100.1° (hard edges at sole, heel and button caps); the existing mesh has 979 pairs, worst 137°.
* **Skin data:** all joints in 0–19, weights 0–1. New pieces are rigid on one joint each (collar on the torso, cuffs on the forearms, shoes on the feet), the same joints that carry the neighbouring cloth.

## Original proposal hook

`hook.diff` is the original zero-context diff against `5c8d8d5` for
`unity/Tools/Crowd/wardrobe.mjs` (an import and the export line). These
commands reproduce the proposal on that baseline:

```sh
git apply --unidiff-zero unity/Tools/Crowd/NearWardrobe/hook.diff
node unity/Tools/Crowd/wardrobe.mjs
dotnet run --project unity/Checks/Packs -c Release
dotnet run --project unity/Checks/Crowd -c Release
dotnet run --project unity/Checks/Umbrellas -c Release
```

Verified in a scratch checkout of `5c8d8d5`: `git diff --check` is clean; the unmodified generator reproduces the committed `Residents.bytes` byte for byte; with the diff the bake gives 24 batches, 245,030 triangles, 3,507,538 bytes; Packs, Crowd and Umbrellas checks all pass on that bake (.NET 8 SDK installed outside the repository). This PR does not rebake or change `Residents.bytes`.

## Check the fitted wardrobe

```sh
node unity/Tools/Crowd/NearWardrobe/check.mjs
node unity/Tools/Crowd/NearWardrobe/check.mjs --study --dump /tmp/nw
python3 -I unity/Tools/Crowd/NearWardrobe/preview.py /tmp/nw /tmp/wardrobe-study.png
```

The default check compares the fitted generator with the two baked style-2
batches and measures vertices used by triangles. It prints its report and exits
with an error if the bake or clearance tests fail. The `--study` flag measures
the original geometry with the corrected vertex selection. The checked-in
report and preview record the original proposal. `source.mjs` loads the
generators and outfit table through a temporary copy of `wardrobe.mjs`.

## Open-source character workflows compared (read 2026-12-17)

| Workflow | Upstream, commit | Code licence | Asset licence | Fit for us |
|---|---|---|---|---|
| [MPFB2](https://github.com/makehumancommunity/mpfb2) (MakeHuman for Blender) | `2323214`, 2026-12-15 | GPL-3.0 (`LICENSE.CODE.md`) | Bundled assets (base mesh, proxies, MHCLO clothes, rigs, poses, textures) CC0 1.0 (`LICENSE.ASSETS.md`); the team states exported output carries no code licence. Extra asset packs are installed separately and carry their own per-asset `license` field, so each pack needs its own check. | Usable under CC0 for the bundled data, but it is a Blender workflow with its own skeleton; adopting it means a new rig, which this task excludes. |
| [CharMorph](https://github.com/Upliner/CharMorph) | `ec5e13d`, 2024-10-10 | GPL-3.0 (`license.txt`) | Each character has its own licence; the bundled MB-Lab characters (from ManuelbastioniLAB) are AGPL-3.0, and their own text says models made from them must be distributed under AGPL-3.0. | Not suitable for the shipped game without an AGPL decision; also inactive since 2024-10. |

What we take from both: their clothes are separate meshes fitted over a body with shared weights (MHCLO offsets / CharMorph asset fitting). The near wardrobe follows that idea in-house: each new garment piece is built on the same joint as the cloth beneath it, so it cannot separate during motion.

## Limits

* Not run in Unity, on Windows or in the player; the preview is an offline software render.
* Only style 2 is refined; residents wearing style 2 get it at both levels after a rebake.
* The rig checks use `rig.js`; `Stride.cs` follows it but its pavement fitting of the foot is not part of these checks (the Crowd check covers that on the scratch bake).
* The new near mesh is 3,608 triangles heavier (+20.7 %) for every style-2 figure inside 20 m.
* Cloth swatches: the new pieces use the existing atlas tiles (wool, grain); no new texture.

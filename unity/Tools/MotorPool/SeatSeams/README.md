# Crossover front-door and cabin seams

[See inside the mirror housing](../../../../docs/unity/Crossover-seat-seams-details.jpg) · [Compare both doors in clear weather and rain](../../../../docs/unity/Crossover-seat-seams.jpg)

This study covers near-coincident faces around the player crossover's front doors, posts, sills, mirrors and front seats. The production generator and `Crossover.bytes` include three fit corrections to the mirrors and dashboard. The study restores the pre-fit generator in a scratch copy to reproduce the comparison.

## Method

[`seams.py`](seams.py) rebuilds the crossover in memory with `PlayerCar/build.py` (the same batches `Crossover.bytes` is baked from, including #222's wet screen and wipers), swings both front doors to 0°, 30° and 60° (`exterior.MAX_OPEN`) with the generator's own `exterior.swing`, and drops glass (transparent) and the wiper arms (separate pivots).

- **Pair:** two opaque triangles within the region |x| > 0.30 m, y 0.15–1.60 m, z −0.60–1.40 m that are within 4° of parallel, overlap by at least 1 mm² when one is projected onto the other, and stay within **0.3 mm** of each other over that overlap.
- **Back to back:** the two faces point opposite ways. The game's opaque materials cull back faces (`MeshLibrary.cs` sets `_Cull` to Back unless a batch is double sided), so only one of them can ever draw. These cannot flicker.
- **Depth rays:** for each same-facing pair, rays go from 13 eye points to the overlap's centroid and up to six points 70 % of the way to its corners. The eyes are the driver's seat (`CrossoverCabin.Eye`, −0.371, 1.198, 0.247), the same point mirrored for the front passenger (the game has no passenger camera), a standing eye 1.65 m high 2.1 m out from each side ahead of, abeam and behind the door, one at each opening, a crouched eye 0.9 m high at each side, and a high chase point. A sample is **visible** when both faces draw toward the probing eye and no other front-facing triangle is nearer.
- **Alternating:** a visible pair whose two faces would put a different material, or a colour more than 2/255 apart, on that pixel. Visible pairs with the same material and colour are reported separately as **identical**: they can swap in the depth test but the pixel looks the same, so they are false positives for flicker.

Ray directions ignore the camera's field of view and look limits, so "visible" means visible from that eye point in some direction. Whether a given gap actually flickers on screen depends on the depth format, distance and the GPU; this tool counts geometry only.

## Result

At 0°, 30° and 60°, no qualifying pair straddles a moving door and the fixed body, jamb, sill or cabin. The totals are the same at all three angles.

| 0.3 mm, any door angle | Before | After the patch |
| --- | ---: | ---: |
| Pairs (area) | 113 (21,610 mm²) | 95 (21,193 mm²) |
| Back to back, cannot flicker | 52 (17,793 mm²) | 52 (17,793 mm²) |
| Same-facing | 61 (3,817 mm²) | 43 (3,400 mm²) |
| of which in one batch (self-overlap) | 21 | – |
| Hidden from every eye | 7 (242 mm²) | 0 |
| Visible, identical (false positive) | 15 (3,297 mm²) | 15 (3,297 mm²) |
| **Visible and alternating** | **39 (278 mm²)** | **28 (103 mm²)** |
| Triangles in the pack with the analogue cluster | 26,650 | 26,650 |

The visible alternating pairs before the patch:

| Where | Faces | Pairs | Gap | Seen from |
| --- | --- | ---: | --- | --- |
| Mirror glass lower rim on the mount underside, (±0.83, 0.90, 0.58) | door Mirror on door Trim | 4 a side | 0.03–0.30 mm | crouched eye on that side |
| Indicator-stalk tick on the knob, (−0.51, 0.82, 0.63) | cabin bulb on cabin ebonite | 2 | 0.00 mm | driver's seat, left opening, both kerbs abeam |
| Fascia end cap beside the driver's door, (−0.77, 0.79, 0.76) | cabin ebonite (dark cap wall) on cabin ebonite (padded skin) | 1 | 0.00–0.08 mm | driver's seat at every angle; chase and left kerb with the door open |
| Roof edge above the doors, (±0.55–0.67, 1.37–1.41, 0.34–0.38), and belt at the A-pillar foot, (±0.69–0.77, 0.91, 0.88–1.03) | body Paint and Inserts | 14 | 0.00–0.28 mm | kerb, opening and crouched eyes; not the seats |
| Roof rail behind the doors, (±0.66, 1.42, −0.40 to −0.32) | body Fittings and Inserts | 14 | 0.07–0.10 mm | kerb, opening and crouched eyes; not the seats |

Results for every pose and pair, with eye names, are in [`results.json`](results.json).

### Remaining pairs

- **15 identical pairs** are one Inserts batch overlapping itself (3,297 mm², gap ≤ 0.08 mm) with the same colour and material. They can only swap with themselves.
- **All 52 back-to-back pairs** (the shell's Fittings, the cockpit's ebonite and alloy, the seated driver; gap 0–0.3 mm) are culled and cannot flicker.
- **The 28 remaining alternating pairs are in the shared street-car shell**, from `Fleet/coach.py` through `MotorPool/bake.py`. Its roof rails, roof edges and A-pillar feet account for the remaining 102.6 mm² and are visible from the exterior probes.
- **At 1 mm** with both doors closed, there are 217 alternating pairs before and 123 after. This includes 23 pairs from the analogue cluster's dim and lit telltale layers, intentionally 0.8 mm apart. The other pairs include the stepped cockpit chamfers (cabin ebonite, 30 pairs, and alloy on ebonite, seven), the door's paint and trim 0.35–0.92 mm apart (three a side), the body paint 0.61–0.96 mm from the cockpit (three), and the shell pairs above. A qualifying gap describes geometry. Apparent flicker also depends on the camera distance and depth buffer.

## The patch

[`apply_patch.py`](apply_patch.py) reproduces the fit with exact source anchors. [`seams.diff`](seams.diff) carries the same changes as a zero-context patch.

1. `exterior.py` first places each mirror vertex 1.5 mm clear along the nearest housing normal, with the first-stage shift capped at 10 mm along Z. Vertex clearance can still leave glass triangles inside the sloped shell between vertices. For every overlapping mirror and rear-facing housing triangle, the maximum extra setback is evaluated at the corners of their shared XY projection. The setback clears the whole glass surface by at least 0.5 mm normal to the housing and preserves the rear outline. The nearest-face query reuses the triangle intersection in `playercar.py`.
2. `cockpit.py` moves the indicator-stalk tick 1 mm proud of the knob's rear face.
3. `cockpit.py` insets the fascia end-cap outline 0.5 mm so the 2 mm side walls sit under the padded skin. The inset leaves a 0.5 mm lip at the edge of the skin.

The two mirrors move 68 vertices each along door-local Z by up to 13.26 mm. The fascia adjustment moves 196 cabin ebonite vertices by up to 0.71 mm and the stalk adjustment moves eight bulb vertices by 1 mm. The batch headers, indices, normals, UVs, colours and all other positions match the baseline, including the analogue cluster, windscreen and door glass, tyres and the wet screen and wiper parts. Driver eye, door pivots, steering and wiper controls continue to use the same runtime definitions.

From directly behind each mirror, housing blocked rays to 39 of 96 triangle centres in the baseline and 27 after the vertex-only fit. It blocks none after the continuous clearance pass. From the driver eye, the corresponding counts are 41, 33 and 11. At this oblique angle the mount and cap still cover part of the mirror edge.

## Run

From the repository root, with Python 3, NumPy and Shapely:

```sh
python3 -B unity/Tools/MotorPool/SeatSeams/test_seams.py           # geometry, source anchors and batch invariance
python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --check   # seams.diff matches the edits
python3 -B unity/Tools/MotorPool/SeatSeams/seams.py --check         # results.json and installed Crossover.bytes
python3 -B unity/Tools/MotorPool/SeatSeams/seams.py                 # rewrite results.json
python3 -B unity/Tools/MotorPool/SeatSeams/seams.py --closed --gap .001
```

`seams.py` bakes the restored baseline and the live fitted generator to scratch PD01 packs. It checks the fitted pack byte for byte against the installed `Crossover.bytes` and records both hashes in [`results.json`](results.json). The custom 1 mm probe prints its comparison independently of that file.

To replay the source patch on a pre-fit tree, use `git apply --unidiff-zero unity/Tools/MotorPool/SeatSeams/seams.diff`. A scratch copy of the fitted tree can restore its baseline with `git apply --reverse --unidiff-zero unity/Tools/MotorPool/SeatSeams/seams.diff`. Run `python3 -B unity/Tools/PlayerCar/build.py` to bake the selected version.

## Visual verification

Offline Vulkan frames use the two baked packs, the same camera poses, poses for the closed and 60° doors, and dry daylight and rain. Geometry and still frames can reveal interference and slivers. Unity Editor and temporal flicker remain outside this check. The passenger probe mirrors the driver's eye for geometric tests.

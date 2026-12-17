# Seat seams: coincident faces round the crossover's front doors

Tasks 281–283. This folder measures faces that lie on top of each other around the player crossover's two front doors, posts, sills, mirrors and front seats, and tries a narrow generator patch in a scratch copy. Nothing outside this folder changes. The shared generator (`unity/Tools/PlayerCar/`), `Crossover.bytes` and the street-car shell are left for the integrator.

## Method

[`seams.py`](seams.py) rebuilds the crossover in memory with `PlayerCar/build.py` (the same batches `Crossover.bytes` is baked from, including #222's wet screen and wipers), swings both front doors to 0°, 30° and 60° (`exterior.MAX_OPEN`) with the generator's own `exterior.swing`, and drops glass (transparent) and the wiper arms (separate pivots).

- **Pair:** two opaque triangles within the region |x| > 0.30 m, y 0.15–1.60 m, z −0.60–1.40 m that are within 4° of parallel, overlap by at least 1 mm² when one is projected onto the other, and stay within **0.3 mm** of each other over that overlap.
- **Back to back:** the two faces point opposite ways. The game's opaque materials cull back faces (`MeshLibrary.cs` sets `_Cull` to Back unless a batch is double sided), so only one of them can ever draw. These cannot flicker.
- **Depth rays:** for each same-facing pair, rays go from 13 eye points to the overlap's centroid and up to six points 70 % of the way to its corners. The eyes are the driver's seat (`CrossoverCabin.Eye`, −0.371, 1.198, 0.247), the same point mirrored for the front passenger (the game has no passenger camera), a standing eye 1.65 m high 2.1 m out from each side ahead of, abeam and behind the door, one at each opening, a crouched eye 0.9 m high at each side, and a high chase point. A sample is **visible** when no other front-facing triangle is nearer.
- **Alternating:** a visible pair whose two faces would put a different material, or a colour more than 2/255 apart, on that pixel. Visible pairs with the same material and colour are reported separately as **identical**: they can swap in the depth test but the pixel looks the same, so they are false positives for flicker.

Ray directions ignore the camera's field of view and look limits, so "visible" means visible from that eye point in some direction. Whether a given gap actually flickers on screen depends on the depth format, distance and the GPU; this tool counts geometry only.

## Result

The doors themselves are clean. At 0°, 30° and 60° no door face lies within 0.3 mm of a body, jamb, sill or cabin face; every pair found is the same at all three angles.

| 0.3 mm, any door angle | Before | After the patch |
| --- | ---: | ---: |
| Pairs (area) | 113 (21,610 mm²) | 95 (21,193 mm²) |
| Back to back, cannot flicker | 52 (17,793 mm²) | 52 (17,793 mm²) |
| Same-facing | 61 (3,817 mm²) | 43 (3,400 mm²) |
| of which in one batch (self-overlap) | 21 | – |
| Hidden from every eye | 7 (242 mm²) | 0 |
| Visible, identical (false positive) | 15 (3,297 mm²) | 15 (3,297 mm²) |
| **Visible and alternating** | **39 (278 mm²)** | **28 (103 mm²)** |
| Triangles in the pack | 26,494 | 26,494 |

The visible alternating pairs before the patch:

| Where | Faces | Pairs | Gap | Seen from |
| --- | --- | ---: | --- | --- |
| Mirror glass lower rim on the mount underside, (±0.83, 0.90, 0.58) | door Mirror on door Trim | 4 a side | 0.03–0.30 mm | crouched eye on that side |
| Indicator-stalk tick on the knob, (−0.51, 0.82, 0.63) | cabin bulb on cabin ebonite | 2 | 0.00 mm | driver's seat, left opening, both kerbs abeam |
| Fascia end cap beside the driver's door, (−0.77, 0.79, 0.76) | cabin ebonite (dark cap wall) on cabin ebonite (padded skin) | 1 | 0.00–0.08 mm | driver's seat at every angle; chase and left kerb with the door open |
| Roof edge above the doors, (±0.55–0.67, 1.37–1.41, 0.34–0.38), and belt at the A-pillar foot, (±0.69–0.77, 0.91, 0.88–1.03) | body Paint and Inserts | 14 | 0.00–0.28 mm | kerb, opening and crouched eyes; not the seats |
| Roof rail behind the doors, (±0.66, 1.42, −0.40 to −0.32) | body Fittings and Inserts | 14 | 0.07–0.10 mm | kerb, opening and crouched eyes; not the seats |

Results for every pose and pair, with eye names, are in [`results.json`](results.json).

### Honest false positives and residuals

- **15 identical pairs** are one Inserts batch overlapping itself (3,297 mm², gap ≤ 0.08 mm) with the same colour and material. They can only swap with themselves.
- **All 52 back-to-back pairs** (the shell's Fittings, the cockpit's ebonite and alloy, the seated driver; gap 0–0.3 mm) are culled and cannot flicker.
- **The 28 remaining alternating pairs are the shared street-car shell**, from `Fleet/coach.py` through `MotorPool/bake.py`. None is in the door or seat views. Fixing them in the coach changes every street car and `Motors.bytes`, so they are left for the integrator to decide.
- **At 1 mm** (closed doors, same eyes) there are 194 alternating pairs before and 100 after. They are mainly the cockpit's deliberately stepped 1 mm chamfer layers (cabin ebonite, 30 pairs; alloy on ebonite, 7), the door's own paint and trim 0.35–0.92 mm apart (3 a side), the body paint 0.61–0.96 mm from the cockpit (3), and the shell pairs above. Whether 0.3–1 mm gaps flicker at seat distance depends on the depth buffer and was not tested.

## The patch

[`apply_patch.py`](apply_patch.py) makes three anchored edits; [`seams.diff`](seams.diff) is the same change as a patch. Each anchor must occur exactly once.

1. `exterior.py` `mirror_face`: the glass was set 1.5 mm in front of the housing along +Z. Where the lower rim lands on the sloping mount underside (face normal only 15–20 % along Z) that left 0.3 mm. The new `housing_slope` divides the setback by the face's |n_z| (clamped at 0.15), so the glass is 1.5 mm off along the normal everywhere. Seen from behind the outline does not change; the rim moves back by up to 8.2 mm on the underside and 1.7 mm on the oblique faces.
2. `cockpit.py` stalk tick: the marking was drawn at z −22, exactly on the knob's rear face. It moves to −23, 1 mm proud.
3. `cockpit.py` fascia end caps: the 2 mm side walls of each end cap lay in the padded skin's first strip. The cap outline is inset 0.5 mm (`shapely` mitre buffer), so the walls sit under the skin. This leaves a 0.5 mm unfilled rim at the very end of the skin.

Only these vertices change: both mirror glasses (68 each), 196 cabin ebonite vertices (≤ 0.51 mm) and 8 cabin bulb vertices (≤ 0.83 mm). Triangle and vertex counts are unchanged. Window edges, door hinges (x ±0.845, z 0.765), door cut, controls and #222's pane are untouched; `wetcabin.production_batches` still matches its layout in the patched copy.

## Run

From the repository root, with Python 3, NumPy and Shapely:

```sh
python3 -B unity/Tools/MotorPool/SeatSeams/test_seams.py           # 10 synthetic checks
python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --check   # seams.diff matches the edits
python3 -B unity/Tools/MotorPool/SeatSeams/seams.py --check         # results.json is current (about 1 min)
python3 -B unity/Tools/MotorPool/SeatSeams/seams.py                 # rewrite results.json
```

`seams.py` builds the "after" figures from a temporary copy of `unity/Tools/PlayerCar` with the patch applied, next to links to the rest of `unity/`.

To integrate: `python3 -B unity/Tools/MotorPool/SeatSeams/apply_patch.py --apply`, then `python3 -B unity/Tools/PlayerCar/build.py` and the PlayerCar checks in its README. In the scratch copy the 28 PlayerCar unit tests and 9 WetCabin tests pass with the patch.

## Not checked

- Nothing ran in Unity; no frame was rendered. The flicker classification is geometric.
- The passenger eye is the driver's mirrored, as the game has no passenger view.
- Back faces count as culled for every opaque batch; a double-sided opaque batch would be treated correctly, but none is in this region.

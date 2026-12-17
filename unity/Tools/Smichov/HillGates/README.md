# Na Konvářce on the doorstep (tasks 290–292)

[Tasks 290–292](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794863622) ask for one coherent residential frontage just beyond the [#209](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/209) homes, seen when driving uphill. This folder proposes one cluster and tests it offline. It writes data in this folder only and changes no pack, bake or shared file.

```sh
python3 -m pip install numpy shapely Pillow scipy fonttools          # as Tools/Smichov
python3 -I unity/Tools/Smichov/HillGates/gates.py --plan               # rewrite cluster.json, plan.png, elevation.png
python3 -I unity/Tools/Smichov/HillGates/gates.py --check              # fail if cluster.json is stale
python3 -I unity/Tools/Smichov/HillGates/gates.py --pack /tmp/HillGates.bytes   # scratch PD01, not committed
python3 -I -B -m unittest discover -s unity/Tools/Smichov/HillGates    # 7 tests, about 6 s
```

## Where (290)

The #209 group ends at way 50215380 (station 2,357, left). Above it, the left side of the climb at **2,366–2,391 m** is task 35's gap rank 4 ([Konvarce/gaps.csv](../Konvarce/gaps.csv)). [Konvarce/layer.py](../Konvarce/layer.py) dresses left ranks 1–3 and right ranks 1–2 only, so this stretch is still bare lawn between the pavement and open ground on main `408ad39`.

What bounds it, measured on the committed data:

| Item | Station, offset | Source |
| --- | --- | --- |
| #233 parked hatchback pick | 2,363.67, kerb | [#233 picks.csv](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/233), read-only |
| Mapped footway, way 743436344 | leaves the road at 2,378, runs east | OSM API, [sources.json](sources.json) |
| Game paved path on the footway | 2,381–2,385 | `Ground.bytes` layers |
| Game garage approach and garage (way 1375645465) | 2,388–2,400 | `gardens.plots`, OSM |
| An installed small solid by the path mouth | about 2,382, 5.7 m left | PG01 / collision layers |

OpenStreetMap has **no barrier way** (wall, fence, hedge, gate) in the bbox read on 2026-12-17. The only barrier node returned is a kerb on a long way, far outside this frontage. So every wall, hedge and gate here is **inferred artwork**, not a record of this frontage. No address, name, resident detail or photograph was used.

## The cluster (291)

[plan.png](plan.png) shows main (left) and the proposal (right) in plan, north up. [elevation.png](elevation.png) is a flat-shaded orthographic view from the pavement (vertex colours only, no textures or lighting from the game).

- **Low rubble wall** at the paving edge plus 0.62 m (the Konvarce rule), 0.36 m thick, 0.63 m to the coping top. It is built as five level lengths of about 2.4 m that step up the 9.5 % grade (0.22–0.30 m between adjoining lengths, 0.41 m across the gate), each closed and capped. Random-coursed stone faces on the street side. Base 12 cm below the lowest ground under each length.
- **Garden gate** at station 2,372.8: two 0.46 m piers with a cast cap and plinth, and an original flat-bar leaf (two stiles, three rails, seven pickets with a 6 cm crown, a latch box), standing open 90° into the lawn. Clear width 0.99 m.
- **Corner pier** at the footway mouth (station about 2,381).
- **Clipped hedge**, 0.62 m deep and up to 1.0 m tall, behind the wall in two parts, open at the gate and the leaf. Render only (`soft` in [cluster.json](cluster.json)), using Konvarce's planting sprays on `LeafCanopy`.
- **Weathering**: stone, coping and pier colours aged towards moss and soot with Konvarce's `aged()`, a darker damp foot, small moss patches on copings, and a rust run below the hinge.
- A low return wall along the footway's uphill edge was tried; no length over 0.8 m keeps the 0.90 m passage to the installed solid by the path mouth, so it is left out (`footway_return_wall_m: 0`).

Cost: **1,214 triangles** (606 stone and iron on `FacadeLime`, 608 hedge on `LeafCanopy`) and **9 solid boxes** (5 wall lengths, 3 piers, 1 leaf). Iron is a dark tint on `FacadeLime`, not the `Ironwork` cutout texture.

## Checks (292)

All in `cluster.json` → `report.checks`, asserted by `test_gates.py`:

| Check | Result |
| --- | --- |
| Every solid on free lawn (grass minus footprints, approaches, obstacles) and ≥ 0.90 m passage to every installed solid | yes, closest 0.907 m |
| Gap to any paving | 0.401 m |
| Overlap with the footway's paving | 0 m² |
| Gate clear width (leaf open) | 0.99 m (passage 0.90 m) |
| Straight walk line from the pavement through the gate to the lawn, clearance to solids and hedge | 0.436 m (half body 0.28 m) |
| Leaf bottom rail over the ground under its 90° swing | 0.028 m |
| Gap to door and garage approaches (`gardens.plots`) | 2.81 m |
| Gap to #233's 2,363.67 hatchback (half size 0.90 × 2.05 m, estimated) | 2.89 m |
| Gap to #209's way 50215380 door 1 | 18.0 m |
| Gap to the drive line | 5.55 m |
| #218 `konvarce-house-row` sight line crosses the cluster | no |
| Plan sight from the drive line, uphill 2,300–2,366 m, to 8 points in front of the wall (within 45 m, buildings block) | 156 of 156 |
| Every wall length and pier reaches below its lowest ground | yes |

The sight figure is plan-only: terrain, trees and the cockpit are ignored. The Pod Děvínem garage (#204, station 2,788) is far outside the window.

## Integration point

Nothing here is applied. To adopt the cluster, Astra would:

1. In `Konvarce/layer.py` `build()`, append `gates.build(ctx)[1]['meshes']` to `meshes` (the stone batch must stay among the first batches if `CameraTops.csv` should cover it), and extend `boxes['stone']` with `cluster.json` `solid`.
2. Add the `soft` hedge rows to `passable.json`.
3. Rebuild with `layer.py`, then `street.py`, then `layer.py --check`, the Konvarce unit tests and `metadata.py`.

`gates.Context` reuses Konvarce's context with one window, so a joint build reads the same ground and obstacles. After `street.py` takes in these boxes, `gates.py` will see them as installed solids; exclude them the way `layer.neighbours` excludes Konvarce's own rows before rerunning.

## Evidence and limits

- Measured or mapped: footprints, the footway and land cover © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0 (`cluster.json` and `sources.json` are derived data under ODbL); ground fitted from ČÚZK DMR 5G, 2026, CC BY 4.0, via `Ground.bytes`.
- Game assumptions: door and garage approaches come from the seeded house generator, not observed entrances.
- Inferred, not surveyed: the boundary line, wall type, height, gate, hedge and all colours. Do not present them as this frontage's real appearance.
- Not run: no Unity editor or player, no WalkModel replay through the gate, no textured render. The #233 car size is an estimate.

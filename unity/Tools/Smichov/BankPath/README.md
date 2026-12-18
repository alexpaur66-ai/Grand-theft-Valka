# Na Konvářce bank path (tasks 137–139)

A short flight of worn stone steps from the west pavement of Na Konvářce up the grass bank to the lowest tread of the existing W3 steps, which already run through the white arched gate to the red door. Everything else on the way to the door was already built, so this folder adds only that missing link. It is a fictional game detail: no photograph, survey or property record was used, and OSM maps no path, wall or gate here.

**Lidar ground (2026-12-17, apron 2026-12-18).** The path stays a fictional game detail. The pavement is now on the lidar-fitted street grade, about 0.5 m higher at the foot than on the earlier ground, while the garden above stays on the earlier ground (`../data/kept-ground.json`, a stopgap). Between the pavement and the foot of the bank the verge now rises only gently, so it is paved as an apron from the pavement: 7 slabs over 3.17 m, at most 6.4 % steep, 20–168 mm over the grass. The steps start at the bank toe, the first place where the grass climbs faster than one riser per longest going (`APRON_GRADE` = 0.157/0.55) over the next 0.5 m. The generator chooses the tread count: the rounded bank rise over `RISE` 0.157 m, plus a tread whenever a going would exceed 0.55 m. On the current ground there are 13 treads with risers of 0.161–0.162 m and goings of 0.20–0.53 m. The verge landings with their own 1.2 m cap are gone. The apron and the treads keep the same plan footprint as before. The tables below describe the original 21-tread build.

[The street view](../../../../docs/unity/Na-Konvarce-bank.jpg) compares the garden and pavement in offline Vulkan. The production bake calls `bank_path.piece(site)` from `SouthGardens/build.py` and places every support in the district's walking data.

## 137 · The original approach

Measurements use the ground and existing garden before adding the steps. X and Z are in metres, with positive X east and positive Z north. Stations and offsets follow [SouthGardens](../SouthGardens/README.md).

| Point from the task | X, Z | What is there | Ground or support |
| --- | --- | --- | --- |
| West pavement | 14.60, −2069.40 | Back edge of the sidewalk paving, station 113.1, offset 4.5 m west | 53.59 m |
| White arch | 9.412, −2074.662 | Grass, 0.7 m below the first W3 tread. The gate's own centre is at 7.253, −2076.687 (`SouthGardens/passable.json`) | 56.48 m |
| Garden | 5.357, −2078.466 | On W3's garden steps, where the flight through the arch turns towards the door | support 58.6–58.7 m |
| Red-door landing | 3.219, −2081.386 | On W3's door landing | support 59.695 m |

- From the arch to the door, W3 already provides 13 treads through the arch, 6 more steps and the door landing (`WalkSteps.csv` rows 32–51).
- From the pavement to the arch there was no path. The grass rises 3.31 m over 8.0 m, a grade of about 35 % at the bottom and 44 % at the top. The game's walker can already climb it, because the terrain stays within its 0.30 m test, so the link is visual.
- Beside the straight line from the pavement point to W3, the following stand in the way:
  - a tree trunk with an installed 0.24 m collision box at 14.09, −2071.18, 0.7 m from the line;
  - meadow tufts from `Terminal.bytes` ("scrub and meadow", `Terminal/verge.py`) along the whole bank;
  - two low leaf cards of that tree's crown.
- No straight 0.9 m corridor from the pavement to W3 is free of tufts.

## 138 · What was built

| | Value |
| --- | --- |
| Treads | 21, the last a 0.19 m landing level with W3's first tread (56.94 m), which together make a 0.37 m landing below the arch |
| Risers | 0.157–0.158 m, all equal within 1.5 mm. The walker allows 0.225 m |
| Going | 0.19–0.52 m. Each tread ends where the grass under its far edge comes within 25 mm of its top, so the going follows the grade: 0.45–0.52 m on the lower, flatter part and 0.36 m on the upper part. The first tread is 0.25 m |
| Width | 0.90 m, as W3's garden steps |
| Line | Upper 1.0 m on W3's own axis, so the last tread meets W3's first edge to edge. Below that the line turns 6.6° north to keep 0.67 m between the stones and the trunk box |
| Stone | W3's bed (`908778`) under two caps per tread in W3's three stone colours, with a 12 mm dark joint at a different place on each tread |
| Size | 630 triangles in one vertex-coloured opaque batch on `FacadeLime`, the same daylight material as the rest of SouthGardens |
| Colliders | None. Every tread is a walking support only |

Stones stand 24–333 mm above the grass and reach 80 mm below it, so no grass shows through and no edge floats. The lowest stone stops 4.7 mm short of the paving. Because the paving edge is not square to the steps, a grass wedge up to 0.29 m wide remains at the far corner.

## 139 · Interface

```python
import sys; sys.path.insert(0, 'unity/Tools/Smichov/BankPath')
import bank_path
part = bank_path.piece(site)        # site: SouthGardens context.Site(), or None
mesh = part.mesh.export('BP')       # PD01 mesh dict, 'Na Konvářce south gardens · BP', FacadeLime
part.steps                          # 21 rows: x, z, halfWidth, halfLength, yaw, height
part.soft                           # plan extents: 2 'pavement steps' + 19 'garden steps'
bank_path.keepout(site)             # shapely polygon: the stones plus 0.25 m
```

- `part` is a `SouthGardens/build.py` `Piece` (key `BP`, side west) with no hard rows. It is part of the production `SouthGardens.bytes` mesh.
- The supports must go in `Resources/Smichov/WalkSteps.csv` **before** the W3 rows, in this order, uphill. `steps.csv` holds them.
- `route.csv` holds a park point on the road centre line and every tread centre uphill, ours followed by W3's. `Check/` walks it.
- `keepout.json` is the same polygon as `keepout()`.

### Tufts and the keep-out

The first fit intersected meadow tufts and two low cards in the tree canopy, directly at walking eye height. The verge and foliage generators now exclude only the obstructing plants after the seeded placement pass. This keeps the rest of the vegetation in place. The trunk, existing collision boxes and the ground are unchanged. Walk straight onto the lower tread from the pavement. An approach across the higher edges from the side can exceed the normal step limit.

Rebuild in order from the repository root with the dependencies below.

```sh
python3 unity/Tools/Smichov/foliage.py --geometry-only
python3 unity/Tools/Smichov/Terminal/build.py
python3 unity/Tools/Smichov/SouthGardens/build.py
python3 unity/Tools/Smichov/SouthGardens/evidence.py
python3 unity/Tools/Smichov/BankPath/bank_path.py
```

## Checks

| Check | Limit | Result |
| --- | ---: | ---: |
| Riser, tread to tread and from the pavement | ≤ 0.19 m | 0.158 m |
| Tread top over the grass under it | ≥ 0.02 m, ≤ 0.40 m | 0.024–0.333 m |
| Seams between treads, holes, separate parts | 0, 0, 1 | 0, 0, 1 |
| Join to W3's first tread | edge to edge | 0.0 m gap, no overlap, same height |
| Coplanar same-facing faces overlapping (z-fighting), with W3 | 0 | 0 |
| Stones to the paving | 0.003–0.01 m, no overlap | 0.0047 m |
| Stones to an installed collision box (the trunk) | ≥ 0.60 m | 0.668 m |
| Stones to moving-car lanes / resident walk lines / houses | ≥ 2.4 / 0.7 / 0.9 m | 2.99 / 15.9 / 8.7 m |
| Inside OSM residential land use (way 1067747531) | yes | yes |
| Walk replay, largest support change per 0.08 m | ≤ 0.225 m | 0.160 m |
| Walk replay, terrain range within ±0.25 m | ≤ 0.30 m | 0.203 m |
| Support heights changed off the stones | none | none |

`report.json` has every value. The walk replay in Python follows `WalkModel.Footing` and `Support`. `Check/` runs the game's own `WalkModel` on the installed ground. It parks the GT on the road beside the path and steps out. Then it climbs the 21 new treads and W3's 20 supports to the red-door landing, comes back down and gets back in. It does this walking and running at 60 Hz and 10 Hz. It also checks the open lawn beside the stones before and after.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0 scipy==1.17.0 fonttools==4.61.1
python3 -I unity/Tools/Smichov/BankPath/bank_path.py --check
python3 -I -B -m unittest discover -s unity/Tools/Smichov/BankPath
dotnet run --project unity/Tools/Smichov/BankPath/Check
python3 -I unity/Tools/Smichov/BankPath/views.py --out /tmp/bank-path   # offline before/after renders, not committed
```

## Limits

- The path is an estimate on an estimated garden. Its line, stone, colour and the bend are original choices.
- It was checked against the packs installed after integration. A rebake of `Ground.bytes`, W3 or the trunk needs `bank_path.py` rerun. The generator then fits the treads again.
- At 10 Hz running, frames are 0.46 m long, so the C# check samples 17 of the 21 treads on the way down. At walking pace and at 60 Hz it samples every tread.
- The simple views from `views.py` omit textures and shadows. The matched Vulkan comparison uses the game's assets and materials. Verify in a native player separately.
- The pack that carries the mesh needs its own camera and contact rows only if it adds solids. This piece adds none.

## Sources and licence

- Street lines and building footprints © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), via the committed extracts (see [SURROUNDINGS.md](../data/SURROUNDINGS.md) and `SouthGardens/osm-extract.json`).
- Ground heights from the installed `Ground.bytes`, adapted from ČÚZK, 2026, ZABAGED® DMR 5G ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)); see [ELEVATION.md](../data/ELEVATION.md).
- All geometry and colours are original work with no external art.

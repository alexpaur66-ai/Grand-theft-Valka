# Na Konvářce house entries (tasks 350–352)

[Tasks 350–352](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7796263753) ask for two isolated houses along the existing Na Konvářce street, a check of which public-facing walls still lack a plausible entrance, and one detailed entrance with a path on each. Everything here is offline: it writes `entries.json`, `preview.obj` and nothing else. No pack, bake, footprint or contact list changes. [INTEGRATION.md](INTEGRATION.md) has the zero-context hook diff.

```sh
python3 -m pip install numpy shapely Pillow scipy fonttools          # as Tools/Smichov
python3 -I unity/Tools/Architecture/HouseEntries/house_entries.py          # rewrite entries.json, preview.obj
python3 -I unity/Tools/Architecture/HouseEntries/house_entries.py --check  # fail if stale
python3 -I -B -m unittest discover -s unity/Tools/Architecture/HouseEntries  # 9 tests, about 4 s
```

**Every door position, size, finish and path here is an inference.** No entrance is mapped on either house (OSM has no `entrance` node on either way), no photograph was used, and no house is claimed to match from its footprint.

## Which walls lack an entrance (350)

The survey reads the game itself at main `9be6478`: footprints, the seeded doors that `buildings.Building.bays` prints, and the baked ground (`Ground.bytes`, `WalkSteps.csv`) through `Smichov/HillHomes/hillhomes.World`. Public ways come from the OSM API ([sources/osm-ways.json](sources/osm-ways.json), 26 ways: streets, footways, steps and paths, read 2026-12-17).

Scope: residential footprints of at least 60 m² within 40 m of the drive line between stations 2,068 and 2,560, excluding the #209 houses (ways 50215602, 50215477, 50215479, 50215380, also the #251 integration), the #246 frontage and garage (stations 2,355–2,400) and the #204 garage.

A wall counts as **public-facing** if it is at least 3 m long, faces the nearest mapped public way within 20 m (outward normal within 53°, cos ≥ 0.6), and no other footprint stands in the plan line.

Result: **41 public-facing walls, 23 of them with no seeded door, on 9 footprints** (`survey` in [entries.json](entries.json)). Most of the 23 face Pod Závěrkou, the parallel street above. The others face a stair or path: 50215381 (a long block, the stair way 189055361), 50215441 (`building=residential`, the path 723720309), 50215442 (`building=house`, the same path, at the far end of the climb), 166807515 (`building=industrial`, not considered), and the two built here. Both are detached `building=house` ways. Their door-less wall faces either the public stair or Pod Děvínem:

| House (OSM way) | Wall | Faces | Seeded doors on the house |
| --- | --- | --- | --- |
| 50215594, station ≈ 2,408, single storey | north, 8.26 m | the public stair way 743436343 (`highway=steps`, `handrail=yes`), 7.9 m away | 3, all on the east, south and west walls |
| 50215591, station ≈ 2,445, at the Pod Děvínem junction | north-west, 6.66 m | Pod Děvínem (way 27113002), 7.4 m from the centre line | 3, none on this wall |

The choice between these two and 50215442 is a judgement: these two face a mapped stair or street rather than a footpath through gardens.

## The fit (351)

| | 50215594 (north, to the stair) | 50215591 (to Pod Děvínem) |
| --- | --- | --- |
| Door centre (x, z), facing | (−10.497, −1936.794), yaw 0° (north) | (−47.591, −1968.951), yaw 48.4° |
| Position on the wall | replaces generated window bay 1 (centre 4.13 m); the widest gap between the three printed windows is 0.97 m, too narrow for the 1.22 m assembly | 3.36 m along the wall, in a gap between printed openings |
| Printed openings overlapped by door / canopy | 0 / 0 m (after the recipe removes the bay-1 window) | 0 / 0 m |
| Ground at the wall, sill, building base | 53.271, 53.291, 53.243 m | 57.328, 57.348, 57.020 m |
| Threshold | 1.25 × 0.40 m stone slab, sill 2 cm above the ground at the wall | same |
| Path | 6.65 m, three 1.2 m slabs then ten 0.32 m treads following the ground; largest rise 0.072 m, slabs at most 6 % | 2.60 m, three slabs, largest rise 0.049 m, at most 2.8 % |
| Joins | the game's paved strip on the stair line; last tread 0.163 m above the pavement 0.3 m on | the game's pavement; last slab 0.065 m above it |
| Clearances | path 1.00 m wide (0.44 m more than the 0.56 m player); crosses no other footprint and no existing solid; every top 3 cm above the highest baked ground under it | same |
| Frontage | door 22.3 m from the drive line, in plan sight of it at 28.0 m | 7.2 m from the drive line, in plan sight at 31.7 m |
| Canopy | 1.50 m wide, 2.35 m above the sill, 1.38 m below the eaves | narrowed to 1.32 m so it clears the printed window beside it; 1.10 m below the eaves |

The interior floor level is unknown (the game has no interior here); for 50215591 the generated building base sits 0.33 m below the outside ground, so the sill follows the ground, not the base. "Plan sight" ignores terrain, planting and canopies, as in #209's survey.

## The entrance (352)

One local-space assembly per door (`draw()` in [house_entries.py](house_entries.py)), in metres, original design values:

- Rendered surround projecting 0.14 m: two 0.16 m jambs whose inner faces are the reveals, a 0.20 m head with a small drip key.
- Frame 0.06 × 0.07 m inside the reveal, with a transom.
- Clear opening 0.90 × 2.05 m: a panelled leaf (four raised panels) and a dark-tinted top light above the transom.
- Metal: letter plate, pull handle and kick plate.
- Rain shelter: a 0.95 m deep slab canopy with two flat-bar brackets, 0.10 m above the surround.
- Path pieces drawn as paving slabs or stone treads, each block running 0.10 m below the lowest ground under it.

Existing materials only: `FacadeLime` with vertex tints (render, timber colours, dark glazing tint, stone) and `Ironwork` (brackets and metal). There is no glass, wood or new texture. The two houses get different tints (oak-coloured leaf on 50215594, green-painted leaf on 50215591); both are choices, not observations.

Cost: **512 triangles** (400 `FacadeLime`, 112 `Ironwork`) and **18 WalkSteps rows** (two thresholds, 16 path pieces). No solids. The Konvářce layer budget is 60,000. [preview.obj](preview.obj) is the same geometry in world metres for inspection.

## Limits

- The 50215594 door needs the `buildings.py` recipe in INTEGRATION.md to remove one generated window. Geometry is otherwise identical. However, the skipped window no longer consumes its random draws, so on that house only, 8 window tiles on other walls and the roof take different seeded tints. Every other house is byte-identical in the scratch comparison.
- Joining a stair mid-flight is inferred from the mapped steps way, not observed. The game draws the stair line as a sloping paved strip, so the new treads meet a ramp, not steps.
- Nothing was run in Unity. The path rows were not walked with the production WalkModel (`Smichov/HillHomes/Check` is the template for that); only the static rise, ground and clearance numbers above were checked.
- Camera tops and rain coverage for the canopy were not added.

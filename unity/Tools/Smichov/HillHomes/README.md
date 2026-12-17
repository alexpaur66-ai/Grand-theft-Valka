# Na Konvářce homes (tasks 206–208)

[Tasks 206–208](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7792821152) ask which homes on the climb still read as generic or empty, and for a tested layer that makes a small group distinctive. This folder answers both offline. It writes data rows only. It changes no pack, bake or shared file.

```sh
python3 -m pip install numpy shapely Pillow scipy fonttools    # as Tools/Smichov
python3 -I unity/Tools/Smichov/HillHomes/hillhomes.py           # rewrite survey.csv and layer.json
python3 -I unity/Tools/Smichov/HillHomes/hillhomes.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/HillHomes   # 10 tests, about 3 s
```

## Measure (206)

[`survey.csv`](survey.csv) lists every seeded door of every footprint within 40 m of the drive line between stations 2,068 and 2,560. The doors are the game's own: the same seeded bays that `buildings.py` draws and `entrance_paths` paves. They are not observed entrances.

| Column | Meaning |
| --- | --- |
| `gap` | Door sill minus the baked ground (PG01 plus WalkSteps) 1 m out. Positive means the door sits above the ground with nothing to climb. |
| `seen_from_road` | A clear plan line from a drive-line sample within 45 m to a point 0.3 m in front of the door, blocked by any other footprint. Plan only: terrain, planting and canopies are ignored. |
| `dressing_4m` | Garden, foliage and fixture collisions and the Konvarce, SouthGardens and DomovyEdge layers within 4 m of the door's front point. |
| `treads_3m` | WalkSteps treads within 3 m. |
| `generic` | Residential, seen, with no dressing and no treads. |

Result at main `9846207`: 60 doors on 23 footprints, 48 on 19 residential houses. 46 residential doors are seen from the road, 7 have any dressing nearby and none has a tread. **39 doors on 17 houses read as generic.** Sills sit up to 1.12 m above the ground (way 50215478, station 2,302) or 0.52 m below it.

## Group and layer (207)

The chooser takes the generic doors that are clear of the [Hill flat](../../Flats/README.md) door and the #204 garage bay by 25 m, and picks the 34 m cluster with the most houses, then the most doors needing a step. That is four houses between stations 2,250 and 2,357 on the hairpins below Pod Děvínem: ways 50215602, 50215477, 50215479 and 50215380.

[`layer.json`](layer.json) holds eight fitted doors. Each has:

- `landing` or `sill`: 1.40 m wide, 0.90 m deep at sill height, starting 0.10 m off the wall line so it clears the 0.09 m wall rows in `Ground.bytes`.
- `tread`: equal risers of at most 0.17 m, 0.30 m treads, iterated until the flight meets the baked ground at its foot. Flights range from none to seven risers.
- `cheek`: a retaining edge on a side where the ground sits 0.18 m or more off the flight. A cheek that would cut an existing wall or obstacle is left out.
- `mail_slot`: on the door leaf 1.02 m above the sill.
- `garden_gate`: where the straight walk from the flight to the road crosses a garden fence row. No door in this group crosses one, so the layer has none. The synthetic test covers the case.
- `walk_steps`: the landing and treads in the `WalkSteps.csv` column order (`x, z, halfWidth, halfLength, yaw, height`).

One door, way 50215479 door 0, would drop 1.35 m. It is listed under `skipped`: a flight that tall needs a guard rail, which a person should design.

Materials are the existing `FacadeLime`, `FacadeBays` and `Ironwork` with tints. No roof details or balcony rails are proposed: nothing in the committed data supports them for these houses.

## Tests (208)

- Synthetic plot: equal risers within the 0.225 m WalkModel limit, a gate exactly where the walk crosses a fence, the landing starts off the wall row, a flush sill for 5 cm and no flight for a 2 m drop.
- Baked world: outputs current; four residential houses in one cluster away from the flat and the garage bay; every solid clear of other footprints, PG01 boxes, WalkSteps, crowd promenades (0.23 m body), asphalt and the other porches; each flight meets the ground within one riser; cheeks retain at least 0.18 m.

## Integration hooks

1. Append each door's `walk_steps` rows to `Resources/Smichov/WalkSteps.csv`, then rebake anything that reads it (BenchStudy, crowd and walking checks).
2. Add the `cheek` boxes to the street baker's collision input as solid edges and draw landing, treads and cheeks in a small pack beside `Konvarce.bytes`. Mail slots are decals on the existing door bay.
3. Rerun the PedestrianAccess and Walking checks. The flights sit on the paved `entrance_paths` strips, which is intended.

## Evidence and limits

- Measured or mapped: footprints (© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0), the baked ground fitted from ČÚZK DMR 5G (CC BY 4.0) and the committed collision layers.
- Game assumptions: door positions and sill heights come from the seeded house generator.
- Original design choices, not surveyed: every porch, cheek, slot and gate, their sizes and materials. No resident data, photograph or private detail was used. Do not present these as the real houses' entrances.
- Not run: no Unity editor or player check, no rendered view and no walking replay in WalkModel.

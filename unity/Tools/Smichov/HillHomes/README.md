# Na Konvářce homes (tasks 206–208)

[Tasks 206–208](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7792821152) ask which homes on the climb still read as generic or empty, and for a tested layer that makes a small group distinctive. The survey and drawing tools work offline. The shared generators bake the fitted entrances into the playable district.

```sh
python3 -m pip install numpy shapely Pillow scipy fonttools    # as Tools/Smichov
python3 -I unity/Tools/Smichov/HillHomes/hillhomes.py           # rewrite survey.csv and layer.json
python3 -I unity/Tools/Smichov/HillHomes/hillhomes.py --check   # fail if either is stale
python3 -I unity/Tools/Smichov/HillHomes/draw.py                # rewrite draw-report.json and proposed-collisions.json
python3 -I unity/Tools/Smichov/HillHomes/draw.py --check        # fail if either is stale (add --pack PATH for a scratch PD01)
python3 -I -B -m unittest discover -s unity/Tools/Smichov/HillHomes   # includes two terrain overlap regressions
dotnet run -c Release --project unity/Tools/Smichov/HillHomes/Check  # WalkModel up and down every door
```

The final check clips every supporting tread and landing against each overlapping PG01 triangle. This catches ridges between the 5 × 5 fitting probes. The smallest measured clearances are 9.5 mm at the landing and 19.9 mm under the tread. Two rejected doors would leave part of the landing inside the ground by 195 and 159 mm respectively.

## Revision for tasks 242-244 and the review on #209

The review found landings below the baked terrain (way 50215602 door 2, way 50215477 door 2). `WalkContacts.Support` ignores a tread at or below the terrain, so such a porch is buried and does nothing. The fit now samples the terrain on a 5 × 5 grid over every landing and tread:

- A landing may be lifted at most 5 cm above the door sill (`MAX_LIFT`, a threshold upstand) to clear the highest ground under it by 1 cm. More than that needs the shared ground excavated, so the door is listed under `skipped` with the depth.
- A flush door (ground within 10 cm at the foot) that would need more lift gets no slab, only its letter plate.
- A tread below the terrain, or a flight climbing away from a door below its ground, is skipped the same way.
- The porch is now 1.00 m wide instead of 1.40 m, still 1.8 times the 0.56 m player, so a level slab fits the cross slope at more doors.

Result at main `9846207`: **three doors on three houses** keep a fit. Way 50215477 door 1 (station 2,284) gets a landing lifted 2.9 cm above its sill, two 0.11 m risers and one stone cheek. Way 50215602 door 1 and way 50215380 door 1 are flush and get letter plates only. Way 50215479 keeps no door: two drop over 1.25 m after the lift and one has a tread 4.5 cm into the bank. Six doors are skipped with reasons in `layer.json`; way 50215602 door 2 and way 50215477 door 2 are the two the review named. The cross slope at these doors is the limit, not the drawing: four full porches need a ground change, which this tool does not make.

[`draw.py`](draw.py) builds two PD01 batches from `layer.json` alone: `FacadeLime` for blocks, boards, cheeks and copings, and `Ironwork` for steel tread plates and letter plates. Each house gets one of three finishes from its id: stone, timber-coloured boards on a rendered riser, or steel plate. Boards are 4 cm thick and overhang each descending riser by a 2.5 cm nosing. Blocks run 12 cm below the lowest ground under them. Cheeks get a 2 cm coping. Each blank plate covers the printed slot on the original door leaf and projects 12 mm. Its dimensions follow the seeded door width and height. [`draw-report.json`](draw-report.json) records the cost: **90 triangles** (60 + 30) on top of Konvarce's 14,434. [`proposed-collisions.json`](proposed-collisions.json) holds the solid cheek. There is no wood texture in `Resources/Smichov`, so timber is a tint on `FacadeLime`.

[`Check/`](Check/Program.cs) uses the production WalkModel to leave each player car, walk or run to each entrance, and return at 60 and 10 Hz. The test reads the installed `WalkSteps.csv` and `Ground.bytes`. It checks the standing height, sampled treads, eye movement and clearance from the cheek. It also verifies the low cheek bounds for the camera and the rain coverage at the approaches. [`HOOKS.md`](HOOKS.md) records the shared generator inputs and outputs.

## Measure (206)

[`survey.csv`](survey.csv) lists every seeded door of every footprint within 40 m of the drive line between stations 2,068 and 2,560. The doors are the game's own: the same seeded bays that `buildings.py` draws and `entrance_paths` paves. They are not observed entrances.

| Column | Meaning |
| --- | --- |
| `gap` | Door sill minus the baked ground (PG01 plus WalkSteps) 1 m out. Positive means the door sits above the ground with nothing to climb. |
| `seen_from_road` | A clear plan line from a drive-line sample within 45 m to a point 0.3 m in front of the door, blocked by any other footprint. Plan only: terrain, planting and canopies are ignored. |
| `dressing_4m` | Garden, foliage and fixture collisions and the Konvarce, SouthGardens and DomovyEdge layers within 4 m of the door's front point. |
| `treads_3m` | WalkSteps treads within 3 m. |
| `generic` | Residential, seen, with no dressing and no treads. |

Result at main `9846207`: 60 doors on 24 footprints, 48 on 19 residential houses. 46 residential doors are seen from the road, 7 have any dressing nearby and none has a tread. **39 doors on 17 houses read as generic.** Sills sit up to 1.12 m above the ground (way 50215478, station 2,302) or 0.52 m below it.

## Group and layer (207)

The chooser takes the generic doors that are clear of the [Hill flat](../../Flats/README.md) door and the #204 garage bay by 25 m, and picks the 34 m cluster with the most houses, then the most doors needing a step. That is four houses between stations 2,250 and 2,357 on the hairpins below Pod Děvínem: ways 50215602, 50215477, 50215479 and 50215380.

[`layer.json`](layer.json) holds the fitted doors (three after the revision above). Each has:

- `landing` or `sill`: 1.00 m wide (1.40 m before the 242-244 revision), 0.90 m deep at sill height, starting 0.10 m off the wall line so it clears the 0.09 m wall rows in `Ground.bytes`.
- `tread`: equal risers of at most 0.17 m, 0.30 m treads, iterated until the flight meets the baked ground at its foot. Flights range from none to seven risers.
- `cheek`: a retaining edge on a side where the ground sits 0.18 m or more off the flight. A cheek that would cut an existing wall or obstacle is left out.
- `mail_slot`: on the door leaf 1.02 m above the sill.
- `garden_gate`: where the straight walk from the flight to the road crosses a garden fence row. No door in this group crosses one, so the layer has none. The synthetic test covers the case.
- `walk_steps`: the landing and treads in the `WalkSteps.csv` column order (`x, z, halfWidth, halfLength, yaw, height`).

One door, way 50215479 door 0, would drop 1.35 m. It is listed under `skipped`: a flight that tall needs a guard rail, which a person should design.

Materials are the existing `FacadeLime`, `FacadeBays` and `Ironwork` with tints. No roof details or balcony rails are proposed: nothing in the committed data supports them for these houses.

## Tests (208)

- Synthetic plot: equal risers within the 0.225 m WalkModel limit, a gate exactly where the walk crosses a fence, the landing starts off the wall row, a flush sill for 5 cm and no flight for a 2 m drop.
- Baked world: outputs current; a group of up to four residential houses in one cluster away from the flat and the garage bay; every solid clear of other footprints, PG01 boxes, WalkSteps, crowd promenades (0.23 m body), asphalt and the other porches; each flight meets the ground within one riser; cheeks retain at least 0.18 m.

## Integration hooks

[Three entrances, before and after](../../../../docs/unity/Na-Konvarce-entrances.jpg) · [The low porch in rain](../../../../docs/unity/Na-Konvarce-porch-wet.jpg). The views are offline renders with the original doorstep designs and game lighting. The two new risers are 110 mm each. All three door approaches remain outside, and the retaining cheek stops a low sight line while the camera can see over it.

[`HOOKS.md`](HOOKS.md) covers the drawing, cheek contact, camera top and walking rows. The landing and tread sit on the existing `entrance_paths` strip. All three standing positions are exposed to rain. The narrow existing trim at the tops of the doors stays close to the wall.

## Evidence and limits

- Measured or mapped: footprints (© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0), the baked ground fitted from ČÚZK DMR 5G (CC BY 4.0) and the committed collision layers.
- Game assumptions: door positions and sill heights come from the seeded house generator.
- Original design choices, not surveyed: every porch, cheek, slot and gate, their sizes and materials. No resident data, photograph or private detail was used. Do not present these as the real houses' entrances.
- The field checks use the offline WalkModel and static Vulkan rendering. Unity Editor verification remains unavailable.

# Hill garage: an open bay the GT can back into (tasks 182–184)

Task 182–184 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7791859183). Offline study and prototype only. Nothing in the game, the shared bakes or the collision data changes in this folder.

**Result:** one mapped garage on Pod Děvínem is reachable. The GT can **back in** from either direction, stop, get out through the driver's door and drive away. This passes at 30, 60 and 144 Hz, dry and in rain. **Driving in nose first does not work** on this 6.3 m street. A drive-in therefore depends on four shared changes, listed under [Hooks](#hooks).

## The spot

| | Value | Source |
| --- | --- | --- |
| Building | [OSM way 50215454](https://www.openstreetmap.org/way/50215454), `building=garage`, target `35184422304286` | `Survey/garages.csv` |
| Where | Right side of Pod Děvínem, route station 2788.1 m, zone C | `Survey/targets.csv` |
| Outline | 3.50 m road face × 6.20 m deep | `data/buildings.json` |
| Door | Closed door drawn today on the road face. Opening 2.88 × 2.42 m, sill 70.321 m, head 72.740 m | `buildings.Building.mapped_door`, read through `garage.py` |
| Height | 2.83 m shell (eaves 73.010 m). This is the generator's small-garage default; [HillHeights](../../HillHeights/heights.csv) holds this row as `low_shifted_cover` | estimate |
| Street | Asphalt from the door face to 6.25 m out. A wall row from the bake sits 6.4 m out, so the gap between obstacles is about 6.3 m | `Ground.bytes` |
| Door line | Road 70.181 m. Inside the outline the ground is grass at 70.322 m, so both wheel tracks climb a 0.140 m step at the door | `Ground.bytes` |
| Inside | 3.32 m between the wall rows and 6.02 m deep. The floor falls 0.161 m across the bay over 2.4 m and is level along it (0.001 m over 5 m) | `Ground.bytes` |

**Evidence vs estimates:** the outline, the tag and the street position are mapped data. The door being on the road face is the game's existing assumption; no photograph was checked. GARAGES.md says the same for all 33 garages. The open interior, the raised door and every fixture are **fictional and illustrative**. Nothing says the real garage is open or empty.

### Why this one

`approach.py` ranks all 33 OSM-tagged garages in `Survey/garages.csv` and writes [`approach.csv`](approach.csv). For each outline edge it walks outward to the first asphalt or setts, then records the gap, rise, grade, face width, depth and any baked obstacle a GT-wide strip would cross. Way 50215454 is the only face that sits directly on the carriageway: a 0.25 m gap, no kerb between the road and the face, a 3.50 m face and 6.20 m of depth. The next five garages (ways 380929251, 1375645465, 380929279, 380929322 and 388383120) are 2.25–3.25 m back, behind a 0.14 m pavement kerb.

## Files

| File | What |
| --- | --- |
| `ground.py` | Reads `Ground.bytes` (PG01) with the same height rule as `DistrictGround.Sample` |
| `approach.py`, `approach.csv` | Ranking of the 33 garages |
| `garage.py`, `site.json` | The chosen spot, read from `buildings.Building`. It includes the door opening, the exact collision row to remove, two pier rows to add and an `Overhangs.csv` ceiling row |
| `bay.py` | The open-bay geometry builder |
| `Drive/` | C# drive check with the production `DriveModel`, `DistrictGround`, `WalkModel` and `SightLine` |
| `test_hillgarage.py` | Offline geometry and data tests |

## The bay (`bay.py`)

This is an original design. It uses only the existing `FacadeLime` and `FacadeBays` materials, the building's own seeded wall and steel colours and the paint of the door drawn there today. The bake draws that door in paint `fcf3ee` (style 1).

- Front wall re-clad around the opening with `Wall.band`, keeping the existing steel coping (`garage_wall`). The piers are 0.31 m wide.
- Reveals through the 0.18 m wall, the lintel soffit, panelled jamb casings with two recessed panels each, a lintel beam, a zinc drip cap and a steel threshold strip.
- A raised up-and-over door lying under the ceiling: the painted leaf faces down, with nine cross slats, a pull handle at the leading edge and two guide rails. The lowest slat is 0.058 m below the opening head.
- A concrete floor triangulated on a 0.5 m grid. Every corner sits 0.012 m above the baked ground, so the wheels and the drawn floor agree.
- Interior wall faces and a ceiling 0.20 m below the eaves (72.810 m).
- Side fixtures on the piers: a wall lamp with a lit lens tile, and a small utility box.

The builder makes 488 triangles in two batches. Preview with `python3 bay.py --obj /tmp/hillgarage.obj` (scratch only; no pack is committed).

## Drive check

```sh
python3 unity/Tools/Smichov/HillGarage/garage.py     # rewrites site.json (the check reads it)
dotnet run -c Release --project unity/Tools/Smichov/HillGarage/Drive
cd unity/Tools/Smichov/HillGarage && python3 -m unittest test_hillgarage
```

.NET 8, about 30 seconds. Exit status 1 on failure. The output is identical between runs. The check uses the baked `Ground.bytes` with one change: the front wall row of this garage is swapped for the two pier rows. Inputs are on/off pedals with Shift (manoeuvre mode) and analogue steering, as from a pad. Pure pursuit steers the rear axle along a path. There is no traffic.

1. **Search:** a grid of lane lines, arc radii, look-ahead, offset, turn point and exit direction, at 60 Hz dry, for each approach direction.
2. **Replay:** the manoeuvre with the widest clearance runs at 30, 60 and 144 Hz, dry and in rain (12 runs).
3. **Visit:** drive past the door, reverse round the arc into the bay, and stop with the rear bumper 0.45 m from the back wall. Then `WalkModel.TryExit`, pull out and turn onto the lane. The car shuffles back on opposite lock whenever it comes within 0.3 m of anything. Finally it drives 15 m away.
4. **Pass rules:** SAT gap to every baked box above 0.02 m, peak `Impact` at most 0.01, roof at least 0.3 m under the opening head and under the raised leaf, the exit test passes, and the chase lens stays under the ceiling with the GT in view.

### Result on main `191c61c`

| | Back in from −u | Back in from +u |
| --- | --- | --- |
| Runs (30/60/144 Hz, dry and rain) | 6 PASS | 6 PASS |
| Grid manoeuvres passing at 60 Hz dry | 15 of 144 | 15 of 144 |
| Legs, time, top speed | 5 legs, 57 s, 7.2 km/h | 5 legs, 58 s, 6.3 km/h |
| Smallest gap | 0.12 m, to the pier | 0.16 m, to the wall 6.4 m across the street |
| Peak impact, pitch, roll | 0.000, 4.4°, 4.1° | 0.000, 4.4°, 5.2° |
| Parked | 0.30 m off centre, yaw error ≤ 0.3° | same |
| Side room | driver 1.04 m, passenger 0.45 m | same |
| Roof clearance | 1.00 m under the head, 0.94 m under the raised leaf | same |
| Exit | driver's door | driver's door |

- **Nose in fails:** 0 of 8 tried. The GT has to be straight by the time its front axle reaches the door, which means the rear axle must be straight about 2.5 m earlier. On a 6.3 m street that leaves too little room for the turn, so the nose meets the pier at about 30° (traced: stuck at 1.9 m from the door).
- **Leaving** works only with a three-point shuffle. A single forward turn out reaches the wall across the street.
- **Control:** with the unchanged obstacles, the same visit cannot get in, because the closed front wall stops it.
- **Camera:** with the GT backed in, the chase lens sits behind the car inside the bay, 5.78 m from the door. With the proposed ceiling row in `Overhangs.csv` it stays at y 72.59, under the 72.81 m ceiling. Without that row it rises to y 74.10, through the roof.

**Kerb:** both wheel tracks climb the 0.140 m step at the door while reversing at 4 km/h, with no impact. While developing the exit I saw something else: the GT stopped dead with its nose on the far kerb at about 0.1–0.2 km/h and crept up it over about 30 s. That is a slow-speed kerb-climbing limit in `DriveModel`, and I have not investigated it further.

## Hooks

These are the shared changes a drive-in would need. None is made here.

1. **Collision** (`street.obstacles()`, the building-wall loop): for building `35184422304286`, replace the row of the front edge (outline point 3 → 0, `site.json` `collision.remove`) with the two pier rows in `collision.add`. The check confirms that this row appears exactly once in the current `Ground.bytes`.
2. **Facade** (`buildings.Building.bake`, the `regular_walls()` loop before `exterior()`/`windows()` at about line 3342): for `self.primary` of this building, call the HillGarage builder (`bay.build`'s steps 1–6, using the house's batches) and `continue`, instead of `exterior()` + `windows()`. That suppresses `mapped_door` for this one face. The other three walls and the flat roof stay unchanged. The builder needs `house.garage_wall`, `house.walls`, `house.steel` and `house.ornate`. It only draws; it changes no seeded stream.
3. **Camera ceiling** (`street.obstacles(ceilings)`): append `site.json` `overhang` (`x,z,halfWidth,halfLength,yaw,ceiling`) to `ceilings`, so `Overhangs.csv` keeps the chase lens under the roof.
4. **Ground** (not tested): inside the outline the baked surface is grass with a 0.161 m cross-fall. A concrete or setts surface kind there, and optionally a lowered kerb at the door line, would match the drawn floor and change grip and sound. This is a ground rebake, so it is left to the owner of the shared bake.

## Limits

- No Unity editor or player ran here. The geometry was not rendered or looked at; only the numeric tests in `test_hillgarage.py` checked it.
- No traffic, residents or tram were tested. The street is part of the route, so a parked or manoeuvring GT blocks the lane while it backs in.
- The drive uses analogue steering. A keyboard driver (0/±1 steering) was not tested.
- The GT roof height (1.334 m) is taken from the `PlayerCar` measurements, not from `DriveModel`.
- The door position, interior and use are illustrative. Label it as a fictional open bay if it is shown in the game.

Sources: OpenStreetMap data © OpenStreetMap contributors, ODbL 1.0, through the committed survey files. The ground and collision data are the repository's own bakes.

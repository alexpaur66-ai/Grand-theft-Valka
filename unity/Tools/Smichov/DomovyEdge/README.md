# Ženské domovy public edge

`Smichov/DomovyEdge` is a separate, render-only pass beside [Smichov/Domovy](../Domovy/README.md). It adds four details that OpenStreetMap supports:

- the walls around the E1 metro stairhead on Stroupežnického;
- the lift gate on the south drive, shown raised;
- three cycle stands with one bicycle in the north court;
- paving-stone inlays on the mapped north court paths.

It moves no pavement, path, door, wall or collider. Rows for the solid parts are proposals in [`proposed-collisions.json`](proposed-collisions.json). The runtime does not read them. Registration is for the integrator. The pack is not yet listed in `MeshPack.cs` or loaded by `PragueGame.cs`.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0
python3 unity/Tools/Smichov/DomovyEdge/edge.py            # write DomovyEdge.bytes and proposed-collisions.json
python3 unity/Tools/Smichov/DomovyEdge/edge.py --check    # rebuild and compare both
python3 -m unittest discover -s unity/Tools/Smichov/DomovyEdge -v
python3 unity/Tools/Smichov/DomovyEdge/views.py           # about 30 s, rewrites views/*.jpg
```

The generator reads the committed `Ground.bytes`, `Domovy.bytes`, `data/buildings.json` and `sources.json`. Rebuild it after any rebake of Ground or Domovy. The check and the tests catch stale output.

## Sources

[`sources.json`](sources.json) is a reduced snapshot from the OpenStreetMap editing API, retrieved 16 December 2026. It is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [`snapshot.py`](snapshot.py) creates it. It keeps the version, the last edit date, the tags used here and the projected coordinates. It leaves out contributor names, business names, contacts and house numbers. No photographs or street imagery were used. A Wikimedia Commons search for the stairheads returned an error page from this environment, so no photograph was checked. Textures are the existing `FacadeLime`, `Granite` and `Setts`. The metalwork, well and bicycle use vertex colours only.

## 53 · Investigation

Coordinates are metres, X east and Z north, from `data/projection.py`. Measured means projected from OSM or sampled from the baked game data. The game pavement and grass are kinds 2 and 3 in `Ground.bytes`.

### The two U-shaped walls are metro stairheads

| | E1, way 30625500 | E2, way 988089795 |
| --- | --- | --- |
| Tags | `barrier=retaining_wall`, `height=1`, `source=cuzk:ruian` | `barrier=retaining_wall`, `height=1` |
| Subway entrance node | 1119424644, `name=E1`, at (−34.26, −361.83) | 1119424623, `name=E2`, at (−38.55, −420.95) |
| Steps way | 374521959, 46 steps, handrails, `tactile_paving=yes`, ends at E1 | 374521962, 38 steps, handrails, `covered=no`, ends at E2 |
| Open end, measured | Midpoint (−34.05, −361.77), 3.57 m wide, faces north | Midpoint (−38.60, −420.79), 3.75 m wide, faces west |
| Length, measured | 9.18 m from the open end to the closed end | 7.91 m |
| Game fixture | Metro sign 17593305469060, 0.20 m from the open-end midpoint | Metro sign 17593305469039, 0.09 m from the open-end midpoint |
| Baked ground inside | Mostly grass. The west leg follows the pavement edge. | Grass, crossed by a diagonal pavement band |

Each steps way runs from below ground at the closed end up to the subway entrance node at the open end. The walls therefore enclose open stairs, not a planter. In the game the metro has no underground level, and the ground inside each U is flat.

**E1 can be placed.** The pavement between the east wing and the west wall stays at least 1.5 m wide from Z −362.5 to −371. The test samples it every 0.5 m. The mapped sidewalk centreline (way 141693320) passes 0.50 m from the wall face. A car on Stroupežnického is separated from the wall by about 6 m of verge.

**E2 is recorded, not placed.** The baked pavement band from (−26, −414.5) to (−46, −423) crosses the inside of the U. The south wall would sit on the remaining 0.5–1 m of pavement beside the kerb of Za Ženskými domovy. A solid U would close that walk. In OSM the sidewalk (way 141693320) runs north of the stairhead, through (−27.90, −414.57), (−41.73, −417.68) and (−41.16, −421.57).

**Proposed pavement correction for E2.** Add a 2 m pavement strip along those three points and return the strip inside the U to grass or to a well. The strip's centreline passes about 1.9 m north of the north wall. Its edge then clears the wall by about 0.9 m. The nearest existing obstacle is at (−29.83, −419.04), 0.21 m half-size, 4 m from the strip. When this lands, add the three rows under `stairhead_e2_after_pavement_change` and change `PLACED_STAIRHEADS` in `edge.py`. `test_e2_recorded_until_pavement_changes` fails once less than 3 m² of pavement remains under E2, which is the signal to reconsider.

**The existing metro signs stand inside the stair mouths.** They divide each 3.6 m opening into two lanes of about 1.3 m. Moving them beside the stairheads would be a `fixtures.py` change. They are left as they are.

### Lift gate 338726882

The node has `barrier=lift_gate`, `bicycle=yes` and `foot=yes`. It is the last node of the drive, way 30625498 (`service=parking_aisle`, `access=customers`). This is where the drive meets the private south court parking, way 779837366 (`capacity=40`). In the game the node is on the 4.26 m drive asphalt. Pavement of 1.37 m runs on each side, then grass. Lowering the boom would close the drive, so it is shown raised. The housing stands on the grass verge, 0.30 m past the west pavement edge. The drive and both pavement strips stay open. The mapped parking area reaches south of the gate to about Z −424 west of the drive. The game shows grass there. That part is not needed for this pass.

### North court and the cycle stands

The court is `landuse=village_green`, way 318903039. Both mapped paths, ways 377460100 and 377460101, have `surface=paving_stones`. The Ostrovského sidewalk, way 620358075, has `surface=asphalt`. The game draws all of them with the same mosaic. The change of paving at the edge of the green is therefore supported.

The bicycle parking node 2499135997 has `bicycle_parking=stands`, `capacity=5` and `covered=no`. It is the furniture point 17594685180413. The integration notes on issue #7 report no fixture within 33 m of it. It sits 2.35 m in front of the central bar wall (game face 8), 0.26 m from the centreline of path 377460100, and 1.9 m east of the entrance projection. The pavement between the path and the wall is about 4.7 m wide.

The three path joins from #107 end north of the green. None of the new elements lies within 3 m of them or of the SideStreets walk to the main entrance.

OSM also maps two sculptures in the court, nodes 3808331006 and 3808331008 (`tourism=artwork`, `artwork_type=sculpture`). No permitted image was checked, so they are not modelled.

### Walker data

Walk row 168 in `Crowd/Promenades.csv`, from (−38.0, −354.6) to (−32.2, −386.5), passes 0.47 m from the face of the E1 west wall. That is wider than half the walker's 0.56 m width, but narrower than the 0.5 m margin in the Domovy tests. Moving its start 0.4 m west would give a 0.85 m gap, with about 2 m of pavement left between the walk and the east wing. All other walks stay more than 3 m from the new rows.

## 54 · What the pass draws

All dimensions are estimates unless marked mapped.

- **E1 walls.** The walls follow the mapped line, with an estimated thickness of 0.22 m. They are concrete-toned `FacadeLime`, with a 0.30 m `Granite` coping 0.07 m thick. The level top is set 1.0 m (the mapped `height`) above the mean baked ground. The visible height is 0.86–1.13 m. The ground inside is covered by a dark well 8 mm above the ground. It darkens over 2.6 m from the open end. Eight pale nosing lines at a 0.30 m pitch suggest the descending stairs without cutting the ground. The open end stays open. No railing is added: only handrails on the steps are mapped.
- **Lift gate.** The housing is a grey cabinet, 0.36 × 0.30 × 1.02 m, with a dark plinth and cap. The raised boom has red and white bands and is 6.0 m long, enough to span the west pavement and the drive. Housing side, colours and sizes are estimates.
- **Cycle stands.** Three inverted-U steel stands, 0.70 m long and 0.75 m high, stand parallel to the wall at 1.9 m intervals. Their axis is 1.05 m from the wall plane. The first stand is at the mapped point, the others run east. Three stands give six spaces, near the mapped capacity of five. One original bicycle in green leans on the wall side of the first stand. Every part lies at least 1.3 m from the mapped path centrelines and 7 m from the main entrance.
- **Court pavers.** `Setts` at a 2.2 m texture repeat, in cooler grey than the #103 threshold. It covers the game pavement inside the mapped green, 309.6 m². It lies flush, 4 mm above the ground faces. It leaves a 3 cm gap around everything in Domovy.bytes that lies within 3 cm of the ground: the entrance thresholds and the lowered bollard caps, 7.7 m² in all. Grass, joins and the Ostrovského sidewalk are unchanged.

Nothing is placed east of Stroupežnického, in the terminal area, or on #103's entrance, canopy, threshold or bollards.

## 55 · Pack, rows and checks

`Resources/Smichov/DomovyEdge.bytes` is a deterministic PD01 pack with 4 batches and 2,734 triangles:

| Batch | Texture |
| --- | --- |
| DomovyEdge · stairhead walls | Smichov/FacadeLime |
| DomovyEdge · coping | Smichov/Granite |
| DomovyEdge · court pavers | Smichov/Setts |
| DomovyEdge · metalwork and well | none, vertex colour |

[`proposed-collisions.json`](proposed-collisions.json) uses the PG01 convention. Each row is `[x, z, half width, half length, yaw]`, in metres from the route origin, with yaw in degrees clockwise from +Z along the length axis.

| Group | Rows | What they cover |
| --- | ---: | --- |
| `stairhead_e1` | 3 | The three wall legs, 0.11 m half-width, overlapping at the corners. The open end has no row. |
| `lift_gate` | 1 | Housing and boom foot, 0.48 × 0.44 m |
| `bicycle_parking` | 4 | Three stands and the bicycle |
| `stairhead_e2_after_pavement_change` | 3 | Not for use until the E2 pavement correction lands |

The tests cover:

- byte-identical rebuilds of the pack and rows;
- Unity winding;
- the budget;
- tight rows that contain every solid part;
- ground fit: pavers 3–6 mm above the ground, the well 6–13 mm, uprights starting at or below the ground;
- walker clearance;
- the mapped paths, the SideStreets entrance walk and the #107 joins;
- exclusion of the area east of Stroupežnického;
- the E1 through pavement;
- the E2 decision;
- the gate housing on the verge with the drive open;
- the cycle stands on pavement away from the entrance;
- pavers that stay off Domovy and inside the mapped green.

The `views/*.jpg` images are offline numpy renders that reuse the [Domovy renderer](../Domovy/views.py). They are not Unity captures. Each image shows the same camera without the pass on the left and with it on the right. Both halves include Domovy. The views are:

- `stairhead`: on foot north of E1;
- `stairhead-road`: car eye height on Stroupežnického;
- `gate`: from Za Ženskými domovy;
- `stands`: in the north court;
- `court`: from the Ostrovského end of the centre path.

The views have no shadows, reflections or lightmaps.

## Integration

1. Add `Smichov/DomovyEdge` next to `Smichov/Domovy` in `MeshPack.cs` and `PragueGame.cs`.
2. Copy the three placed groups into the shared obstacle data and rebake Ground. Leave out the E2 group.
3. Optionally move walk row 168 west.
4. Then check the following in Unity:
   - the well and nosings for depth fighting at distance and after rain;
   - the boom silhouette at blue hour;
   - a walk from Ostrovského to the entrance and past the stands.

Native playback remains unverified.

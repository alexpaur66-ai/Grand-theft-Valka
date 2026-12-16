# Ženské domovy public edge

`Smichov/DomovyEdge` adds the E1 and E2 metro stairheads, the raised south gate, three cycle stands with one bicycle and north court stone paving. The runtime loads the pack with [Smichov/Domovy](../Domovy/README.md). The street baker reads [proposed-collisions.json](proposed-collisions.json) and writes ten active oriented obstacle boxes into Ground.bytes.

Start with current ground surfaces and the current Domovy pack. After a surface change, regenerate DomovyEdge and then rebake Ground with the resulting obstacle rows. The final checks require matching geometry, collision rows and pedestrian paths.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0
python3 unity/Tools/Smichov/DomovyEdge/edge.py            # write DomovyEdge.bytes and proposed-collisions.json
python3 unity/Tools/Smichov/street.py                  # include the new rows in Ground
python3 unity/Tools/Smichov/DomovyEdge/edge.py --check    # rebuild and compare both
python3 -m unittest discover -s unity/Tools/Smichov/DomovyEdge -v
python3 unity/Tools/Smichov/DomovyEdge/views.py           # about 30 s, rewrites views/*.jpg
```

The generator reads the committed `Ground.bytes`, `Domovy.bytes`, `data/buildings.json` and `sources.json`. Rebuild it after any rebake of Ground or Domovy. The check and the tests catch stale output.

## Sources

[`sources.json`](sources.json) is a reduced snapshot from the OpenStreetMap editing API, retrieved 16 December 2026. It is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [`snapshot.py`](snapshot.py) creates it. It keeps the version, the last edit date, the tags used here and the projected coordinates. It leaves out contributor names, business names, contacts and house numbers. No photographs or street imagery were used. A Wikimedia Commons search for the stairheads returned an error page from this environment, so no photograph was checked. Textures are the existing `FacadeLime`, `Granite` and `Setts`, plus `TactilePaving` at each entrance. The metalwork, well and bicycle use vertex colours only.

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
| Approach | West pavement along the east wing | Mapped sidewalk north of the opening |

Each steps way runs from below ground at the closed end up to the subway entrance node at the open end. The walls therefore enclose open stairs, not a planter. In the game the metro has no underground level, and the ground inside each U is flat.

**E1.** The through pavement runs west of the stairhead beside the east wing. The test samples its width every 0.5 m and requires more than 1.5 m. The mapped sidewalk centreline (way 141693320) clears the nearest wall by 0.50 m.

**E2.** The through pavement follows the last three points of way 141693320 past the north side and around the west end. It clears the wall by 1.73 m. The walking check follows the bend, passes both sides of each sign and approaches the back wall. A new 2 m wide connection to the east kerb is an estimate. A diagonal band of pavement crossed the earlier version of this well.

**Metro signs.** The existing paired posts stand along the axis of each opening. Their collision boxes leave at least 1.43 m on both sides at E1 and 1.61 m at E2. The sign positions and their collisions come from `fixtures.py`. The two stairheads have open mouths and flat interior surfaces. A player can walk between the parapets. There is no underground access.

### Lift gate 338726882

The node has `barrier=lift_gate`, `bicycle=yes` and `foot=yes`. It is the last node of the drive, way 30625498 (`service=parking_aisle`, `access=customers`). This is where the drive meets the private south court parking, way 779837366 (`capacity=40`). In the game the node is on the 4.26 m drive asphalt. Pavement of 1.37 m runs on each side, then grass. Lowering the boom would close the drive, so it is shown raised. The housing stands on the grass verge, 0.30 m past the west pavement edge. The drive and both pavement strips stay open. The mapped parking area reaches south of the gate to about Z −424 west of the drive. The game shows grass there. That part is not needed for this pass.

### North court and the cycle stands

The court is `landuse=village_green`, way 318903039. Both mapped paths, ways 377460100 and 377460101, have `surface=paving_stones`. The Ostrovského sidewalk, way 620358075, has `surface=asphalt`. The game draws all of them with the same mosaic. The change of paving at the edge of the green is therefore supported.

The bicycle parking node 2499135997 has `bicycle_parking=stands`, `capacity=5` and `covered=no`. It is the furniture point 17594685180413. The integration notes on issue #7 report no fixture within 33 m of it. It sits 2.35 m in front of the central bar wall (game face 8), 0.26 m from the centreline of path 377460100, and 1.9 m east of the entrance projection. The pavement between the path and the wall is about 4.7 m wide.

The three path joins from #107 end north of the green. None of the new elements lies within 3 m of them or of the SideStreets walk to the main entrance.

OSM also maps two sculptures in the court, nodes 3808331006 and 3808331008 (`tourism=artwork`, `artwork_type=sculpture`). No permitted image was checked, so they are not modelled.

### Walker data

The resident on line 168 of `Crowd/Promenades.csv` walks from (−38.8, −354.6) to (−32.2, −386.5). The revised line clears the E1 west wall by 0.84 m. The old start at X −38 left only 0.47 m. Every resident must clear the new obstacles by the 0.67 m used in `Crowd/routes.py`.

## 54 · What the pass draws

All dimensions are estimates unless marked mapped.

- **E1 and E2 walls.** The walls follow the mapped line, with an estimated thickness of 0.22 m. They are concrete-toned `FacadeLime`, with a 0.30 m `Granite` coping 0.07 m thick. The level top is set 1.0 m (the mapped `height`) above the mean baked ground. The coping has mitred corners to avoid overlapping top surfaces. The ground inside is covered by a dark well 8 mm above the ground. It darkens over 2.6 m from the open end. Eight pale nosing lines at a 0.30 m pitch suggest the descending stairs without cutting the ground. Each side has a recessed stainless handrail with a short level lead-in, an inclined section and brackets. The 48 mm profile and panel joints are estimates. Walkable 1.44 × 0.48 m tactile strips mark the thresholds. E1 has a mapped tactile paving tag. The E2 strip is inferred.
- **Lift gate.** The housing is a grey cabinet, 0.36 × 0.30 × 1.02 m, with a dark plinth and cap. The raised boom has red and white bands and is 6.0 m long, enough to span the west pavement and the drive. Housing side, colours and sizes are estimates.
- **Cycle stands.** Three inverted-U steel stands, 0.70 m long and 0.75 m high, stand parallel to the wall at 1.9 m intervals. Their axis is 1.05 m from the wall plane. The first stand follows the mapped point along the wall, offset 1.30 m toward the building to clear the path. The other stands run east. Three stands give six spaces, near the mapped capacity of five. One original bicycle in green leans on the wall side of the first stand. Every part lies at least 1.3 m from the mapped path centrelines and 7 m from the main entrance.
- **Court pavers.** `Setts` at a 2.2 m texture repeat, in cooler grey than the #103 threshold. It covers the game pavement inside the mapped green, 309.6 m². It lies flush, 4 mm above the ground faces. It leaves a 3 cm gap around everything in Domovy.bytes that lies within 3 cm of the ground: the entrance thresholds and the lowered bollard caps, 7.7 m² in all. Grass, joins and the Ostrovského sidewalk are unchanged.

Nothing is placed east of Stroupežnického, in the terminal area, or on #103's entrance, canopy, threshold or bollards.

## 55 · Pack, rows and checks

`Resources/Smichov/DomovyEdge.bytes` is a deterministic PD01 pack with 5 batches and 4,358 triangles at the current ground triangulation.

| Batch | Texture |
| --- | --- |
| DomovyEdge · stairhead walls | Smichov/FacadeLime |
| DomovyEdge · coping | Smichov/Granite |
| DomovyEdge · court pavers | Smichov/Setts |
| DomovyEdge · metalwork and well | none, vertex colour |
| DomovyEdge · tactile thresholds | Smichov/TactilePaving |

[`proposed-collisions.json`](proposed-collisions.json) uses the PG01 convention. Each row is `[x, z, half width, half length, yaw]`, in metres from the route origin, with yaw in degrees clockwise from +Z along the length axis.

| Group | Rows | What they cover |
| --- | ---: | --- |
| `stairhead_e1` | 3 | The three wall legs, 0.11 m half-width, overlapping at the corners. The open end has no row. |
| `stairhead_e2` | 3 | The same three legs around the west-facing opening. |
| `lift_gate` | 1 | Housing and boom foot, 0.48 × 0.44 m |
| `bicycle_parking` | 3 | One box contains both the bicycle and its stand. The remaining two cover one stand each. |

The tests cover:

- byte-identical rebuilds of the pack and rows;
- Unity winding;
- the budget;
- tight rows that contain every solid part;
- ground fit: pavers 3–6 mm above the ground, the well 6–13 mm, uprights starting at or below the ground;
- walker clearance;
- the mapped paths, the SideStreets entrance walk and the #107 joins;
- exclusion of the area east of Stroupežnického;
- both through pavements, supported sign feet and clearance at the openings;
- exactly one matching PG01 row for each active box and no intersections with pre-existing boxes;
- continuous coping with no overlapping corner caps;
- the gate housing on the verge with the drive open;
- the cycle stands on pavement away from the entrance;
- pavers that stay off Domovy and inside the mapped green.

The `views/*.jpg` images are offline numpy renders that reuse the [Domovy renderer](../Domovy/views.py). They are not Unity captures. Each image shows the same camera without the pass on the left and with it on the right. Both halves include Domovy. The views are:

- `stairhead`: on foot north of E1;
- `stairhead-e2`: on foot west of E2;
- `stairhead-road`: car eye height on Stroupežnického;
- `gate`: from Za Ženskými domovy;
- `stands`: in the north court;
- `court`: from the Ostrovského end of the centre path.

The views have no shadows, reflections or lightmaps.

## In-game checks

Walk past both signs and along each through pavement. Check the wells and stair markings at a distance and after rain, the raised boom at blue hour, and the walk from Ostrovského to the main entrance past the cycle stands. Check the court paving against the thresholds and bollard caps. Native playback remains unverified.

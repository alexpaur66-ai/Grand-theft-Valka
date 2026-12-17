# Ženské domovy south court

Tasks 56–58 on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7). The parking court sits south of Ženské domovy, behind the raised lift gate from [DomovyEdge](../DomovyEdge/README.md). The original loop crossed the lawn. The installed asphalt apron now surrounds two planted islands and meets both pavements at the gate. There are nine marked bays, six parked cars and two low wheel stops. The surface adds about 529 m² of asphalt to the district. Four shrubs were removed and all 2,136 tree contacts retained.

[Try the two parking routes](../../../../docs/unity/Domovy-parking.md) · [Compare the new court at street level](../../../../docs/unity/Domovy-south.jpg).

## Rebuild

Use the [shared tool dependencies](../README.md) and run from the project root. With the tracked site and ground in place, run the checks below. For an apron change, write the plan before regenerating the surface and fleet. Run the street bake once more after any change to parked boxes. The two 10 cm high stops are visual only. Keep them out of the full-height obstacle list.

```sh
python3 unity/Tools/Smichov/SouthCourt/court.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Fleet/build.py
python3 unity/Tools/Smichov/foliage.py --geometry-only
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/details.py
python3 unity/Tools/Smichov/atlas.py
python3 unity/Tools/Smichov/lightmap.py
python3 unity/Tools/Smichov/SouthCourt/court.py --pack
python3 unity/Tools/metadata.py
python3 unity/Tools/Fleet/check.py
python3 unity/Tools/Smichov/SouthCourt/court.py --check
python3 -m unittest discover -s unity/Tools/Smichov/SouthCourt -v
python3 unity/Tools/Smichov/SouthCourt/plan.py --exits
python3 unity/Tools/Smichov/SouthCourt/drive_plan.py
dotnet run -c Release --project unity/Checks/SideStreets
dotnet run -c Release --project unity/Checks/SideStreets -- --wet
```

The line painter uses the public asphalt groups in street order. It excludes the Pod Děvínem garage floor by its [mapped outline](../HillGarage/site.json) and ignores non-asphalt groups such as the recycling pad. This keeps the spatial index and paint triangle order stable when those surfaces are present.

The generator reads `sources.json`, `Ground.bytes` (obstacle rows), `data/foliage-collisions.json`, the `lift_gate` row in `DomovyEdge/proposed-collisions.json`, `Crowd/Promenades.csv` and the Fleet's `parking.SHAPES`. Rerun it after any change to those files. The `--check` and the tests catch stale output.

![Top view of the proposed apron, keep-clear aisle and candidate bays](plan.png)

`plan.png` is a 2D diagram of `court.json` over the baked ground. It is not a render.

## Sources

[`sources.json`](sources.json) is a reduced snapshot from the OpenStreetMap editing API, retrieved 16 December 2026. It is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [`snapshot.py`](snapshot.py) creates it. It keeps the version, the last edit date, the tags used here and the projected coordinates. It leaves out contributor names, changesets, addresses and business names. No imagery or photographs were used. Bay layout, line widths and wheel stops are not mapped in OSM. Here they are estimates, not observations.

## 56 · Investigation

Coordinates are metres from the route origin (`data/projection.py`), +X east, +Z north. *Measured* means projected from OSM or read from the committed game data at `9807f92`. *Estimated* means chosen here.

### What OSM maps

| Feature | OSM | Tags | Measured |
| --- | --- | --- | --- |
| Parking outline | way 779837366 v4, 2026-03-26 | `amenity=parking`, `parking=surface`, `access=private`, `capacity=40`, `surface=asphalt` | 828.98 m², 8 corners. The lift gate node is one corner. |
| Aisle loop | way 1567064527 v1, 2026-10-10 | `highway=service`, `service=parking_aisle`, `access=customers`, **`surface=grass_paver`** | From the gate north to (−61.64, −403.19), west to (−81.02, −406.68), south to a dead end at (−79.28, −418.92) |
| Drive | way 30625498 v7, 2026-10-10 | `service=parking_aisle`, `access=customers`, `surface=asphalt` | Ends at the gate |
| Lift gate | node 338726882 v3 | `barrier=lift_gate`, `bicycle=yes`, `foot=yes` | (−59.35, −418.78) |
| Grass | way 1536120648 v1, 2026-07-07 | `landuse=grass` | Overlaps the parking outline by 86.34 m²: a tongue from (−66.70, −419.33) north to (−68.07, −411.21) and (−76.43, −412.70), then south to the outline |
| Za Ženskými domovy sidewalk | way 141693321 v8 | `footway=sidewalk`, `surface=asphalt`, `lit=yes` | 7.5 m south of the outline at its nearest |
| Building part | way 462553999 v2 | `building:part`, 7 levels | 5.8 m north and east of the outline |

The bbox has no mapped trees, lamps, entrances, drains, kerbs or bollards within 15 m of the outline. The only kerb node (13100047319) is at the Stroupežnického crossing, 14 m away.

### Conflicts

- **Surface.** The outline says asphalt. The newer aisle says grass pavers. Only the outline describes the whole court, so the apron follows it. If the owner or a permitted photograph shows grass pavers on the loop, the same polygon can carry a paver texture instead. This is unverified.
- **Grass tongue.** The newer `landuse=grass` cuts into the outline. The apron treats the overlap as an unpaved island (`unpaved.grass`). The aisle loop runs around it and does not cross it.
- **Capacity.** OSM gives 40 places. The outline holds 828.98 m². With a 6 m aisle, 2.5 × 5.0 m bays and the islands, nine candidates pass every check here. Forty would need narrower bays and aisles, or bays outside the outline. Nothing supports an exact layout, so none is claimed.

### Before the parking work (9807f92)

- Inside the outline, the baked ground is 480 m² of grass, 141 m² of pavement and 208 m² of asphalt. The asphalt is the aisle loop, built from the OSM line at 2.12 m half width, with 1.38 m pavement shoulders. Asphalt sits 0.14 m below grass and pavement (`surfaces.CURB`).
- Two procedural trunks from `foliage-collisions.json`: (−86.870, −417.792), radius 0.199 m, is in fact 0.15 m *outside* the outline's west edge on the mapped grass. (−54.861, −409.023), radius 0.243 m, is inside, 3.13 m from the east edge. Both stay unpaved.
- The DomovyEdge boom housing row at (−63.078, −419.272) is 0.43 m inside the outline, on today's grass verge, 0.30 m past the west pavement strip of the drive.
- The nearest lamp and fixture boxes (`fixture-collisions.json`) are on the south sidewalk, more than 5 m outside the outline. No `Details` (drains), `Tactile`, `Fixtures` or `Crowd` geometry lies inside it. No walker route in `Promenades.csv` comes within 8 m.
- Facing walls of Domovy: the lowest glazing within 6 m of the apron is a ground-floor window sill 1.81 m above the ground. There is no door to keep clear on the court side. The building walls are at least 3.6 m from the outline.
- `Foliage.bytes` has procedural shrubs and ground cover on today's lawn inside the apron, in four clusters around (−54.0, −413.4), (−54.9, −409.1) (the ring around the east trunk, 1.3–1.7 m out), (−66.3, −416.2) and (−74.3, −410.6). They should go when Foliage is rebaked after the paving. The two trunks and their crowns stay. Over the bays the lowest tree leaves are 3.87 m up and the branches 7.42 m up, both at SC09. The lower leaves at SC07 are the ground cover listed above.

## 57 · The polygon and the bays

### Apron for `surfaces.py`

`court.json → apron` is one valid polygon with one hole, on a 5 mm grid. Area 737.47 m². It is:

> parking outline − mapped grass − two tree islands − housing verge

- **Tree islands.** These are 16-gons that keep 1.00 m clear of each trunk centre (estimate). The east trunk is the hole. The west trunk takes a notch from the west edge.
- **Housing verge.** This is the DomovyEdge `lift_gate` box grown by 0.30 m (estimate). It leaves a small notch at the gate, and the housing stays on grass.
- The polygon stays within the mapped outline. It does not reach the drive below the boom or its two 1.37 m pavement strips, the Za Ženskými domovy sidewalk or any building. Union it with the existing road loop. The apron already contains every part of the loop inside the outline.

Exterior, counter-clockwise in X/Z:

```
[-55.49,-417.96] [-55.47,-415.29] [-50.76,-414.37] [-54.15,-394.75] [-89.365,-400.38]
[-86.875,-416.775] [-86.48,-416.85] [-86.15,-417.07] [-85.93,-417.4] [-85.85,-417.79]
[-85.93,-418.18] [-86.15,-418.515] [-86.48,-418.735] [-86.575,-418.755] [-85.76,-424.12]
[-75.02,-422.305] [-76.43,-412.7] [-68.07,-411.21] [-66.7,-419.33] [-63.61,-419.355]
[-63.68,-418.825] [-62.61,-418.685] [-62.52,-419.365] [-61.72,-419.375] [-59.35,-418.78]
```

Hole (the island around the east trunk):

```
[-54.14,-408.3] [-53.92,-408.635] [-53.84,-409.025] [-53.92,-409.415] [-54.14,-409.745]
[-54.47,-409.965] [-54.86,-410.045] [-55.25,-409.965] [-55.58,-409.745] [-55.805,-409.415]
[-55.88,-409.025] [-55.805,-408.635] [-55.58,-408.3] [-55.25,-408.08] [-54.86,-408.005] [-54.47,-408.08]
```

### Keep clear

`court.json → keep_clear` is 312.96 m² of the apron with no bay, stop or parked car:

- the OSM aisle loop with a 6.0 m width (estimate: the common Czech aisle for 90° bays). Only 0.04 m² of the band falls on unpaved ground inside the outline, by the gate;
- the gate zone, 6.0 m north of the boom and ±4.50 m across the drive. That covers the housing, the drive and both pavement strips through the gate (`foot=yes`).

The aisle's west leg is a mapped dead end. The open apron south of it, between the grass tongue and the west edge, is left without bays for turning.

### Candidate bays

The poses are bay centres. Yaw is in degrees clockwise from north, pointing from the car's centre to its nose. Use the car origin midway between the axles at the bay centre. For 90° bays the nose points into the bay (nose-in). Reverse-in is yaw + 180. The exit below was tested for the yaw listed. The bay sizes are estimates: 2.50 × 5.00 m for 90° bays and 6.00 × 2.30 m for parallel bays. The Fleet's largest envelope (`parking.SHAPES`, delivery van, with mirrors) is 2.002 × 4.690 m.

| Bay | Kind | x | z | Yaw | Wheel stop | Fleet side / end spare | To apron edge | To trunk | To boom housing | Nearest PG01 box | Clear towards aisle | GT exit clearance | GT exit (m, lock) |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| SC01 | 90° | −55.587 | −406.553 | 81.64 | yes | 0.25 / 0.15 | 0.29 | 1.30 | 11.96 | 1.02 | 6.00 | 0.58 | back 2.25, back 5.27 left |
| SC02 | 90° | −55.950 | −404.080 | 81.64 | yes | 0.25 / 0.15 | 0.83 | 3.80 | 14.12 | 3.52 | 15.00 | 0.58 | back 1.25, back 5.27 right |
| SC03 | 90° | −66.281 | −409.438 | 261.64 | — | 0.25 / 0.15 | 0.24 | 8.86 | 8.72 | 8.59 | 6.00 | 0.58 | back 5.27 left |
| SC04 | parallel | −65.328 | −399.637 | 259.79 | — | 0.15 / 0.66 | 1.85 | 11.43 | 18.34 | 7.28 | 7.05 | 1.53 | back 1.70, S-curve 2 × 3.80 |
| SC05 | parallel | −71.233 | −400.701 | 79.79 | — | 0.15 / 0.66 | 1.97 | 15.31 | 18.40 | 7.37 | 6.00 | 0.73 | back 0.80, S-curve 2 × 4.68 |
| SC06 | parallel | −77.138 | −401.764 | 259.79 | — | 0.15 / 0.66 | 2.09 | 15.97 | 19.82 | 7.52 | 6.00 | 1.47 | S-curve 2 × 2.93 |
| SC07 | parallel | −71.927 | −409.259 | 259.79 | — | 0.15 / 0.66 | 1.44 | 13.93 | 10.70 | 10.70 | 6.00 | 1.07 | S-curve 2 × 2.63 |
| SC08 | parallel | −84.706 | −410.234 | 171.91 | — | 0.15 / 0.66 | 1.95 | 4.66 | 20.70 | 4.41 | 8.55 | 1.53 | back 1.70, S-curve 2 × 3.80 |
| SC09 | parallel | −83.862 | −416.174 | 351.91 | — | 0.15 / 0.66 | 1.05 | 2.06 | 18.96 | 1.83 | 6.65 | 1.28 | back 1.40, S-curve 2 × 3.51 |

All distances are in metres. "Fleet side / end spare" is the space between the largest Fleet envelope and the bay lines on each side and at each end. "Clear towards aisle" is the open apron in front of the bay mouth, up to the next bay or edge. "GT exit clearance" is the smallest gap between the GT's swept body and the apron edge, an island, the housing, any PG01 box or the largest Fleet envelope in every other bay. The GT uses `DriveModel.cs`: 0.915 × 2.12 m half extents, 1.24 m half wheelbase and 0.637 rad full lock, for a 3.35 m rear-axle radius. The search allows a straight reverse, then full-lock arcs. Corners, mirrors and real driver skill are not modelled. `court.json → bays[].measured` holds the same numbers, and `corners` holds the bay outlines.

How the bays were chosen: for each leg of the mapped aisle and each side, 90° bays come first and parallel bays second. They are stepped 0.1 m along the leg from the gate end. A bay is accepted when it lies 0.20 m inside the apron, misses the keep-clear area, other bays and every PG01 box by 0.30 m, has 6.0 m of apron in front (90° bays), and the GT can leave it with every other bay occupied. The first bay that fails is dropped, and the check repeats.

### Paint, wheel stops and collisions

- **Bay lines.** There are 14 white separators, 0.12 m wide: 4.60 m long beside the 90° bays, and 2.00 m ticks at the ends of the parallel bays. Lines between neighbours are shared. They have no head lines, numbers or symbols. All lines are estimates. `--pack` projects them onto the baked asphalt with `markings.PavedFaces`, 9 mm up, and uses the `Smichov/Paint` cutout texture like the street markings.
- **Wheel stops.** Two concrete stops, 1.60 × 0.15 × 0.10 m in vertex colour, set 0.60 m from the bay head. They are placed only where the head meets unpaved edge or verge (SC01 and SC02, facing the east verge). Their inner face is 1.825 m from the bay centre. The furthest tyre of any Fleet car (delivery van: 1.454 axle + 0.336 radius) and of the GT reaches 1.79 m and 1.55 m, so a centred car never rests on one. Bumpers overhang them.
- **`proposed-collisions.json`.** `solid` is empty on purpose. The two stops are listed under `low_wheel_stops` for reference. A full-height PG01 box would stop a car whose bumper overhangs a 0.10 m stop. The parked car in the same bay would also overlap it. Leave them out of the obstacle table unless contact gains a height test. The islands are lawn behind the normal 0.14 m kerb, which is never an obstacle.
- **Preview.** `--preview` against the apron alone gives 2 batches and 94 triangles (74 paint, 20 stops), with paint 9 mm above each supporting triangle.

## 58 · What the tests check

`test_court.py`, 24 tests

- When `fleet.json` is present, the survey skips only configured court cars whose complete boxes match the added rows in `fleet-collisions.json` and exactly one PG01 row at float32 precision. The exit check fills every other bay with the largest Fleet envelope. The installed cars remain solid in the game.
- `court.json` and `proposed-collisions.json` are current and deterministic. The sources are credited and reduced, with no user, changeset, address or name fields.
- The apron is one valid polygon inside the mapped outline, off the mapped grass (within the 5 mm grid). Both trunks keep 1.0 m of lawn. The housing stays on its verge, more than 5 m from any bay, stop or parked car.
- No bay, stop or parked car lies in the keep-clear area. The GT drives the whole mapped aisle with every bay occupied and passes no island or housing. The drive below the boom is asphalt. The gate zone covers both 1.37 m pavement strips.
- Every Fleet body fits every bay. Bays and stops lie 0.20 m inside the apron and do not overlap. Parked cars stay apart. Each bay has a GT exit with at least 0.30 m clearance, and every 90° bay has 6.0 m in front.
- Wheel stops sit inside their bay and clear every tyre. `solid` stays empty. Paint stays on the apron, off islands and at least 0.10 m from every parked car.
- The mapped sidewalk is more than 5 m away, and the drive's pavement strips are untouched. Every walker route clears bays and stops by 0.67 m. No door or glazing below 1 m within 6 m. Bays are more than 3 m from building walls. Lamps, fixtures and all PG01 boxes keep their clearance from bays, stops and GT exits. There are no `Details`, `Tactile`, `Fixtures` or `DomovyEdge` vertices on a bay or stop.
- The pack requires a minimum of 99.9% asphalt coverage under the paint. The installed pack covers 100%. The gate check also looks for gaps or overlaps in the actual ground triangles. The street generator shares two extra boundary vertices with both pavements to prevent independent rounding where the grass meets the drive.

## Playing and testing

[The driving check](../../../Checks/SideStreets/SouthCourt.cs) crosses the gate in both directions. The GT reverses into SC03 (perpendicular) or SC07 (parallel), stops within the bay, then the driver walks several metres and re-enters. All four wheels stay on paving. The two hatchbacks in SC01 and SC02 clear the wheel stops and SC05 stays empty along the north side. The [guide generator](drive_plan.py) uses the test coordinates and the same projected map sources for its two diagrams.

The planner uses straight lines and circular arcs at walking pace. The separate .NET tests use the baked slope, ground contacts and parked vehicles. The surface material, real parking arrangement, line style and wheel stops are estimates. Check visibility and controls in a native player before drawing playability conclusions. The pictures are offscreen Vulkan renders with the game’s geometry and shaders.

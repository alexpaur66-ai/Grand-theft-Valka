# Parked cars in Smíchov

The district has 79 stationary cars. Four hatchbacks stand along the left kerb on [Na Konvářce](../MotorPool/HillParking/README.md). Six use the [south court behind Ženské domovy](../Smichov/SouthCourt/README.md). Drive west from Anděl and turn onto Radlická to pass the estates, saloon and red hatch near the 300 m mark. Křížová has another pair on the opposite side near 1.46 km. On Pod Děvínem, look for the silver hatch on the grade around 2.54 km. Seven more stand along the kerbs of Pod Závěrkou.

| Body | Count | Details |
| --- | ---: | --- |
| Hatchback | 38 | Short wheelbase, steep rear glass, roof lip, some two-tone roofs |
| Saloon | 16 | Longer bonnet and boot, raked rear glass, lower roof |
| Estate | 11 | Longer load area, third side window, roof rails |
| Crossover | 11 | Raised sills, flared arches, larger wheels |
| Delivery van | 5 | High roof, solid cargo sides, fictional Prague bakery and flower shop lettering |

These are original models. The parked cars do not move or respond to input. The fleet has no engine or door sounds. The parked vehicles, businesses and registration marks are illustrative. Street width, parking permission, the placement of each car and the smoothed slopes are estimates.

## Survey rows

[survey_rows.py](survey_rows.py) lists nine candidate cars, with provenance on every row. Seven fit and are added after the Na Konvářce picks in `fleet-collisions.json` and `Parked.bytes`. In `Ground.bytes` they are the last seven obstacle rows, after the hill planting, so every earlier pinned prefix in `check_route_heights.py` is unchanged. All seven stand on Pod Závěrkou. Their positions were read from the IPR Praha 2025 leaf-off aerials (Datový podklad © IPR Praha, CC BY), converted from the 60 m frame centred on the address point, so each is good to about 3 m along the street. `parking.py` snaps them to the kerb on the same side of the mapped street and drops any that fail the usual checks. Four candidate Křížová cars were placed by design and then removed: two fit the kerb, but they stand in the lane of the Křížová passing traffic, whose baked route runs between the older fleet cars, so the Traffic check refused them. The body style of every car is a design choice, and the real cars' make, colour and size are not used. Two rows did not fit, because the kerb was too busy, access was blocked or the verge was too close to the drive line. `survey_bays.dropped` lists them with the reason.

## Rebuild and verify

Use Python 3 with NumPy, Shapely and Pillow. The checked environment used NumPy 2.3.5, Shapely 2.2.0 and Pillow 13.0.0. Start from the checked-in street data and the existing fixture, foliage and distant-building collision files. From the repository root run

```sh
python3 unity/Tools/MotorPool/HillParking/hill_parking.py --check
python3 unity/Tools/Fleet/build.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Fleet/check.py
dotnet run -c Release --project unity/Tools/MotorPool/HillParking/Check
dotnet run --project unity/Checks/Packs -c Release
dotnet run --project unity/Checks/Route -c Release
dotnet run --project unity/Checks/Tram -c Release
dotnet run --project unity/Checks/Crowd -c Release
```

Run `parking.py` on its own to print candidate decisions and each accepted location without rewriting resources. When changing placement, regenerate the street before checking pedestrian and tram routes. The .NET route check covers driving both directions with steering and keyboard controls. Render from eye level on a slope as well as from the chase camera to catch wheel, window and shadow problems.

## Geometry and collision

- [The six south court placements](../Smichov/SouthCourt/fleet.json) use bay IDs and the same five body types. The original 62 vehicle poses are seeded first. The adapter checks asphalt, clear aisles, tyre seats and clearance to existing obstacles before adding a separate mesh section.
- The [Na Konvářce picks](../MotorPool/HillParking/picks.csv) follow the court serials. Their kerb-side contact shadows taper on the left, and all four face uphill. The [rebuild notes](../MotorPool/HillParking/HOOKS.md) explain the collision ordering and replay.
- `parking.py` finds the curb in the district asphalt polygons. It checks each oriented footprint against buildings, entrance paths, trees, furniture, track lines, pedestrian routes, intersections, other vehicles and the driving route. It samples the same triangulation as `street.py` for slope and wheel travel. The sidecar uses metres and degrees in rows of `[x, z, halfWidth, halfLength, yawDegrees]` with +Z north, clockwise positive.
- `coach.py` lofts each body around its wheel arches, shapes the windscreen and side apertures, and places seats behind tinted glass. It fits each loaded tyre to the pavement and drapes the existing GT contact texture beneath the axle positions. `livery.py` draws the wheels, lenses, grilles, lettering and fleet numbers in one 2048² sRGB atlas. The signs and plates use the bundled [Barlow Condensed](../../Notices/barlow-OFL.txt) font.
- Load `Fleet/Parked` at the world origin. The PD01 pack groups 416,398 vertices and 531,246 triangles into 17 sections, each with paint, inserts, trim, glass and contact batches. Textures are `Fleet/Coachwork` and `Car/Contact`. There is no per-frame vehicle code for the parked cars.
- `check.py` verifies the installed PG01 asphalt and collision rows, tests the exported body vertices against their boxes and measures all 316 tyre contacts against the triangles. Minimum separation from a collision box to the GT reference line is 1.305 m and to a mapped tram centreline is 2.35 m. Those distances are measured to lines, with the player and tram widths still to account for.

The hatchback from the 2,334 m bay now sits at 2,045 m, just before the turn onto Na Konvářce. A downhill driver could previously catch its front corner while only 37 cm off the reference line. Three hatchbacks on Pod Děvínem sit 5.5 cm closer to the curb, with their full collision envelopes still on asphalt. All 62 vehicles keep their original models, dimensions and order.

## Map attribution

The [street network](../Smichov/data/ROADS.md), [surroundings](../Smichov/data/SURROUNDINGS.md) and [derived parking coordinates](../Smichov/data/fleet-collisions.json) come from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)** via [Protomaps](https://protomaps.com/), under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and access to the data with public builds. See the [elevation notes](../Smichov/data/ELEVATION.md) for terrain sources and accuracy.

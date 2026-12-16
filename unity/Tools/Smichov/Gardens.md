# Pod Děvínem garden fronts

At start 5, look for low stepped flower beds by the garages and green iron railings across the road. Start 6 faces a short timber fence with a mailbox and a bed that turns into the garden. The uphill slope is most visible in the individual steps between capped stone piers.

## Source and limits

The [building and land cover data](data/SURROUNDINGS.md), [roads](data/ROADS.md) and [drive corridor](data/SOURCES.md) are derived from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, including data via [Protomaps](https://protomaps.com/). Keep that attribution and access to the spatial data, including [garden-collisions.json](data/garden-collisions.json), under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The ground follows the [elevation model](data/ELEVATION.md).

All garden boundaries, construction, planting and fixtures are inferred artwork. They convey residential scale without claiming measured property lines or reproducing individual addresses. The mailbox plates have no numbers or names.

## Construction

- [gardens.py](gardens.py) follows short street edges on the residential climb. It keeps garden geometry on grass, away from sidewalks, access paths, gravel, driveways and the terminal three-point turn. It also checks the [house generator](Houses.md) for door and garage approaches. It reads fixture, foliage, parked vehicle and surrounding building collision layers before placing anything.
- The bake samples the same triangulated grass mesh as the driving model. Individual fence panels step with the slope. A cast coping covers each stone base, with iron railings, timber boards or more open horizontal bars above. Short planting beds follow some garage walls or turn back into the garden at a gate.
- The checked layout has 104 fence runs, 48 beds and 36 mailboxes. The 152 oriented rectangles in the collision layer use the same east X, north Z, half-width, half-length and yaw in degrees as the other district objects. Their nearest edge is 4.75 m from the route line. Openings are clear between runs.
- `Assets/PragueDrive/Resources/Smichov/Gardens.bytes` contains 92,786 triangles in 10 geographical batches. The geometry reuses the opaque, repeating `Smichov/FacadeLime` material. No extra texture or runtime component is required.

## Regeneration

Use the [Smíchov build dependencies](README.md) for terrain and lighting. Once the latest house, foliage, fixture, surrounding building and parked vehicle data are in place, run from the repository root.

```sh
python3 unity/Tools/Smichov/gardens.py
python3 unity/Tools/Smichov/gardens.py --check
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/gardens.py --check-ground
python3 unity/Tools/Smichov/lightmap.py
```

`--check` builds in a temporary folder and compares the mesh and collision data byte for byte. The producer verifies that the geometry fits the obstacle footprints. After rebuilding the street, `--check-ground` checks every garden obstacle against `Ground.bytes` and the sampled grass elevations against the installed surface with a 1 mm tolerance. The final command adds contact shading beneath the fence lines in the street mask. Repeat the route and crowd checks after any changes to the collision layout.

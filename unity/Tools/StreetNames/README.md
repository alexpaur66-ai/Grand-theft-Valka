# Side street names

**Street names and geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).** The index is derived from `unity/Tools/Smichov/data/roads.json`. See [ROADS.md](../Smichov/data/ROADS.md) for that extract's provenance. Keep this credit wherever names from the index are shown or redistributed.

`build.py` turns the road extract into `unity/Assets/PragueDrive/Resources/Names/Streets.txt` (about 12 KB, UTF-8 without a byte order mark). It uses the Python standard library only and makes no network calls. `StreetNames.cs` in `unity/Assets/PragueDrive/StreetNames/` loads the text and returns the street at a project position and heading. It has no Unity dependency.

```sh
python3 unity/Tools/StreetNames/build.py           # rewrite Streets.txt
python3 unity/Tools/StreetNames/build.py --check   # fail if Streets.txt is stale
python3 -m unittest discover -s unity/Tools/StreetNames -p 'test_*.py'
dotnet run -c Release --project unity/Checks/StreetNames
```

## What is included

- Roads: every non-tunnel `major_road` and `minor_road` feature, and `other` features with `living_street` detail. Access tags are ignored. A private street still has its name.
- Named pedestrian streets and squares (`path` with `pedestrian` detail). The free drive starts on the pedestrian part of Plzeňská. These get a 4 m score penalty so that a road wins when it is nearby.
- Unnamed roads, such as service roads and the Mrázovka ramps. These block a nearby name. When an unnamed road is the best match, the result is unknown.
- Excluded: every `tunnel` feature (Mrázovka tunnel, Metro B), sidewalks, footways, crossings, steps, cycleways, tram and rail, and busways. Bridges are kept.

Lines are simplified with Douglas–Peucker at 0.25 m and stored as whole decimetres relative to the extract origin (14.403841° E, 50.072006° N). The coordinates are the project's X (east) and Z (north) in metres, as in `Route.csv`.

## Lookup

`Find(x, z, yaw, current)` takes yaw in degrees, with 0 = north (+Z) and 90 = east (+X), as Unity's `transform.eulerAngles.y`. Each centreline segment within reach (14 m) scores its distance plus 6 m × |sin| of the angle between heading and segment. Pedestrian streets add 4 m, unnamed roads 1.5 m, and the currently shown name subtracts 2 m. The best score wins. Segments are undirected, so both travel directions give the same name. Pass NaN yaw to rank by distance only. A uniform 16 m grid makes each lookup allocation-free. `FindExhaustive` gives the same answer by brute force for tests.

The index is horizontal only. Under a bridge the heading decides between the two levels. Names at a junction where a street changes name in a straight line are ambiguous within a couple of metres.

## Checks

The .NET check compares the grid with brute force at 40,000 random positions and headings. It compares the index with the raw unsimplified extract at 3,000 samples near roads, skipping ties within 1 m and positions within 0.5 m of the reach limit. It also drives `Route.csv` both ways with lateral wander and heading wobble and expects exactly Plzeňská, Radlická, Křížová, Na Konvářce and Pod Děvínem in order. It tests heading at every named junction over 50°, close parallel streets 5–25 m apart, unnamed roads, tunnel-only positions, the reach limit, zero allocation and malformed tables.

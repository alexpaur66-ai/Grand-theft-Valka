# Na Knížecí and the south bend of Na Konvářce

[Compare seven street views](../../../../docs/unity/Smichov-extensions.jpg). Two places that looked like open grass were outside the original road strip. At Na Knížecí, three elevated platform roofs had also become full-height buildings. The [extended map extract](../data/ROADS.md) now connects the terminal streets, platforms and metro approaches. On Na Konvářce the asphalt continues to the terrain seam at Z −2160. The game still recovers the GT at the original boundary.

## What comes from the map

- The street, service and path lines, tram alignment, stop points and six overhead footprints come from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via the archived Protomaps extract, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [terminal.py](../data/terminal.py) checks the source, reuses the original cut points and writes [terminal.json](../data/terminal.json). See [islands.py](islands.py) for the later [tram evidence](../../OverheadEvidence/README.md). Road access in the game differs from real traffic rules.
- The roofs covering the bus platforms are vector features 35185151926195–197. Their footprints, elevated layer, stop points and paths support an open structure. Sixteen former building-wall segments are gone. The three metro stairheads use the other three overhead footprints. The E3 edge is tucked in by 48 cm to clear a post. The exit labels, railings, pavement widths, steps, posters, timetables, lamps and shelter finishes are interpretations. The metro has no underground level.
- The two parked low-floor buses are original models. Their doors face the islands. Each sits on a fitted plane through the four tyre contacts. Neither carries passengers in gameplay. [Twenty-three people](../../Crowd/README.md) wait, walk and talk at the station. The [passing cars](../../Traffic/README.md) use the perimeter and south bend.
- [The grade](../konvarce_grade.py) follows a mapped centreline and an estimated vertical curve, blended into [the existing terrain](../data/ELEVATION.md). The junction plaque, six lamps, gardens, stepping stones and species on the slopes are illustrative. Planting beyond the boundary continues the silhouette. It adds no drivable terrain.

## How to check a change

Use the [district dependencies and rebuild order](../README.md) from the repository root. Start with an installed ground and street. A change to paving goes into the first street bake. Rebuild the station against that ground. Run the street bake again after any change to the obstacle rows, then update the dependent assets and verify the ground digests after inspecting the changes.

```sh
python3 unity/Tools/Smichov/Terminal/build.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/Terminal/build.py --check
python3 unity/Tools/Smichov/check_konvarce_grade.py
python3 unity/Tools/Smichov/check_route_heights.py
dotnet run -c Release --project unity/Checks/SideStreets
dotnet run -c Release --project unity/Checks/SideStreets -- --wet
dotnet run -c Release --project unity/Checks/Traffic
dotnet run -c Release --project unity/Checks/Crowd
```

The initial station pack has 37 batches and 87,073 triangles. The check compares the uncompressed PD01 payload, the collision table and each of the 144 obstacles against the installed PG01. The [driving and walking checks](../../Checks/SideStreets/README.md) use the actual GT controller and wheel surfaces. The pictures use the game's geometry and HLSL in an external Vulkan renderer, with fixed lighting and matched poses. Vehicle motion, cockpit, HUD, player frame rate and Unity post-processing require a separate player check.

# Na Knížecí and the south bend of Na Konvářce

[Compare seven street views](../../../../docs/unity/Smichov-extensions.jpg). Two places that looked like open grass were outside the original road strip. At Na Knížecí, three elevated platform roofs had also become full-height buildings. The [extended map extract](../data/ROADS.md) now connects the terminal streets, platforms and metro approaches. On Na Konvářce the asphalt continues to the terrain seam at Z −2160. The game still recovers the GT at the original boundary.

## What comes from the map

The [historical photo comparison](CANOPY-TRIAL.md) explains the flat roofs, red supports and seven glass windbreaks. Inspect the [islands by day](../../../../docs/unity/Na-Knizeci-canopies.jpg) and [at blue hour](../../../../docs/unity/Na-Knizeci-night.jpg).

- The street, service and path lines, tram alignment, stop points and six overhead footprints come from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via the archived Protomaps extract, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [terminal.py](../data/terminal.py) checks the source, reuses the original cut points and writes [terminal.json](../data/terminal.json). See [islands.py](islands.py) for the later [tram evidence](../../OverheadEvidence/README.md). Road access in the game differs from real traffic rules.
- The roofs covering the bus platforms are vector features 35185151926195–197. Their footprints, elevated layer, stop points and paths support an open structure. Sixteen former building-wall segments are gone. The three metro stairheads use the other three overhead footprints. The E3 edge is tucked in by 48 cm to clear a post. The exit labels, railings, pavement widths, steps, posters, timetables, lamps and shelter finishes are interpretations. The metro has no underground level.
- The two parked low-floor buses are original models. Their doors face the islands. Each sits on a fitted plane through the four tyre contacts. Neither carries passengers in gameplay. [Twenty-three people](../../Crowd/README.md) wait, walk and talk at the station. The [passing cars](../../Traffic/README.md) use the perimeter and south bend.
- [The grade](../konvarce_grade.py) follows a mapped centreline and an estimated vertical curve, blended into [the existing terrain](../data/ELEVATION.md). The junction plaque, six lamps, gardens, stepping stones and species on the slopes are illustrative. Planting beyond the boundary continues the silhouette. It adds no drivable terrain.

## North island bench

On the north island, look for the seated passenger checking a wristwatch. [A canvas holdall](../../../../docs/unity/Na-Knizeci-bench.jpg) rests on the slats on the passenger's right. It is an original prop attached to the bench. It remains if the passenger is outside the crowd draw distance or the seat is temporarily hidden from the simulation after recovery.

The bag adds 276 triangles to the existing opaque canopy batch. The base sinks 2 mm into the wood. About 84% of its area rests on three slats. The bag clears the armrest by 24 mm and sits inside the bench's original collision box. Run `python3 unity/Tools/Crowd/routes.py --check` from the project root to verify the packed clearance, contact and resident placements. The comparison uses the game's assets and shaders in an offline Vulkan render.

## Radlická approach and waiting areas

[Compare the Radlická pavement](../../../../docs/unity/Radlicka-approach.jpg) or [the lights at blue hour](../../../../docs/unity/Na-Knizeci-lights.jpg). The customer at the small angled cabinet leans in and taps the screen. The cabinets and drinks are scenery. In the east courtyard one lamp now catches the corner of the long wall. At the station seven of the overhead strips cast light on the waiting bays. They join the existing lamp selection with eight active slots. Three trees fill out the grass wedge on the terminal approach. Their positions are illustrative.

[radlicka.py](radlicka.py) uses these points from the same [Protomaps extract](../data/SURROUNDINGS.md), © OpenStreetMap contributors, ODbL 1.0, 7 October 2026. To reproduce them read the `pois` layer of zoom 15 tile 17694/11103, extent 4096 with Y down. Pass the global pixel coordinates (tile index × 4096 plus local coordinate) to `extract_surroundings.project`. The last point also occurs in the adjacent tile. Use it once.

| Kind | Feature | Tile X, Y | District X, Z (m) |
|---|---|---|---|
| Parcel locker | 17604257958785 | 3732, 1449 | −124.655, −362.266 |
| Parcel locker | 17604257958786 | 3701, 1496 | −130.608, −371.266 |
| Parcel locker | 17604257958787 | 3708, 1469 | −129.264, −366.096 |
| Vending machine | 17606180578329 | 3705, 1511 | −129.840, −374.138 |
| Street lamp | 17605359173687 | 4092, 1354 | −55.525, −344.075 |

The positions follow the source to tile precision. [The pavement](../surfaces.py) fills about 63 m² between the walk (35184513782120) and lawn (35184690991909). The exact edge, finish, cabinet sizes and bearings are estimates. The [art](parcel_art.py) uses original door layouts and abstract labels. The generator verifies each machine's footprint and a clear 1 m wide standing area in front.

## How to check a change

Use the [district dependencies and rebuild order](../README.md) from the repository root. Start with an installed ground and street. A change to paving goes into the first street bake. Rebuild the station against that ground. Run the street bake again after any change to the obstacle rows, then update the dependent assets and verify the ground digests after inspecting the changes.

```sh
python3 unity/Tools/Smichov/Terminal/build.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/lightmap.py
python3 unity/Tools/Smichov/SouthGardens/evidence.py
python3 unity/Tools/Smichov/Terminal/build.py --check
python3 unity/Tools/Smichov/Terminal/check_canopy_trial.py
python3 unity/Tools/Smichov/check_konvarce_grade.py
python3 unity/Tools/Smichov/check_route_heights.py
dotnet run -c Release --project unity/Checks/SideStreets
dotnet run -c Release --project unity/Checks/SideStreets -- --wet
dotnet run -c Release --project unity/Checks/Traffic
dotnet run -c Release --project unity/Checks/Crowd
```

[Two garden trees](../../../../docs/unity/Na-Konvarce-bank.jpg) stand on the residential slope below the eastern footway of Na Konvářce. The linden at (31.63, −2064.27) and black locust at (52.61, −2106.98) rise above the low roofs when viewed from the lane. The [survey extract](../SouthGardens/osm-extract.json) records the houses, footway and land use. Species and positions are estimates. The trunks use the standard ground and camera contacts. The crowns remain soft.

The street mask includes the trunk footprints. After a bake, refresh the garden evidence against the installed pack. The E3 gate limits a nearby hedge at station 76 m to a width of about 0.63 m. That hedge already stood 1.21 m above the grass before the two trees were added.

The station pack has 40 batches and 94,627 triangles. The check compares the uncompressed PD01 payload, the collision table and each of the 154 obstacles against the installed PG01. The [driving and walking checks](../../../Checks/SideStreets/README.md) use the actual GT controller and wheel surfaces. The pictures use the game's geometry and HLSL in an external Vulkan renderer, with fixed lighting and matched poses. Vehicle motion, cockpit, HUD, player frame rate and Unity post-processing require a separate player check.

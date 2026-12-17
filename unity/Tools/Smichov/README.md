# Building the streets

The local game reads finished assets. Use these tools only to update the district. Work from the repository root in a separate checkout. The data are in metres from Anděl, +X east, +Z north and +Y up. All source geometry and its derivatives retain the [OpenStreetMap credit and database terms](data/SOURCES.md). See [elevation](data/ELEVATION.md), [roads](data/ROADS.md) and [buildings](data/SURROUNDINGS.md) for sources and limitations.

## Shared data

- [surfaces.py](surfaces.py) combines carriageway buffers, welded rail paths, aprons and building entrances. [geometry.py](geometry.py) samples the hill and writes the compressed PD01 mesh format.
- [Side-street grades](Grading.md) are fitted offline against the wheel-contact mesh. Refit only when the underlying horizontal geometry or elevation inputs change.
- [street.py](street.py) cuts the same paved areas into triangles for the 3D street and the tyre model. Ground.bytes is gzip-compressed PG01 with groups of triangles followed by oriented collision rectangles. Boxes contain X, Z, half width, half length and clockwise yaw in degrees. Curbs have a 14 cm rise and no blocking walls.
- [Rail and paint strips](markings-design.md) and [drains, manhole covers, sealed cracks and fallen leaves](details.py) clip to the ground triangles. The latter are decorative, placed within 47 m of the route and kept clear of rails and markings. They have no effect on grip or height.
- [Tactile paving at Anděl](Tactile.md) follows the mapped A and B platform edges. Refit its two render-only strips after changing the ground, obstacles or tram line.
- [lightmap.py](lightmap.py) bakes sky visibility, wear and moisture. [atlas.py](atlas.py) makes the dashboard map. Refresh the [reflection maps](../Editor/Reflections.md) separately after substantial skyline changes.
- [Garden walls and fences](Gardens.md) use their own contact rectangles. Regenerate them after changing roads, walks, vegetation or parking, then update the ground and street mask.
- [Na Knížecí and the south bend of Na Konvářce](Terminal/README.md) extend the original corridor. Build the station and hillside against the paved surface, then pack their obstacles into the ground.

## Rebuild affected assets

Use Node 24 with the root lockfile and a Python 3.12 environment. Tested library versions follow. The [sign generator](fixtures-design.md) also uses DejaVu Sans Condensed Bold. If needed, give it the font path with `--font`.

```sh
npm ci
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0 scipy==1.17.0 fonttools==4.61.1
python3 unity/Tools/Smichov/survey.py --require-data
python3 unity/Tools/Smichov/check_survey.py
```

Review the [92.3 m elevation fit and its source credits](data/ELEVATION.md) before making any changes to the hill. After a height-only edit, check the installed pedestrian paths before regenerating them. Rebuild the tram track and reflection probes as well.

Start with the checked-in extracts and generated resources. Rebuild the smallest affected set. A change to doors, heights or roads can affect vegetation, signs and parked cars. A collision-file change requires another street bake. The surface details, map, contacts, tram and walking paths depend on that result.

```sh
python3 unity/Tools/Smichov/route_heights.py --check
node unity/Tools/Smichov/road-textures.mjs
python3 unity/Tools/Smichov/buildings.py
python3 unity/Tools/Architecture/distance_art.py
python3 unity/Tools/Smichov/foliage.py
python3 unity/Tools/Smichov/fixtures.py
python3 unity/Tools/Smichov/SouthCourt/court.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Architecture/distance.py --linked
python3 unity/Tools/Fleet/build.py
python3 unity/Tools/Smichov/gardens.py
python3 unity/Tools/Smichov/Terminal/build.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/banks.py
python3 unity/Tools/Smichov/details.py
python3 unity/Tools/Smichov/Domovy/domovy.py
python3 unity/Tools/Smichov/DomovyStudy/study.py
python3 unity/Tools/Smichov/DomovyEdge/edge.py
python3 unity/Tools/Smichov/DomovyLife/domovy_life.py
python3 unity/Tools/Smichov/SouthGardens/build.py
python3 unity/Tools/Smichov/SouthGardens/evidence.py
python3 unity/Tools/Smichov/Konvarce/layer.py
python3 unity/Tools/Smichov/street.py
python3 unity/Tools/Smichov/DomovyLife/domovy_life.py
python3 unity/Tools/Smichov/SouthCourt/court.py --pack
python3 unity/Tools/Smichov/SouthCourt/drive_plan.py
python3 unity/Tools/Smichov/tactile.py
python3 unity/Tools/Smichov/lightmap.py
python3 unity/Tools/Smichov/atlas.py
python3 unity/Tools/StreetNames/build.py
python3 unity/Tools/Crowd/routes.py
python3 unity/Tools/Traffic/bake.py
python3 unity/Tools/MotorPool/check.py
python3 unity/Tools/metadata.py --write
```

See [houses](Houses.md), [architecture](../Architecture/README.md), [trees](foliage-design.md), [rail and road banks](Banks.md), [fixtures](fixtures-design.md), [fleet](../Fleet/README.md), [tram](../Tram/README.md) and [crowd](../Crowd/README.md) for subsystem checks. Treat generated data drift as a change to investigate. Include the affected source files, generated data and matching metadata in the same review.

```sh
python3 unity/Tools/Smichov/check_route_heights.py
python3 unity/Tools/Smichov/check_konvarce_grade.py
python3 unity/Tools/Smichov/check_ground_seams.py
python3 unity/Tools/Smichov/Terminal/build.py --check
python3 -I unity/Tools/Editor/probe_positions.py
python3 unity/Tools/Smichov/grading.py --check
python3 unity/Tools/Smichov/buildings.py --check
python3 unity/Tools/Smichov/Domovy/domovy.py --check
python3 unity/Tools/Smichov/Domovy/visibility.py --check
python3 -m unittest discover -s unity/Tools/Smichov/Domovy
python3 unity/Tools/Smichov/DomovyStudy/study.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DomovyStudy
python3 unity/Tools/Smichov/DomovyEdge/edge.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DomovyEdge
python3 unity/Tools/Smichov/DomovyLife/domovy_life.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DomovyLife
python3 unity/Tools/Smichov/check_garden_frontages.py
python3 unity/Tools/Smichov/SouthGardens/build.py --check
python3 -m unittest discover -s unity/Tools/Smichov/SouthGardens
python3 unity/Tools/Smichov/Konvarce/frontage.py --check
python3 unity/Tools/Smichov/Konvarce/layer.py --check --report
python3 -m unittest discover -s unity/Tools/Smichov/Konvarce
python3 unity/Tools/Architecture/distance.py --check --linked
python3 unity/Tools/Smichov/foliage.py --check-ground
python3 unity/Tools/Smichov/gardens.py --check-ground
python3 unity/Tools/Fleet/check.py
python3 unity/Tools/Smichov/SouthCourt/court.py --check
python3 -m unittest discover -s unity/Tools/Smichov/SouthCourt
python3 unity/Tools/Smichov/banks.py --check
python3 unity/Tools/Smichov/details.py --check
python3 unity/Tools/Smichov/tactile.py --check
python3 unity/Tools/Smichov/check_tactile.py
python3 unity/Tools/metadata.py
```

Complete the [standalone C# checks and first drive](../../README.md). Specific failures to look for include invisible walls, fresh grates floating over the road, conflicting car and sidewalk positions, tram obstructions and loose items at the hill’s sharp bends.

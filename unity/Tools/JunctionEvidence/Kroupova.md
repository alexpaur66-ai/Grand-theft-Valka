# Kroupova and Pod Děvínem

**Keep the current game line until the turn can be checked against dated aerial imagery or a survey.** The 15.04 m shift measures one map node. Moving the route alone would send the line over the game's curb, across the sidewalk and onto grass.

![Plan of the game road and van lane with the December OSM centreline overlaid](Kroupova.svg)

## What moved

The [game route](../Smichov/data/SOURCES.md) uses the 14 October 2026 street extract. The [road lines](../Smichov/data/ROADS.md) use the 7 October Protomaps snapshot. Both derive from OSM. All 183 horizontal stations agree across the source, radar and runtime CSVs.

In the [16 December snapshot](README.md), the three moved nodes have timestamps of 4 November. Junction 26782535 moved 12.20 m west and 8.80 m north, from (−221.573, −1876.339) to (−233.775, −1867.540) in game X,Z metres. The new point lies 8.82 m from the old Pod Děvínem line but just **0.06 m from the Kroupova line**, 2.86 m inside the existing asphalt.

Way 591282879 reaches the new position through its shared node. Way 27112775 adds node 14349476077 immediately past the turn in game order. All five original route nodes in this comparison remain. On Kroupova, way 1475113266 now ends at 297479315 beyond the frame. The white cross marks its former endpoint 638320438.

## Effect on the drive

We hold nodes 26782506 and 1997005010 fixed at game coordinates. These anchors differ from the December positions by less than 6 cm. Between them, the first right turn changes from 34.05° to 92.54° and the line grows by 6.51 m. These are changes in segment heading and length. A driver's steering and path can vary.

The game line stays at least 3.07 m inside the asphalt. The December line leaves it 2.87 m after the junction and returns 10.07 m after it. Lengths in the plan are rounded separately. Van separation measures the minimum between two centrelines. It excludes vehicle widths and timing.

The [2016 bus shape](../Smichov/data/SOURCES.md) continues along Kroupova. The [terrain profile](../TerrainEvidence/README.md) samples heights along the game line. Neither establishes the curb position. Any later realignment needs new station distances, terrain samples, ground and street surfaces, wayfinding and van clearance checks. The game traverses way 27112775 against its one-way tag. This comparison is for game design only.

## Reproduce offline

Run from the repository root using Python 3.10+ and the standard library. The checker compares rendered and tyre-contact XYZ triangles, then clips both lines to the surface triangles in plan view. The tests also verify the saved SVG. The last command prints a fresh SVG to standard output.

```sh
python3 -I unity/Tools/JunctionEvidence/check_kroupova.py
python3 -I unity/Tools/JunctionEvidence/test_kroupova.py
python3 -I unity/Tools/JunctionEvidence/kroupova_plan.py
```

Map and derived measurements © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the credit, licence and accessible source data with copies. See the [terrain credits](../Smichov/data/ELEVATION.md) for the separate height fit.

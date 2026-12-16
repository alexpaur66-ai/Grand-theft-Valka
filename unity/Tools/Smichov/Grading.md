# Side-street grading

The driving model samples a single triangle mesh for the district. Its protected route follows [the fitted DMR 5G hill](data/ELEVATION.md), including the entire 3.1 m strip on either side. Away from it, the original blends between stacked hairpins and level building pads could tip a whole street sideways. At one asphalt contact on Pod Závěrkou the height difference across a passing car exceeded 1.6 m.

[The correction](data/road-grade.csv) is an estimated grading layer for the game. It uses [terrain adapted from ČÚZK, 2026 under CC BY 4.0, with surrounding SRTM heights](data/ELEVATION.md), the [road and tram lines](data/ROADS.md), [building outlines](data/SURROUNDINGS.md) and the same triangulation used for tyre contact. The derived geographic data retain the [OpenStreetMap attribution and ODbL 1.0 terms](data/SOURCES.md). These sources lack street-level crossfall measurements. The model has a single height at each horizontal position and cannot represent independent bridge decks and tunnels.

## Check the correction at Pod Závěrkou

[Two views of the same GT position](../../../docs/unity/Pod-Zaverkou.png) show a drop of 4.7 cm between tyres where it used to be 1.86 m. The comparison holds X, Z and heading constant. It uses an offline Vulkan adapter, the game shaders and the chase camera before the garage and terrain updates. The numbers describe the simulated road. We have no survey of the real road at that point.

## Method

1. [grading.py](grading.py) reads the baked Ground.bytes triangle layout, then recalculates the hill from the original sources. Saved triangle heights and parked-car boxes do not enter the solve.
2. It places the GT's four contact points every 50 cm or less along above-ground roads. Tram lines can flag steep areas too. It uses four paved contacts for each road observation and handles the 14 cm curb separately.
3. A sparse least-squares fit shapes a common surface across the junctions. It considers wheel bank, longitudinal grade, diagonal twist, triangle slopes, the relief beneath each building and the change from the old hill. Four refinement passes penalize remaining steep areas. Curvature and magnitude penalties limit the spread of each edit.
4. Every triangle touching the 3.1 m route buffer keeps its original vertex heights. Corrections have compact support on a 3 m control grid near steep streets. The CSV stores nonzero spline coefficients in signed tenths of a millimetre. They represent control weights, so do not add them directly to vertex heights.
5. [road_grade.py](road_grade.py) evaluates the quadratic B-spline when generating meshes. The continuous first derivative applies to the correction. The original hill remains bilinear and the baked game mesh is piecewise planar. The game has no spline solver or additional runtime terrain lookup.

## Rebuild

Work from the root with the [district dependencies](README.md#rebuild-affected-assets) and the checked-in Ground.bytes. Keep the current CSV when rebuilding unrelated art. If the road polygons, footprints or triangle layout changed, first run street.py to refresh the horizontal triangulation with the existing correction. Refit only after changes to that layout or the elevation inputs.

```sh
python3 unity/Tools/Smichov/grading.py --write
```

Then [rebuild the affected geometry](README.md#rebuild-affected-assets), including the second street bake after parking and garden collisions. To refresh just the tram height profile without rebuilding coach art, use the existing timetable generator.

```sh
(cd unity/Tools/Tram && python3 -c "from bake import timetable; timetable()")
python3 unity/Tools/Smichov/grading.py --check-fit
```

The full check also regenerates and compares the CSV. Use `--check` for the faster baked-height and wheel-contact checks. Check the road centre and both offset strips, up to 1.45 m from the centre or less on narrow roads. A tyre that straddles a curb is counted separately. The checks allow peak paved bank of 13%, longitudinal grade of 18% and diagonal twist of 3 cm per wheel. The largest ground height difference around a mapped foundation must stay below 6 m. These are regression thresholds for this map. Drive the roads as well to check handling and camera movement. Run the Traffic suite against the six moving vehicles to check their tighter travel limits and clearance. Refresh [reflections](../Editor/Reflections.md) after the surrounding buildings and vehicles are final.

## Review locations

Use [district coordinates](README.md), with X east and Z north. A road feature may be only one section of a named street.

| Area | X, Z in metres | Review |
| --- | --- | --- |
| Pod Závěrkou | −43, −1813 | Crossfall, steering uphill, parked-car attitude |
| Kesnerka and Franty Kocourka | 13, −1579 | Clearing the hill and houses on its sides |
| U Dívčích hradů | −348, −1910 | Curved street and narrow paths |
| Křížová access roads | 123, −1977 | Longitudinal slope and wheels crossing a curb |

The correction trades abrupt crossfalls for cuttings and banks on some unpaved hills. Inspect uphill foundations, garage entrances and adjacent footpaths as well as the drive. Vehicle access remains constrained by the positions of buildings, trees, street furniture, parked cars and other traffic.

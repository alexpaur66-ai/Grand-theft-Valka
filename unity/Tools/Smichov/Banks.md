# Křížová and Pod Děvínem banks

Load `Smichov/Bank` once at the district origin alongside `Smichov/Foliage`.
The two cutout meshes reuse `Smichov/LeafCanopy`. They add no colliders,
lights or textures. The plants are soft cover and vehicles can pass through them.

| Route view | Evidence and interpretation |
| --- | --- |
| 2.06 km, uphill toward the Na Konvářce crossing | The [road lines](data/ROADS.md) for Křížová (35184394180490) and the adjacent service lane (35184531643380, continuing on 35184399201600) bound the grassy bank on the left. The brush and grass here are an artistic estimate on the unpaved slope above the workshops. |
| 2.55 km, looking left toward the railway before Kroupova | Two [mapped scrub polygons](data/SURROUNDINGS.md) (35185395679214 and 35185395679215) place the thickets on either side of the railway. The planting tapers out by 80 m from the route. |

Individual plants, colours and heights are inferred. Grounding uses the actual
grass triangles in `Ground.bytes` and their local slopes. Heights follow the
[estimated terrain](data/ELEVATION.md). The generator checks each plant's
horizontal radius against the route, paving, collision boxes and building
footprints. Even the outer leaves must clear these obstacles by 31 cm and
stay 5 m from the route centreline.

**© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
via [Protomaps](https://protomaps.com/)**. The existing spatial extracts and
their derivatives are available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Keep the [project notices](../../Notices/CREDITS.txt) with distributed builds.

## Rebuild

Use the [street tool dependencies](README.md) from the repository root.
Rebuild after changes to terrain, obstacles or the source polygons.
The read-only check regenerates both batches and compares the entire
decompressed PD01 file. It also validates winding, normals and a 15,000
triangle budget.

```sh
python3 unity/Tools/Smichov/banks.py
python3 unity/Tools/Smichov/banks.py --check
python3 unity/Tools/metadata.py
dotnet run -c Release --project unity/Checks/Packs
```

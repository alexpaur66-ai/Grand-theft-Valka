# Tram rails and road markings

Start at Anděl and look across Plzeňská towards the switches in the cobblestones. The grooves face the centre of each track. At the turn onto Radlická the painted crossings stop at the two running rails, then continue on the other side. The wide approach to Křížová has a dashed divider. The residential climb from Na Konvářce through Pod Děvínem has no centre markings.

## Geographic reference

Track, crossing and street linework comes from **© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)**, including the 7 October 2026 [Protomaps extract](data/ROADS.md). The [route](data/SOURCES.md) and source extracts are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the attribution and access to the data with public builds. Positions are local metres, with positive X east, Y up and Z north.

The source identifies pedestrian crossings and track centrelines. The type of marking, exact gauge, number of lanes, paint dimensions and condition are visual choices for this game. The striping should be checked against licensed street references before treating a junction as a faithful reconstruction.

## Geometry

- The original 75 tram features and the two terminal sections cover about 4.61 km of individual tracks, including both directions, junctions and side streets. Tile fragments with endpoints less than 27 cm apart are joined at their mean endpoint. Two lines at Anděl reverse through a switch, so the generator separates their branches before creating the offsets.
- Each track carries two grooved steel strips. **Gauge is 1.435 m between the inner faces of the running heads.** The rail texture from [the paving generator](../../../src/paving-materials.js) covers 20.5 cm, including its edge, groove and polished head. Both strips use increasing U away from the track centre. The half-bright inner edge of the polished band falls at U ≈ 0.49313, exactly 0.7175 m from the mapped line. Mitred corners keep this offset through each bend. At intersections the longer through rail takes precedence over the overlapping branch. Switch mechanisms are static.
- Each of the 13 mapped pedestrian paths crossing the game route receives a zebra. Another 15 paths intersect nearby carriageways within 30 m of the route. Three more cross the terminal approaches at Na Knížecí. The long dimension of a bar runs across the direction of walking. Bars are 51 cm wide by 3.60 m long before clipping, spaced approximately one metre apart. A 16 cm setback from the road edge keeps paint off the raised walk, and an 18 mm margin leaves rail edges exposed.
- Wide primary, secondary, trunk and tertiary roads with an estimated half-width of at least 3.50 m receive 3 m by 13.5 cm dashes on a 9 m repeat. On divided approaches each mapped carriageway gets a separate treatment. Dashes stop around intersections, crossings and tram tracks. The current build contains 527 dashes.

## Integration and checks

Run the following from `unity/Tools/Smichov` with the street generator's Python dependencies. The Node step is needed only to rebuild the original textures.

```sh
node road-textures.mjs
python3 street.py
```

`add_markings(meshes, ground, layers)` appends render batches before the street pack is written. It leaves ground contact, kerbs, fixture collisions and the tyre model unchanged. Asphalt and cobblestone triangles form a spatial index. The generator cuts each decal against these faces, triangulates the pieces and uses the supporting triangle's plane for every vertex height. Final offsets are 9 mm for paint and 12 mm for steel. This reduces depth flicker while following the exact slope at each change of triangle. Both materials include explicit opaque vertex colours for the surface shader. Paint uses the worn alpha texture in cutout mode.

The Plzeňská zebra beside tram platforms A and B uses a [local wear finish](../MaterialStudy/Markings/README.md#installed-plzeňská-crossing). Its existing geometry forms one dedicated cutout batch and samples the shared paint texture. The new shading affects pigment along four estimated tyre paths and fades out from 6 to 18 m. Alpha and ground contact follow the existing bake.

The extended street uses 10,672 steel triangles in 13 batches and 4,931 paint triangles in 25 batches.

Before extending the street, the first bake used 10,374 steel triangles and 4,678 paint triangles. A separate readback checked all 15,052 triangle centres against the 18,185 source road faces, checked upward winding, and found no intersections between steel and paint. All 440 running edge offsets matched the selected gauge in a separate geometry check. A WebGL inspection covered 12 positions including the switches, the rising Křížová approach and the last diagonal crossing. Unity still needs a moving-camera check for distant depth flicker, anisotropic filtering and differences in lighting.

# Ženské domovy on foot along Radlická

Walk north on the mosaic path next to the west wing. Eight low windows sit behind steel grilles at the southern end. As the path climbs, the stone courses disappear into the rising ground and stop short of the original doorway. A narrow granite strip follows the lawn around the bench feet and parcel cabinets.

[Day before](views/day-before.jpg) · [Day after](views/day-after.jpg) · [Night before](views/night-before.jpg) · [Night after](views/night-after.jpg)

![Basement glazing, paving and views along the west wing and from the driver's seat](views/day-after.jpg)

The first row shows the window catches, sloping sills and the length of the wall. The second looks along the Radlická pavement and across the lawn. The last shows the view from the parked GT and the existing doorway at the north end.

![Reflections on the low windows and the existing occupied floors at night](views/night-after.jpg)

The night pair repeats the close view, lawn and GT seat, then looks north on foot. The basement stays dark. Its reflections use the existing opaque Anděl glass finish. Upstairs, the original rooms, curtains, tints and lighting remain in place.

These are matched static Vulkan renders with production meshes and shader sources. Each 832 × 468 frame uses 4× MSAA. The walking eyes sit 1.65 m above the local ground. The GT is parked northbound with a 38° glance toward the building. Each pair isolates the new layer with identical cameras and lighting. The frames omit moving traffic, pedestrians and the HUD. Unity play mode remains untested.

## Placement and evidence

[Tasks 368–370](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7796935026) concern the verge on the west wing of OSM way 30625501. On wall 17, `u` runs south from the north corner (−118.318, −359.393) to (−108.142, −422.205). Depth points out toward Radlická. Coordinates are game metres, positive X east and positive Z north.

| Feature | Evidence and treatment |
| --- | --- |
| Semi-basement | [DomovyStudy](../DomovyStudy/README.md) finding F2 records windows at grade in historical imagery. Eight positions, sizes, finishes and fittings here are inferred. Their centres align with eight of the 28 existing low façade axes. The other sites lack height. |
| Boundary | Finding F11 suggests a simple kerb and open lawn. OSM grass way 318903077 reaches closer to the building than the game's lawn. We retain the existing 2.85 m paved strip and follow its precise boundary. |
| Public way | OSM sidewalk way 141693321 runs west of the lawn. Three benches, the basket and the street lamp are already present in Fixtures. [Terminal](../Terminal/README.md#radlická-approach-and-waiting-areas) supplies the three unbranded parcel lockers and the vending cabinet. The edging stops before their contacts. |
| Entrances | No additional entrance, steps or tree appears in the [area extract](sources.json). The existing generated door at the north end of this wall is unverified in the historic view. Its threshold, canopy and approach remain clear. The mapped main entrance on the central bar is 38.93 m from the nearest new vertex. |

The [DomovyLife survey](../DomovyLife/README.md) counts 1 m² walkable cells within 18 m of the building with no upright triangle centre within 3 m. As in that study, the samples use heights 0.15–4 m above the baked ground and exclude the recycling layer. [measure.py](measure.py) also excludes the installed RadlickaEdge from its baseline, then adds the fresh geometry once. Installation previously made both readings include the treatment. The corrected total goes from 2,717 to 2,715 such cells. The connected verge patch goes from 323 to 321 m². Most of the open lawn deliberately remains clear.

## Fit and cost

- The plaster underside is level at 6.915 m. The stone starts at `u = 4.0`, 1.077 m beyond the original door, and ends under the plaster return at `u = 63.451`. The exposed height rises from about 0.14 m to 1.34 m. Half-offset 1.2 m slabs, 8 mm recessed joints, dressed upper edges and slight shading at the foot break up the plinth. Each slab samples one of the five stones on the existing Granite texture.
- Each 0.90 m opening has splayed reveals, a pair of reflective panes, a catch behind six faceted rods and two fixed rails, and a projecting sill. The wall shell has a 12 mm trim band behind the windows. In the study the glass shared its depth and showed a stone stripe. The glass now sits at 23 mm, 11 mm clear of that trim. The sill nose reaches 88 mm, inside the existing 90 mm wall contact. No new overhead, rain shelter, light source or solid contact is needed.
- The bevel is 124 mm wide. It follows the exact shared edges of this lawn and the two pavements. A separate thin grass seam in the outer pavement is left as it was. Intersecting each new triangle with every overlapping ground triangle gives **5.78–10.16 mm** of lift across 14.085 m², half on turf and half on pavement. The closest fixed contact clears the edging by 81.5 mm. The nearest crowd route is 8.68 m from the wall zone.
- [The installed pack](../../../Assets/PragueDrive/Resources/Smichov/RadlickaEdge.bytes) adds **4,582 triangles, 9,734 vertices, five opaque batches and 73,232 compressed bytes**. [report.json](report.json) separates 1,914 stone and sill triangles, 222 backing triangles, 1,616 ironwork triangles, 32 glass triangles and 798 edging triangles. The pack reuses existing materials and textures. Ground, CameraTops, Overhangs, Houses, Domovy and the atlas are unchanged.

## Rebuild and verify

The runtime, required-pack list and PhotoWalk reader load the same layer after DomovyLife. [hooks.diff](hooks.diff) records the hooks installed over `2751403`. The small [original study mesh](RadlickaEdge.bytes) stays here for the historical numpy comparisons in [views.py](views.py). Runtime regeneration writes directly to Resources.

Run these commands from the repository root with the existing Smíchov Python dependencies and .NET 8.

```sh
S=unity/Tools/Smichov
K="$S/RadlickaEdge"
python3 -B "$K/radlicka_edge.py"
python3 -B "$K/measure.py"
python3 -B "$K/radlicka_edge.py" --check
python3 -B "$K/measure.py" --check
python3 -B -m unittest discover -s "$K" -v
python3 -B unity/Tools/metadata.py
dotnet run -c Release --project "$K/Check"
dotnet run -c Release --project unity/Checks/Packs
```

The regression tests project the actual trim behind the glazing, check the mitered edging over the full ground mesh, compare the installed and uninstalled surveys, and compare Domovy with its regeneration, including the doors and 59 lower Stroupežnického sashes. Thirty-three of those sashes keep their interior tiles.

[The headless replay](Check/Program.cs) drives northbound into the kerb lane, brakes, exits the car, walks around its rear and crosses the lawn. It follows the building to the door, returns along the outer part of the same path and enters the same parked car. The GT and crossover each run a dry approach with a walk and a wet approach with a sprint at 30, 60 and 144 Hz. The round trip spans 147.87–148.48 m. This fixture uses the real ground, fixed contacts and supports without moving traffic or pedestrians.

## Credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [snapshot.py](snapshot.py) retains projected coordinates and relevant tags from the OSM API extract of 17 December 2026. The terrain is derived from ČÚZK DMR 5G, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Historical observations come from [DomovyStudy references R1 and R2](../DomovyStudy/README.md#references-68), ŠJů, Wikimedia Commons, CC BY-SA 4.0. No reference photographs are included. Materials, hardware and placement details are original design choices.

# Ženské domovy layer

The [Radlická reference study](../DomovyStudy/README.md) compares the shell with street-level views and checks how the mapped lawn meets the pavement. Review its limitations before changing an entrance, window or balcony.

This static layer, `Smichov/Domovy`, covers the block bounded by Radlická, Ostrovského, Stroupežnického and Za Ženskými domovy. It is render-only and adds no collision. It does not move doors, outlines, heights or paths. The transport terminal east of Stroupežnického and the shared pedestrian and ground data are out of scope.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0
python3 unity/Tools/Smichov/buildings.py --mesh-only  # rebuild the shared shell first
python3 unity/Tools/Smichov/Domovy/domovy.py            # write Resources/Smichov/Domovy.bytes
python3 unity/Tools/Smichov/Domovy/domovy.py --check    # rebuild and compare byte for byte
python3 unity/Tools/Smichov/Domovy/visibility.py --check
python3 unity/Tools/Smichov/DomovyStudy/study.py --check
python3 -m unittest discover -s unity/Tools/Smichov/DomovyStudy -v
python3 -m unittest discover -s unity/Tools/Smichov/Domovy -v
python3 unity/Tools/Smichov/Domovy/views.py             # about 1 minute, rewrites views/*.jpg
```

The generator reads the committed `Houses.bytes`, `Ground.bytes`, `data/buildings.json`, `data/parts.json` and `sources.json`. Rebuild this layer after any rebake of Houses or Ground. The `--check` command and the tests detect stale output.

## Sources

- Footprints come from `data/buildings.json` (tile ID 35184402714333) and `data/parts.json` (35184834642831). They are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- [`sources.json`](sources.json) is a reduced snapshot from the OpenStreetMap editing API, also © OpenStreetMap contributors under ODbL 1.0. [`snapshot.py`](snapshot.py) creates it. It stores the tags and coordinates used here and omits contributor names, business contacts and house numbers.
- The [Radlická study](../DomovyStudy/README.md) credits and links the Wikimedia Commons and Panoramax views used for the wall pattern, entrance and balcony design. We drew original geometry and colours, using the existing `FacadeBays`, `FacadeLime` and `Setts` textures. We did not import any of the photographs.

## 39 · Outlines and what the driver sees

**The complex.** OSM way 30625501 is tagged `name=Ženské domovy`, `building=residential`, `building:levels=6` and `roof:shape=flat`. Its outline is within 0.17 m (Hausdorff) of the footprint in the game. The H-shaped plan has a west wing on Radlická, an east wing on Stroupežnického and a central bar. The bar separates a north court, which opens to Ostrovského, from a south court, which opens to Za Ženskými domovy. The set-back upper part, OSM way 462553999, is tagged `building:levels=7` and matches `parts.json` within 0.5 m. Address points on all four surrounding streets share one conscription number. This supports treating the block as one complex. The surrounding blocks are separate footprints: the 3–5 storey houses north of Ostrovského, the houses west of Radlická and the two small buildings south of Za Ženskými domovy. Each matches its OSM way within 0.22 m.

**Missing or off-map.** All building ways near the complex have footprints. Ways 30636541 and 30636543, two `building=roof` terminal shelters at about X 5–21, Z −390 to −368, are absent from `buildings.json`. The separate [Terminal](../Terminal/README.md) pack handles the shelters east of Stroupežnického as open structures. The block is inside the ground model's extent.

**Visibility from the route.** [`visibility.csv`](visibility.csv) uses plan-view sight lines from the southbound GT eye every 3 m between 470 and 780 m. Building heights, trees and traffic are ignored.

| Wall | Seen from | In the seat view without look |
| --- | --- | --- |
| West wing on Radlická, 63.6 m | 470–641 m, from 23 m | Yes, the principal façade |
| West wing north end, facing Ostrovského | 533–572 m, from 35 m | Briefly, on approach |
| West wing south end, facing Za Ženskými domovy | 641–644 m | Only by looking back or left |
| East wing north end and north court side | 545–572 m, across the junction, about 96 m | Only by looking left |
| East wing south end and south court | 641–647 m, about 85 m | Only by looking left |
| Stroupežnického walls, central bar, mapped main entrance | Not from the route | No |

The only mapped entrance, `entrance=main` on node 3808331000, is on the central bar's north wall. Two mapped courtyard paths lead to it from the Ostrovského pavement. It is visible on foot from Ostrovského or the north court, but not from the route. The door at the north end of the Radlická front was placed by `buildings.py`. It is not mapped.

**Shared shell.** The building generator keeps its seeded bay layout, plinth, roofline, short return windows and three doors. For this footprint it omits 562 office panes and their trim. The Domovy baker runs the same layout for this block alone to recover the window positions. It rejects a stale shell containing the old glazing. Rebuild and ship both packs together.

## 40 · Façades

The mapped block, roof envelope and entrance anchor the model. The dimensions of individual windows, trim, panels, letters and rails are estimates.

- **Long walls** use continuous plaster 10.1 cm proud of the shell. A typical 4.2 m bay contains two 1.22 m openings. On the upper rows along Radlická and the west wing’s north court wall, one of the two openings is filled with an opaque blue panel. The window and panel sit in lined reveals. The wall below the highest roof has 926 sashes and 120 panels across the complex.
- **Side elevations** are the four wing ends that face Ostrovského and Za Ženskými domovy. Each bay gets one narrower 1.0 m window, a continuous sill course on every floor and plain corner strips. The ends therefore read differently from the long fronts. On the west wing's north end the upper windows are paired with a blue panel (74–76).
- **Seventh storey.** The set-back part has seven levels in the map data. The west side uses 57 panes in a single ribbon. The other walls retain 137 punched windows and their original curtain choices.
- **Materials.** Vertex colours tint the existing textures. The portal uses a light stone finish, the plaster a cooler grey-white, and the window surrounds a darker grey.

## 74–76 · Wall treatment from the Radlická references

This applies the findings in [PR #127](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/127) (`DomovyStudy/references.json`). Each choice is labelled **observed** (stated in a finding), or **inferred** (chosen here to draw it). Positions, sizes and colours are not measured.

| Change | Basis | Status |
| --- | --- | --- |
| Render `#dadedc`, cool pale grey-white, replaces warm `#ddd7c9` in both `buildings.py` (`DOMOVY_RENDER`, the shell) and here (`PLASTER`) | F7, R1, R3, P1 | Observed hue; the value is inferred, since the camera white balance is unknown |
| Reveals, sills, string courses and surrounds move to matching cool greys | F7 | Inferred, to keep one coherent palette |
| On the Radlická front (face 17), the five upper rows alternate a window and an opaque dark blue panel `#2e4b70`, window first from the north. The panel has the window's size and sits in the same lined reveal and sill | F3, R1 | Alternation observed. Same slot size, north start and the blue value inferred. The count per row was not established in #127, so the existing 15 bays are kept |
| The ground row on Radlická keeps two windows per bay and has no panels | F3 | Observed |
| On the west wing's north end (face 16), each upper window becomes a 1.0 m window paired with a 1.0 m panel, 0.2 m apart and centred on the old window | F9, R1, R3 | Grouping observed. Pier, pair order and centring inferred |
| Every window below the main roof uses the light six-pane sash tiles 0, 4 and 8 of `FacadeBays`, whose dark rim reads as the outer frame | F7 | White sashes in dark frames observed on Radlická and the court side. Tile choice inferred. The Stroupežnického walls are not seen in any reference |
| On the west wing’s north court wall (face 15), five panels alternate with five sashes in each of five upper rows. The ground row keeps ten windows | F7, P1 (2026-07-16) | Blue panels observed on the court side. Their extent, spacing and starting position on face 15 are inferred from the Radlická pattern |
| The other wing ends (faces 0, 6, 18) and remaining court walls keep plain sashes | Existing model | No reference establishes a panel pattern there |

[Look across the lawn and up through the trees](../../../../docs/unity/Domovy-court-panels.jpg). These matched game views use an offline Vulkan renderer. The court wall has 25 new blue panels. The whole block now contains 120 blue panels and 926 recessed sashes below the attic. The panel surfaces use a single colour. The exact spacing and the individual tile pattern remain unverified.

The wall treatment leaves the footprint, ground, wall height and opening axes unchanged. Both generators use `DOMOVY_RENDER`. Only the Ženské domovy shell receives the new final colour, after the seeded draws.

## 77–82 · Entrance, balconies and attic

The north entrance now has a light stone portal and two glazed stair bays as seen in R3 and R4. It retains the original threshold and the street-level collision line. The glazing in R4 is partly outside the estimated field of view. The clear frontal view in R3 is the stronger reference for the overall composition.

[Compare the entrance at dusk](../../../../docs/unity/Domovy-doorway.jpg). An original 72 cm diffuser under the lintel casts warm light onto the threshold. This detail helps a walker find the door after dark. The photos do not establish the fitting. [Fixtures](../fixtures-design.md) stores it in the same lamp batches as the street lights. The entrance test checks its contact with the frame and the soffit against the installed mesh.

On Radlická, three shallow balcony levels occupy four axes at the north end and three at the south end. Their widths are 8.433 m and 6.156 m in the game. Their 1 m projection and infill panels are estimates. A long gallery runs across the highest full window row. A separate rail follows the coping. A slab extends 0.5 m out from the attic and 1 m beyond either end. Every free-standing post, handrail and panel has an inward face.

The ribbon replaces 28 west-facing attic windows. The generator advances the original random choices for that row to preserve every other curtain. The rails share the metal batch, and the ribbon uses the existing glazing batch. Only the wall above the walking volume projects over the verge.

[Compare the daylight views](../../../../docs/unity/Zenske-domovy.jpg) and [the evening views](../../../../docs/unity/Zenske-domovy-evening.jpg). The matched cameras show the entrance, panels and upper work together. Exact colours, spacing and the present-day balcony and window details are unverified.

## 41 · Public edge

- **Mapped main entrance.** The north courtyard path (way 377460101) meets a 7.3 m² sett threshold. The closed double door has a four-light transom, dark metal stiles, paired steel pulls, kick plates and a call button.
- **Name and surround.** Dark raised letters spell ŽENSKÉ DOMOVY on the light stone portal. They reuse the original outlines, including the caron and acute. The portal is 3.00 m wide and 4.295 m high before its coping. Letter height is 205 mm.
- **Generator door on Radlická.** It keeps its position, step and canopy. It gains a stone surround and a 4.6 m² flush sett threshold. The door on a short courtyard return gets a surround only. A third door sits on a 2 m notch and gets none.
- **Mapped barriers.**
  - The two rising bollards at the courtyard entries from Ostrovského are shown lowered, as flush steel caps. They do not obstruct anyone.
  - The [public edge](../DomovyEdge/README.md) includes the two 1 m metro stairhead walls on the Stroupežnického side, ways 30625500 and 988089795. Its lift gate on the south-court drive, node 338726882, stands raised at the side of the drive.
- **Garden edge.** The verge retains its open kerb edge. All new rails are on upper levels.
- **Access.** Every element below 2.5 m stays within 0.16 m of the wall or lies flush within 4–12 mm of the paving. Every walk in `Crowd/Promenades.csv` within 30 m of the block, including the nine from c3862e6, stays more than 0.5 m clear. The metro entrances and the junction crossings are well away from any element. The views across the junction and along Ostrovského are in `views/`.

## 42 · Pack, checks and views

`Resources/Smichov/Domovy.bytes` is a deterministic PD01 pack with 5 batches, 32,183 triangles and 64,539 vertices.

| Batch | Texture | Triangles |
| --- | --- | ---: |
| Domovy · plaster west | Smichov/FacadeLime | 12,976 |
| Domovy · plaster east | Smichov/FacadeLime | 11,474 |
| Domovy · windows and doors | Smichov/FacadeBays | 2,312 |
| Domovy · thresholds | Smichov/Setts | 12 |
| Domovy · metalwork | none, vertex colour | 5,409 |

The tests cover:

- byte-identical rebuilds;
- Unity winding as in `Checks/Packs`;
- the budget;
- OSM outline agreement;
- wall clearance below head height, balcony and terrace supports, closure of the rear rail faces and alignment with existing openings,
- alignment of ground-floor sills, clear glazing at the courtyard entrance and coincident trim checks on the four affected elevations;
- a check that elements stay within the wall heights that `Houses.bytes` actually draws;
- ground fit: flush decals 4–12 mm above `Ground.bytes`, with surrounds and corner strips starting at or below the paving;
- walker clearance;
- the mapped entrance and barrier decisions, including headroom above the north path, hardware placement and outward-facing letters with both accent marks;
- a current visibility table;
- the Radlická window and panel alternation, the paired north end, the inferred court pattern, panels only on those three walls, panels sitting in lined reveals inside the drawn wall heights, cool materials and light sash tiles;
- the warm-shell leak: an in-memory bake of the shell alone has no light warm render with the new colour (over 100 m² with the old one), identical geometry and seeded state with either, and the committed `Houses.bytes` carries the cool render.

The `views/*.jpg` images are offline numpy renders, not Unity captures. Each pairs the same camera without and with the layer. They have flat shading, no reflections, shadows or lightmaps, and only the nearby packs. The views are the GT approach (`approach`), the Radlická front (`radlicka`), the junction (`junction`), Za Ženskými domovy (`za-zenskymi`), the north-end door (`north-door`), the courtyard (`courtyard`), the main entrance (`entrance`) and Ostrovského (`ostrovskeho`).

## Integration and limits

The runtime and mesh checks load `Smichov/Domovy` with the other street packs. It uses existing textures. The [terminal](../Terminal/README.md) covers the bus platforms and stairheads east of the complex. The two retaining walls and lift gate remain outside this layer.

The visible panes use the `FacadeBays` material. At blue hour the street shader lights each pane using its atlas position and tint. Check the window reveals at a distance and the three retained doors from oblique views in the Unity player. Native playback remains unverified.

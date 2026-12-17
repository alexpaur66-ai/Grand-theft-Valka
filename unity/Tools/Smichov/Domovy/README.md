# Ženské domovy layer

The [Radlická reference study](../DomovyStudy/README.md) compares the shell with street-level views and checks how the mapped lawn meets the pavement. Review its limitations before changing an entrance, window or balcony.

This static layer, `Smichov/Domovy`, covers the block bounded by Radlická, Ostrovského, Stroupežnického and Za Ženskými domovy. It adds façade details and doors to the existing building shell and collision. The [side entrance on Stroupežnického](../DomovyThreshold/README.md) uses the existing pavement and lamp system. The mapped entrance remains in the north court.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0
python3 unity/Tools/Smichov/buildings.py --mesh-only  # rebuild the shared shell first
python3 unity/Tools/Smichov/Domovy/domovy.py            # write Resources/Smichov/Domovy.bytes
python3 unity/Tools/Smichov/Domovy/domovy.py --check    # rebuild and compare byte for byte
python3 unity/Tools/Smichov/Domovy/visibility.py --check
python3 unity/Tools/Smichov/Domovy/tints.py --check     # per-window glass tints, tints.csv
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

- **Long walls** use continuous plaster 10.1 cm proud of the shell. A typical 4.2 m bay contains two 1.22 m openings. On the upper rows along Radlická and the west wing’s north court wall, one of the two openings is filled with an opaque blue panel. The window and panel sit in lined reveals. The wall below the highest roof has 925 sashes and 120 panels across the complex.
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

[Look across the lawn and up through the trees](../../../../docs/unity/Domovy-court-panels.jpg). These matched game views use an offline Vulkan renderer. The court wall has 25 new blue panels. The whole block now contains 120 blue panels and 925 recessed sashes below the attic. The panel surfaces use a single colour. The exact spacing and the individual tile pattern remain unverified.

The wall treatment leaves the footprint, ground, wall height and opening axes unchanged. Both generators use `DOMOVY_RENDER`. Only the Ženské domovy shell receives the new final colour, after the seeded draws.

## 77–82 · Entrance, balconies and attic

The north entrance now has a light stone portal and two glazed stair bays as seen in R3 and R4. It retains the original threshold and the street-level collision line. The glazing in R4 is partly outside the estimated field of view. The clear frontal view in R3 is the stronger reference for the overall composition.

[Compare the entrance at dusk](../../../../docs/unity/Domovy-doorway.jpg). An original 72 cm diffuser under the lintel casts warm light onto the threshold. This detail helps a walker find the door after dark. The photos do not establish the fitting. [Fixtures](../fixtures-design.md) stores it in the same lamp batches as the street lights. The entrance test checks its contact with the frame and the soffit against the installed mesh.

On Radlická, three shallow balcony levels occupy four axes at the north end and three at the south end. Their widths are 8.433 m and 6.156 m in the game. Their 1 m projection and infill panels are estimates. A long gallery runs across the highest full window row. A separate rail follows the coping. A slab extends 0.5 m out from the attic and 1 m beyond either end. Every free-standing post, handrail and panel has an inward face.

The ribbon replaces 28 west-facing attic windows. The generator advances the original random choices for that row to preserve every other curtain. The rails share the metal batch, and the ribbon uses the existing glazing batch. Only the wall above the walking volume projects over the verge.

[Compare the daylight views](../../../../docs/unity/Zenske-domovy.jpg) and [the evening views](../../../../docs/unity/Zenske-domovy-evening.jpg). The matched cameras show the entrance, panels and upper work together. Exact colours, spacing and the present-day balcony and window details are unverified.

## 41 · Public edge

- **Mapped main entrance.** The north courtyard path (way 377460101) meets a 7.3 m² sett threshold. The closed double door has a four-light transom, dark metal stiles, paired steel pulls, kick plates and a call button.
- **Estimated side entrance.** A recessed double door and a flush sett mat replace one ground-row sash behind stop W. The warm lens marks the entrance from the pavement at night. The address is documented and the position is an estimate. [Fit and comparisons](../DomovyThreshold/README.md).
- **Name and surround.** Dark raised letters spell ŽENSKÉ DOMOVY on the light stone portal. They reuse the original outlines, including the caron and acute. The portal is 3.00 m wide and 4.295 m high before its coping. Letter height is 205 mm.
- **Generator door on Radlická.** It keeps its position, step and canopy. It gains a stone surround and a 4.6 m² flush sett threshold. The door on a short courtyard return gets a surround only. A third door sits on a 2 m notch and gets none.
- **Mapped barriers.**
  - The two rising bollards at the courtyard entries from Ostrovského are shown lowered, as flush steel caps. They do not obstruct anyone.
  - The [public edge](../DomovyEdge/README.md) includes the two 1 m metro stairhead walls on the Stroupežnického side, ways 30625500 and 988089795. Its lift gate on the south-court drive, node 338726882, stands raised at the side of the drive.
- **Garden edge.** The verge retains its open kerb edge. All new rails are on upper levels.
- **Access.** Every element below 2.5 m stays within 0.16 m of the wall or lies flush within 4–12 mm of the paving. Every walk in `Crowd/Promenades.csv` within 30 m of the block, including the nine from c3862e6, stays more than 0.5 m clear. The metro entrances and the junction crossings are well away from any element. The views across the junction and along Ostrovského are in `views/`.

## Stroupežnického window details

The 59 windows in the lowest two rows of the three long east walls (1, 3 and 5) have beveled plaster reveals, pale projecting sills and modeled sash rails. The gray-white render and pale timber follow the documented palette elsewhere on the block. The exact finishes on Stroupežnického are estimates.

Thirty-three windows use the existing curtains, blinds or quiet room details from `FacadeBays`. The tile choices retain the original pane geometry, vertex tints and lit, dim, screen or dark state. The room furnishings and reflected views vary among bays. Both doors keep their existing fittings and lamp geometry.

[Compare the east façade from the pavement and from the road](Stroupeznickeho-bays.jpg). The matching day and night frames use the game mesh and shader in offline Vulkan. The finish adds 1,402 triangles and 19,804 compressed bytes to the existing plaster and glazing batches.

## 42 · Pack, checks and views

`Resources/Smichov/Domovy.bytes` is a deterministic PD01 pack with 6 batches and 33,799 triangles.

| Batch | Texture | Triangles |
| --- | --- | ---: |
| Domovy · plaster west | Smichov/FacadeLime | 13,026 |
| Domovy · plaster east | Smichov/FacadeLime | 12,924 |
| Domovy · windows and doors | Smichov/FacadeBays | 2,270 |
| Domovy · thresholds | Smichov/Setts | 16 |
| Domovy · metalwork | Vertex colour | 5,561 |
| Domovy · side entry lamp | Vertex colour | 2 |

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

## 134–136 · Window tints for the evening rooms

The evening rooms in `PragueSurface.shader` ([EveningRooms](../../EveningRooms/README.md)) pick each room from the window's atlas tile and the red byte of its vertex colour. Every Domovy sash used to be white (255), and the layer uses only three sash tiles, so the 160 street-facing windows on Radlická showed 11 different rooms. 37 of 153 neighbouring pairs were identical and the most common room appeared 40 times.

[`tints.py`](tints.py) gives every glass opening one neutral tint `(t, t, min(255, t+4))`, with t in 224–255. This is the same form and range that `buildings.py` uses for house windows. The tint is fictional and only seeds the lighting effect.

- **Coverage.** There are 1,119 openings: 925 sashes below the main roof, 137 punched attic windows and 57 attic ribbon panes. The door glass, the stair-bay glazing and every vertex in other batches keep their colour.
- **One seed per opening.** All four vertices of a pane carry the same value. The value comes from a keyed hash of the pane centre, rounded to 5 cm. It uses no draws from the layer's seeded generator, so tiles, bays and every position stay byte-identical.
- **Beside and above.** Each tint differs by at least 3 steps from the pane beside it on the same storey (within 4.5 m, the EveningRooms neighbour rule) and from the panes directly above and below it. There are 2,590 such pairs and none share a value.
- **Daylight.** Values are spread evenly over all 32 steps. On storeys of eight or more panes and columns of five or more, the mean stays within 3.5 standard errors of 239.5. On those storeys, values never rise or fall for more than five panes in a row, and the storeys show no shared trend. The glass vertex colour falls on average to 0.940 of white in sRGB, or 0.871 in linear terms. House windows already have this shift.
- **Evening rooms.** Measured with `evening_rooms.survey` on [the integrated pack](../../../../docs/unity/Zenske-domovy-windows.jpg), the same 160 windows now show 112 different rooms. No neighbouring pair is identical, and the most common room appears 4 times. In this sample, 52 windows are lit, 11 dim and 15 show a screen, against 40 lit, 0 dim and 4 screens before.
- **Table.** [`tints.csv`](tints.csv) lists each opening with its kind, first glazing vertex, centre, wall normal (X/Z metres) and tint.

To bake and check, run these after any change to Houses or Ground:

```sh
python3 unity/Tools/Smichov/Domovy/domovy.py            # write Domovy.bytes with the tints
python3 unity/Tools/Smichov/Domovy/tints.py             # refresh tints.csv
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Domovy -p 'test_*.py'
python3 unity/Tools/EveningRooms/evening_rooms.py       # refresh the evening-room outputs
```

`test_tints.py` compares the generated layer with the committed pack and ignores only the colours of tinted openings. It passes both before and after the rebake. Until the pack is rebaked, `test_committed_pack_is_current_and_deterministic` reports a stale `Domovy.bytes`.

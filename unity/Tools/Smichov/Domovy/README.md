# Ženské domovy layer

This optional static layer, `Smichov/Domovy`, covers the block bounded by Radlická, Ostrovského, Stroupežnického and Za Ženskými domovy. It is render-only and adds no collision. It does not move doors, outlines, heights or paths. The transport terminal east of Stroupežnického and the shared pedestrian and ground data are out of scope.

```sh
python3 -m pip install numpy==2.3.5 shapely==2.2.0 Pillow==13.0.0
python3 unity/Tools/Smichov/Domovy/domovy.py            # write Resources/Smichov/Domovy.bytes
python3 unity/Tools/Smichov/Domovy/domovy.py --check    # rebuild and compare byte for byte
python3 unity/Tools/Smichov/Domovy/visibility.py --check
python3 -m unittest discover -s unity/Tools/Smichov/Domovy -v
python3 unity/Tools/Smichov/Domovy/views.py             # about 1 minute, rewrites views/*.jpg
```

The generator reads the committed `Houses.bytes`, `Ground.bytes`, `data/buildings.json`, `data/parts.json` and `sources.json`. Rebuild this layer after any rebake of Houses or Ground. The `--check` command and the tests detect stale output.

## Sources

- Footprints come from `data/buildings.json` (tile ID 35184402714333) and `data/parts.json` (35184834642831). They are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- [`sources.json`](sources.json) is a reduced snapshot from the OpenStreetMap editing API, also © OpenStreetMap contributors under ODbL 1.0. [`snapshot.py`](snapshot.py) creates it. It stores the tags and coordinates used here and omits contributor names, business contacts and house numbers.
- No photographs, street imagery or external façade references were used. Window, door and texture art reuse the project's original `FacadeBays`, `FacadeLime` and `Setts` textures.

## 39 · Outlines and what the driver sees

**The complex.** OSM way 30625501 is tagged `name=Ženské domovy`, `building=residential`, `building:levels=6` and `roof:shape=flat`. Its outline is within 0.17 m (Hausdorff) of the footprint in the game. The H-shaped plan has a west wing on Radlická, an east wing on Stroupežnického and a central bar. The bar separates a north court, which opens to Ostrovského, from a south court, which opens to Za Ženskými domovy. The set-back upper part, OSM way 462553999, is tagged `building:levels=7` and matches `parts.json` within 0.5 m. Address points on all four surrounding streets share one conscription number. This supports treating the block as one complex. The surrounding blocks are separate footprints: the 3–5 storey houses north of Ostrovského, the houses west of Radlická and the two small buildings south of Za Ženskými domovy. Each matches its OSM way within 0.22 m.

**Missing or off-map.** All building ways near the complex have footprints. Ways 30636541 and 30636543, two `building=roof` terminal shelters at about X 5–21, Z −390 to −368, are absent from `buildings.json`. They lie east of Stroupežnického, so this is for Astra. The block is inside the ground model's extent.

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

**Existing shell.** `buildings.py` gives this footprint its `office` style. That style uses full-width curtain glazing in 3.45–4.2 m bays, with six rows on every wall and a blank set-back seventh storey. This layer leaves those bays in place and covers them with infill. The silhouette, heights and roofline stay unchanged.

## 40 · Façades

All dimensions below are estimates for a restrained interwar residential block. They are not survey values. They do not claim to show the building's actual appearance.

- **Main pattern** on the Radlická front, both courts and Stroupežnického: each existing office bay gets a pale plaster infill 7.5 cm proud of the wall, behind the existing floor bands and jambs. Each 4.2 m bay gets two punched sash windows, each 1.22 m wide. Openings are recessed 2.6 cm with lined reveals. Upper-floor sills project 7 cm and ground-floor sills 3.5 cm. Sills are 0.60 m above the bay bottom on upper floors and 0.78 m on the ground floor. The layer has 1,026 windows.
- **Side elevations** are the four wing ends that face Ostrovského and Za Ženskými domovy. Each bay gets one narrower 1.0 m window, a continuous sill course on every floor and plain corner strips. The ends therefore read differently from the long fronts.
- **Seventh storey.** OSM gives the set-back part seven levels, while the shell draws six window rows. A row of 165 windows at a 2.1 m pitch now occupies the existing blank walls of that set-back part.
- **Materials.** All materials use vertex colours on the existing textures: warm off-white render, cast-stone sills, a darker artificial-stone surround and grey concrete for the canopy.

## 41 · Public edge

- **Mapped main entrance.** It has a glazed door from the existing atlas, a stone surround and a flat 3.4 × 1.35 m concrete canopy 3.0 m above the paving. A 7.3 m² sett threshold lies flush on the baked pavement where the mapped courtyard path arrives.
- **Generator door on Radlická.** It keeps its position, step and canopy. It gains a stone surround and a 4.6 m² flush sett threshold. The door on a short courtyard return gets a surround only. A third door sits on a 2 m notch and gets none.
- **Mapped barriers.**
  - The two rising bollards at the courtyard entries from Ostrovského are shown lowered, as flush steel caps. They do not obstruct anyone.
  - The two 1 m retaining walls on the Stroupežnického side, ways 30625500 and 988089795, partly cross the baked pavement. The lift gate on the south-court drive, node 338726882, would block a drive. All three are recorded, not modelled. They need a collision plan first.
- **No railings or planters.** No railing, planter or other street detail is mapped on this block, so none was invented.
- **Access.** Every element below 2.5 m stays within 0.16 m of the wall or lies flush within 4–12 mm of the paving. Every walk in `Crowd/Promenades.csv` within 30 m of the block, including the nine from c3862e6, stays more than 0.5 m clear. The metro entrances and the junction crossings are well away from any element. The views across the junction and along Ostrovského are in `views/`.

## 42 · Pack, checks and views

`Resources/Smichov/Domovy.bytes` is a deterministic PD01 pack with 5 batches, 32,284 triangles and 64,554 vertices.

| Batch | Texture | Triangles |
| --- | --- | ---: |
| Domovy · plaster west | Smichov/FacadeLime | 16,552 |
| Domovy · plaster east | Smichov/FacadeLime | 13,312 |
| Domovy · windows and doors | Smichov/FacadeBays | 2,384 |
| Domovy · thresholds | Smichov/Setts | 12 |
| Domovy · bollard caps | none, vertex colour | 24 |

The tests cover:

- byte-identical rebuilds;
- Unity winding as in `Checks/Packs`;
- the budget;
- OSM outline agreement;
- a no-floating-trim check: every façade vertex lies on a mapped wall, no more than 0.16 m in front of it, or on a canopy with headroom, and never inside the building;
- a check that elements stay within the wall heights that `Houses.bytes` actually draws;
- ground fit: flush decals 4–12 mm above `Ground.bytes`, with surrounds and corner strips starting at or below the paving;
- walker clearance;
- the mapped entrance and barrier decisions;
- a current visibility table.

The `views/*.jpg` images are offline numpy renders, not Unity captures. Each pairs the same camera without and with the layer. They have flat shading, no reflections, shadows or lightmaps, and only the nearby packs. The views are the GT approach (`approach`), the Radlická front (`radlicka`), the junction (`junction`), Za Ženskými domovy (`za-zenskymi`), the north-end door (`north-door`), the courtyard (`courtyard`), the main entrance (`entrance`) and Ostrovského (`ostrovskeho`).

## For Astra

- **Registration.** Register `Smichov/Domovy` as an optional static pack. It uses existing textures only.
- **Shell.** A cleaner long-term fix is for `buildings.py` to stop treating footprint 35184402714333 as `office`. A residential style would draw the six main rows and the mapped seventh level itself. This layer would then shrink to trim. That is a shell change, so it was not made here.
- **Out-of-scope features.** The terminal roofs, both retaining walls and the lift gate are listed above.
- **Not run.** No Unity editor, player or `dotnet` check ran in this environment. Overdraw and z-fighting at long range, with 2.6–3.6 cm between layers, need a native check.

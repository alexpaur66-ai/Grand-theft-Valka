# Nový Smíchov main entrance on Plzeňská (tasks 176–178)

`CornerStudy` ranks Nový Smíchov (OSM way 382843342) as the frontage the GT
driver sees most between the Anděl crossing and the Radlická turn (85.7 sr·m
outbound, 84.4 inbound). This folder compares its mapped main entrance with
two photographs and with what the generator draws today, and adds one
missing layer: the glazed entrance bay with its recessed vestibule and
sloping glass top.

## Files

| File | What it is |
| --- | --- |
| [entrance.py](entrance.py) | The layer: `fit`, `owns`, `scratch`, `layout`, `build`, `anchors` |
| [check_entrance.py](check_entrance.py), [entrance-anchors.json](entrance-anchors.json) | Builds the layer against the real generator, asserts the checks below and writes anchors, clearances and sight lines |
| [test_entrance.py](test_entrance.py) | Regression tests (12) |

## Where the entrance is

Of the mall's 40 outline edges, two short ones on the Plzeňská side carry
the entrance. The table gives game metres (+X east, +Z north).

| Item | Value | Status |
| --- | --- | --- |
| West edge | (−98.340, 14.395) → (−93.924, 14.586), 4.42 m | measured (OSM outline in `Smichov/data/buildings.json`) |
| East edge | (−93.924, 14.586) → (−88.547, 15.544), 5.46 m, turning 7.6° | measured |
| Main entrance | OSM node 4739515581 `entrance=main`, `door=sliding`, `wheelchair=yes`, `access=permissive`, at (−93.95, 14.54), 0.05 m from the shared corner | mapped |
| Footways | a footway in `Smichov/data/roads.json` (feature 35184398712020) runs from the Plzeňská pavement to the node on two lines, and a mapped footway continues inside | mapped |
| Setback | These edges stand about 17 m behind the mall's west front (z −8.8 to −2.3) and 21.5 m from the Plzeňská carriageway | measured |

Per-edge visibility from the `CornerStudy` method shows that most of the
mall's 170 sr·m comes from its long west front (edge (−169.8, −8.8) →
(−116.4, −2.3): 61.4 sr·m, and the edge west of it: 37.9). The two entrance
edges are seen for 4.5 sr·m in all, because they stand back. They matter
because the pedestrian path and the tram stop face them. From the nearest
pavement point the bay spans 36° of view at 15.3 m. A standing tram
rider (eye 2.484 m from `TramRide/ride.json`) sees it across 22° at 25.9 m.

## What the generator draws today

The `mall` style draws both edges like the rest of the block: grey render
(`c1bdb5`), dark pilasters and floor bands, office windows, and at street
level one 1.13 m timber shop door, one shop window and one lettered sign
panel per edge. In total that is 716 triangles, with 2 doors, 2 shop
windows, 2 signs and 8 office windows. Nothing marks the mapped main
entrance.

## Evidence

Viewed on 2026-12-17 at 1280 px for proportions only. No image is saved, traced or embedded.

| Key | Source | Date | Licence | Shows |
| --- | --- | --- | --- | --- |
| p2006 | [Praha Novy Smichov.jpg](https://commons.wikimedia.org/wiki/File:Praha_Novy_Smichov.jpg), che | 2006-06-29 | [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5) | Square-on view from the tram stop. File coordinates (50.07183889, 14.4026) are 33 m south of the node, which fits a camera looking north at the bay |
| p2009 | [Palace Cinemas Smichov Prague.jpg](https://commons.wikimedia.org/wiki/File:Palace_Cinemas_Smichov_Prague.jpg), Kucmel007 | uploaded 2009-01-29; a banner in it gives 12.2.2009 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) | The same bay from the south-east, closer |
| OSM | Way 382843342 v34 (2026-09-15) and its nodes, api.openstreetmap.org, © OpenStreetMap contributors | read 2026-12-17 | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | outline, entrance tags |

**What both photographs show:** a full-height glass bay in a dark
horizontally ribbed wall. Thin light mullions and horizontal bars run over
the upper floors. A sloping glass top leans out over the pavement above it.
Under a deep dark band at street level, the entrance glazing is recessed with
doors behind. Lettering, tenant banners and a cinema sign hang on and
beside the bay. None of them is drawn.

**Not shown or not checked:** the bay's depth, the recess depth and the
canopy reach. Both photographs are from 2006–2009. A 2016 night view
(*Plzeňská, Anděl, v noci.jpg*, ŠJů, CC BY 4.0) shows the west wall
lit with a large logo, not the bay. No view after 2009 was found, so it is
not known whether the bay is unchanged. The Panoramax search API returned no
picture within 60 m of the node on 2026-12-17, and the Commons API answered
HTTP 429 during this pass.

**Height conflict, held.** OSM says 15 m / 4 levels; IPR *Budovy 3D* measures
a 27.11 m top and a 10.43 m lowest roof edge (`CornerStudy/evidence.csv`).
The massing is not changed here.

## The layer (task 177)

| Element | Value | Status |
| --- | --- | --- |
| Bay width and position | the two mapped edges, 9.88 m | measured |
| Sliding leaves | one 1.10 m leaf each side of the corner behind the node, meeting 1.65 m behind it | position mapped, leaf size estimate |
| Vestibule recess | glazing 1.60 m behind the mapped line, head 3.40 m above the pavement, light floor, dark soffit and jambs | photographed, dimensions estimate |
| Dark band | from the vestibule head to 5.0 m above the base | photographed, size estimate |
| Upper glass | office-glazing panes at 1.5 m bars and 2.5 m transoms to 1.6 m below the 15 m wall top | photographed, module estimate |
| Sloping glass top | from 1.6 m below the wall top to 0.45 m above it, 2.40 m out over the pavement, double-sided, ribs at every bar, closed side cheeks | photographed, size estimate |
| Colours | dark `34383a`, metal `a7adb0`, soffit `3d4244`, floor `a19d95` | read by eye |

The interior glimpsed through the vestibule glass uses unbranded tiles from the existing
shop atlas. No signs, lettering, banners or tenant art are added.

### Dispatch point (production, `unity/Tools/Smichov/buildings.py`)

1. `import` beside `palace`: `from NovySmichov import entrance` (the Architecture folder is already on `sys.path`).
2. End of `Building.__init__`: `self.entrance = entrance.fit(self, record['id'])`.
3. First line inside `for face, grade, direction in self.regular_walls():` in `Building.bake()`:
   `if self.entrance and entrance.owns(self.entrance, face): face = entrance.scratch(face)`.
4. End of `Building.bake()`: `if self.entrance: entrance.build(self, sys.modules[__name__])`.

Step 3 keeps the generic drawing of the two edges running, so every seeded
stream advances as before, but sends it to throwaway batches. Unlike the
Palác Anděl hook, the mall's other 38 walls therefore keep their exact
windows. `check_entrance.py` applies these lines to one building object
and proves it: the baseline bake equals the integrated generic bake plus
the discarded triangles, triangle for triangle with colour and UV (20,970 kept, 716 discarded).

### Controls

| Control | Where | Check |
| --- | --- | --- |
| Depth | `SPEC['recess']`, `canopy_depth`, `wall_out`, `mullion_out` | below the glass top nothing is more than 0.12 m outside the footprint; the glass top reaches 2.465 m |
| Winding | `_quad` and `_tri` orient every custom face; `Wall.panel` and `ledge` for the rest | `Batch.export()` on every batch; all 74 triangles of the upper and vestibule glass face out; soffit faces down; floor faces up |
| Adjoining structures | the two faces meet on the corner bisector at every depth (`span`) | 0.000 m gap where the leaves meet; 0.000 m inside any other footprint; recess stays inside the mall |
| Occupied glass | the generic office windows, shop window and doors on these edges are discarded | no generic pane is left on either edge |
| Existing entrance | leaves meet straight behind node 4739515581 | 1.647 m behind it, within 0.15 m of the recess depth |
| Signs | generic sign panels discarded, none added | test: no sign tile in the layer |

## Anchors and clearances (task 178)

From `entrance-anchors.json`. Base 2.352 m, pavement at the node 2.303 m, wall top 17.352 m.

| Item | Value |
| --- | --- |
| Triangles added | 500 (716 generic triangles discarded) |
| Bounds | x −98.409…−88.087, y 0.983…17.862, z 11.937…17.119 |
| Nearest collision row, furniture | none within 8 m; nearest furniture is a waste basket 13.2 m away, then trees 13.7–17.3 m |
| Nearest pavement line / Plzeňská / tram track | 15.2 / 21.5 / 25.8 m from the mullion caps |
| Route centreline | 20.5 m |
| Glass-top lip seen from | pavement 48°, tram 30°, GT 39° above eye level |

Two service ways and a footway mapped through the footprint (the mall's
passage and parking levels, z 23–32) are left out of the clearances.

## Checks

```sh
python3 -I unity/Tools/Architecture/NovySmichov/check_entrance.py          # builds, asserts, prints OK
python3 -I unity/Tools/Architecture/NovySmichov/check_entrance.py --check  # entrance-anchors.json current
python3 -I -m unittest discover -s unity/Tools/Architecture/NovySmichov -p 'test_*.py'
```

Dependencies are those of `Smichov/buildings.py` (numpy, shapely 2.2, Pillow).
No Unity editor or player ran. Only offline rasters made with a painter's
algorithm were looked at, and they are not committed.

## Holds and next steps

- A dated view of the bay after 2009 would confirm it is unchanged. A view from inside the recess would replace the depth estimates.
- The long west front (−169.8, −8.8 → −116.4, −2.3) is the most visible part of the mall (61 sr·m) and still uses the generic grey render. The photographs show the dark ribbed cladding there, so it is the next candidate.
- The IPR 27 m top against the mapped 15 m is unresolved.

# The visible Anděl shopping street (tasks 263–265)

The production bakery now has one striped canopy over the known Plzeňská
bay and a continuous dark fascia on the corner. The fascia carries the
existing PEKÁRNA category sign. The estimates below record the earlier
survey and prototype. The production bake removes 12 sand panels, as
counted in the actual prior mesh after the corner joins.
[Production comparison](../../../../docs/unity/Andel-corner-shop.jpg)

The study covers the first 80 m of Plzeňská east of the Nový Smíchov
corner: game x −47 to +33 m, both sides. That is what a player sees
around the start: Plzeňská 232/4 and 23/2 on the north side, and the
Plzeňská front and glass corner of Zlatý Anděl on the south side. The
mall's own front, the synagogue and Palác Anděl lie west of the window and
have their own studies (`NovySmichov`, `PlzenskaLandmark`, `CornerStudy`).

## Files

| File | What it is |
| --- | --- |
| [survey.py](survey.py) → [survey.json](survey.json) | Street walls in the window, their distance to the drive line, today's awning panels per bay, and each OSM category point projected on its wall |
| [osm-points.json](osm-points.json) | OSM shop/amenity/entrance points read 2026-12-17, category tags only (names, brands and contacts dropped). © OpenStreetMap contributors, ODbL 1.0 |
| [sources.csv](sources.csv) | Every source with URL, capture date, access date, rights and uncertainty |
| [canopy.py](canopy.py) → [canopy.json](canopy.json), [canopy.obj](canopy.obj) | Prototype corner treatment: original geometry, checks, anchors and counts |
| [INTEGRATION.md](INTEGRATION.md) | Original `andel.mjs` proposal. The fitted geometry is in `andel-bays.json` |
| [test_shop_survey.py](test_shop_survey.py) | 14 regression tests, including OBJ winding |

## Cross-check: game against the records

**Walls in the window** (measured from the mapped outlines; facing cosine
≥ 0.3 towards the route):

| Wall | Length | Route s | Distance to drive line |
| --- | --- | --- | --- |
| 232/4 south front (35184401000471 edge 1) | 21.06 m | 34 m | 12.4 m |
| 23/2 south front (35184401000472 edge 7) | 20.10 m | 14 m | 12.1 m |
| Zlatý Anděl corner facets 28–31 | 1.1–2.2 m each | 0 | 15.3–16.6 m |
| Zlatý Anděl Plzeňská front (edge 32) | 27.65 m | 22 m | 21.1 m |
| Zlatý Anděl Stroupežnického corner (33, 34) | 1.8 m each | 37–38 m | 21.9–22.6 m |

**Tenants.** Every OSM category point inside the window lands on a wall
whose game bay already shows that category: the newsagent (node
10162084948) at U 22.1 on edge 32 (game TISK · NOVINY at 20.6–26.2), the
bakery (12053113534, 6.7 m inside the outline) near the PEKÁRNA bay, the
optician (12053169643) at the Stroupežnického corner, and the burger,
chicken and Asian restaurant points on 232/4 and 23/2 (eatery bays from
`Smichov/Plzenska`). No category mismatch was found. Banks, the bag shop
and the jewellery point lie east of x +33 m.

**Setbacks** were not compared: no source in hand gives a measured
storefront depth. The recesses in `andel-bays.json` stay estimates.

## Two visible mismatches

Both are at the Zlatý Anděl corner bakery, the shopfront a player sees
first on foot at the crossing and when driving back towards Anděl
(route s 60 → 26). Evidence: six Panoramax street-level pictures taken
2025-11-22 from the crossing (`px-*` in [sources.csv](sources.csv)),
CC BY-SA 4.0, viewed at 1280 px for proportions only. No pixels are saved,
traced or used as textures.

1. **Awning shape, colour and placement.** The game draws 13 separate
   sand-coloured (`e3d9c3`) 0.8 m panels, one per 1.35 m mullion module,
   on all seven bakery facets (edges 26–32). The pictures show no canopy
   on the facets facing the crossing. Canopies start just west of the
   Plzeňská column. They are dark with light vertical stripes and a
   valance, and each covers several mullion modules.
2. **Fascia round the corner.** The corner facets are `sign:false` in
   `andel-bays.json`, so the glass runs clear to the 4.19 m soffit. The
   pictures show a continuous dark fascia band over the glazing between the
   two columns, carrying the tenant's lettering.

**Which columns.** The pictures' azimuth metadata and the game's column
positions disagree by a roughly constant 24–31° in both pictures. The
*angle between* the two visible columns does agree: 17° and 20° in the
pictures (pixel offsets at the 72° field of view in the metadata), 19° and
23° in the game from the same capture points. Pairing the Nádražní column
(edge 25) instead gives 26° and 32°. I therefore read the left column as ring vertex 28 and the right column as
edge 32 U 4.6. This is an inference, not a measurement. It is the basis
of the placement below.

## The prototype

`canopy.py` builds, in the same wall/inset frame as `andel.mjs`:

* **One dark canopy** (`2e3336`, underside `1f2325`) on edge 32 from
  U 4.99 to 6.46: the open glass of the bakery bay west of the column. It
  springs at 2.96 m, falls 0.34 m over 0.90 m and has a 0.22 m valance.
  Wider spans would be split at 3.3 m.
* **Dark fascia** (`262b2e`, 2.98–3.40 m) on facets 28–31 and on edge 32
  from U 0 to 4.25. It sits 5 mm in front of the glass, behind the
  existing PEKÁRNA sign board. It carries no lettering.
* **Removes** all 13 sand panels. Edges 26 and 27 (Nádražní side of the
  corner column) get neither canopy nor fascia, because the pictures show
  no canopy there and their fascia is not legible.

Stripes are available (`--stripes`, alternate 0.25 m dark and light strips)
but off by default. Dark-and-white stripes are the tenant's own shop
styling. Whether to use a generic stripe is a design call for the
integrator.

| Check (canopy.json) | Result |
| --- | --- |
| Valance bottom above bay ground | 2.40 m (limit 2.30; door header 2.50–2.60) |
| Outer edge behind the mapped footprint line | 1.10 m (under the soffit) |
| Nearest column surface | 0.58 m (the U 4.6 column; 0 columns under the canopy) |
| Gap to the sign board above | 0.03 m |
| Driver leaving Anděl (s 0–60, ±50°) | not seen: the corner is behind |
| Driver returning to Anděl | seen from s 60 to 34, 14 samples, plan sight line clear |
| Panoramax capture points | seen from all three used (`px-afaac3b5`, `px-bdb7c225`, `px-65b0d3a0`) |
| Triangles | 22 (today 78). The JS recipe makes 24 |

All heights, depths, the span limit and the colours are estimates read
from the pictures or chosen for the game. Edge positions and lengths are
mapped. Visibility is a plan sight line test (outlines from
`buildings.json` minus the landmark's ten source ways, plus the landmark
ring, with the recessed bays' footprint lines treated as open soffit
edges). It does not model trees, poles or trams.

## Integration point

[INTEGRATION.md](INTEGRATION.md): pass `id` into `shopfront`, replace the
`if(bay.awning){…}` block (andel.mjs lines 347–356 at `fdf18c1`) with
`canopyRow(...)`, add the helper. Then rebake `Andel.bytes`. `canopy.obj`
(vertex colours, game metres) is a preview of the expected geometry.

## Checks

```sh
python3 -I unity/Tools/Architecture/ShopSurvey/survey.py --check
python3 -I unity/Tools/Architecture/ShopSurvey/canopy.py --check
python3 -I -m unittest discover -s unity/Tools/Architecture/ShopSurvey -p 'test_*.py'
```

Not run: no `andel.mjs` bake, no Unity editor or player, no rendered
before/after image.

## Unknowns

* The column identification (above).
* How far the canopies continue west. The pictures show three canopies
  west of the column; the bay plan has a pier at U 6.5–8.1 and a service
  shutter at 8.1–10.0. Changing those bays changes `andel-bays.json`
  (shared), so it is left for review.
* Commons answered HTTP 429 during this pass, so the 2005 Plzeňská and
  Štefánikova photograph was not viewed. No Commons file was used.

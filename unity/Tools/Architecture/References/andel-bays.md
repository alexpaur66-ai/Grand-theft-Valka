# Zlatý Anděl ground floor, bay by bay

This sheet backs [andel-bays.json](../andel-bays.json), which drives the
ground floor in [andel.mjs](../andel.mjs). It covers the visible bays from
the Stroupežnického corner along Plzeňská, around the glass corner and down
Nádražní past the E6 metro passage. Edge numbers index the base ring
(`levels[0].rings[0]`) of [andel.json](../andel.json). U runs along each
edge, left to right as seen from the street.

## What counts as evidence

- **Mapped**: edge lengths and positions come from the OSM footprint
  (© OpenStreetMap contributors, ODbL 1.0, via the Protomaps extract of
  2026-10-07). Tenant points come from an `api.openstreetmap.org` map call
  on 2026-12-16 (ODbL 1.0). Only the category of a tenant is used. A point
  placed inside the building marks a tenant somewhere near it, not a door.
- **Photographs**: seven Wikimedia Commons files from
  `open-data/commons/zlaty-andel-plzenska-files.csv` were viewed at 1280 px
  or smaller to read the order of openings and their rough proportions. No
  image was saved in the repository, traced or used as a texture. Commons
  has no direction field. Directions below are the author's words where
  given, otherwise inferred and marked so.
- **Estimate**: every height, mullion spacing, door width, recess depth and
  column position. They come from photograph proportions at unknown
  distance and lens, or are chosen for the game. None are measured.

| Key | Commons file | Author | Date | Direction | Licence | Used for |
| --- | --- | --- | --- | --- | --- | --- |
| c11 | [Praha, Smíchov, Plzeňská 344.jpg](https://commons.wikimedia.org/wiki/File:Praha,_Smíchov,_Plzeňská_344.jpg) | PatrikPaprika | 2013-05-28 | not stated; corner seen from the crossing (inferred) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0) | glazing set back under the glass corner, two round columns, awnings, clerestory |
| c5 | [Smíchov, Nádražní, Zlatý Anděl.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Nádražní,_Zlatý_Anděl.jpg) | ŠJů | April, year cut in the metadata | not stated; looking north along Nádražní (inferred) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | colonnade of round columns, shopfronts behind it, steps by the metro |
| c4 | [Smíchov, Zlatý Anděl, vstup do stanice metra Anděl (01).jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Zlatý_Anděl,_vstup_do_stanice_metra_Anděl_(01).jpg) | ŠJů | April, year cut in the metadata | not stated | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | yellow band above the metro doors, mullion grid, transom, glazed doors |
| c6 | [Praha Smichov Bozdechova 2 Pasaz Zlaty Andel.jpg](https://commons.wikimedia.org/wiki/File:Praha_Smichov_Bozdechova_2_Pasaz_Zlaty_Andel.jpg) | JiriMatejicek | 2022-06-26 | facing the Bozděchova entrance | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0) | sliding door pairs, transom height, corrugated grey cladding |
| c7 | [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg) | Martin2035 | 2020-02-08 | "viewed from southeast" (author) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | blue-hour light under the corner soffit |
| c8 | [Smíchov, Plzeňská, synagoga a Zlatý Anděl, zastávka Anděl.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_synagoga_a_Zlatý_Anděl,_zastávka_Anděl.jpg) | ŠJů | 7 September (2015 per view-references.csv) | not stated; Plzeňská from the west (inferred) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | continuous dark fascia over the Plzeňská shopfronts |
| v2/v3 | [Zlatý Anděl 20251110 154918.jpg](https://commons.wikimedia.org/wiki/File:Zlatý_Anděl_20251110_154918.jpg), 154920 | Pražan2024 | 2025-11-10 | not stated | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | viewed; shows the southern Nádražní block, not the bays below |

Credit for reuse of the files themselves: author, file page and licence as
listed. This model reuses no pixels from them, so no adapted material is
distributed. The Commons file page is the authority on each licence.

## Bays

Kinds: **shop** (broad glazing with an interior room), **door** (narrow
office door), **lobby** (deep office entrance), **service** (roller
shutter, no public entrance implied), **pier** (solid clad wall),
**metro** (E6). Widths are the U spans, measured along the mapped edge.
Recess is the set-back of the glass behind the footprint.

| Edge | Street | U from–to (m) | Kind | Lettering | Recess (m) | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 33 | Stroupežnického corner | 0–1.82 | shop | none (OPTIKA continues) | 0.35 | footprint | estimate |
| 34 | Stroupežnického corner | 0–1.77 | shop | none | 0.35 | footprint | estimate |
| 35 | Stroupežnického corner | 0–2.71 | shop | none | 0.35 | footprint | estimate |
| 0 | Stroupežnického | 0–6.0, 6.0–7.4, 7.4–13.47 | shop, service, shop | Jasný zrak, —, doma | 0.35 | OSM optician node 12053169643 (opening hours checked 2025-02-12) near U 1.6 | estimate |
| 32 | Plzeňská | 0–6.5 | shop with one striped canopy at U 4.99–6.46 | Zrnko | 2.0 | OSM bakery node 12053113534 near U 2 (no check date); c11; ShopSurvey | estimate |
| 32 | Plzeňská | 6.5–8.1, 8.1–10.0 | pier, service | — | 0, 0.25 | c11 grey panel, c6 cladding | estimate |
| 32 | Plzeňská | 10.0–16.6 | lobby, house numbers 344/1 | ZLATÝ ANDĚL title kept | lobby | OSM address node 296725344 (Plzeňská 344/1) at U 11.4 | estimate |
| 32 | Plzeňská | 16.6–20.6 | shop | Mobil Hned | 0.35 | c8 | estimate |
| 32 | Plzeňská | 20.6–26.2 | shop | Trafika 24 | 0.35 | OSM newsagent node 10162084948 (checked 2024-12-23) at U 22.1 | estimate |
| 32 | Plzeňská | 26.2–27.65 | pier | — | 0 | c8 | estimate |
| 31 | glass corner | 0–1.73 | shop, part of the corner room | none | 2.0 | c11 | estimate |
| 30 | glass corner | 0–1.21 | shop | none | 2.0 | c11 | estimate |
| 29 | glass corner | 0–1.12 | shop | none | 2.0 | c11 | estimate |
| 28 | glass corner | 0–2.17 | shop; column on its south end | none | 2.0 | c11 | estimate |
| 27 | glass corner | 0–2.18 | shop | none | 2.0 | c11 | estimate |
| 26 | Nádražní | 0–4.6 | shop | none | 2.0 | c11, c7 | estimate |
| 25 | Nádražní | 0–7.28 | shop; column at U 3.6 | Mobil Hned | 1.6 | c7 | estimate |
| 24 | Nádražní notch | 0–4.48 | pier | — | 0 | footprint | estimate |
| 23 | Nádražní notch | 0–4.84 | lobby, house numbers 344/27 | — | lobby | OSM address node 2822798318 (Nádražní 344/27), insurance office node 12516792356 | estimate |
| 22 | Nádražní notch | 0–3.45 | pier | — | 0 | footprint | estimate |
| 21 | Nádražní | 0–9.6 | shop | Sýkorka | 1.6 | OSM convenience node 995953415 (checked 2026-09-29) at U 4.3; c5 | estimate |
| 21 | Nádražní | 9.6–11.0 | service | — | 1.6 | c5 | estimate |
| 21 | Nádražní | 11.0–17.4 | shop | vlna | 1.6 | OSM clothes node 4988974321 at U 14.8; c5 | estimate |
| 21 | Nádražní | 17.4–19.6 | door, house numbers 344/25 | — | 1.6 | OSM address node 296842873 (Nádražní 344/25) at U 16.7 | estimate |
| 21 | Nádražní | 19.6–33.6 | shop | pěna | 1.6 | OSM chemist node 338836219 (checked 2026-09-29) at U 27.6; c5 | estimate |
| 21 | Nádražní | 33.6–36.71 | pier | — | 0 | c5 | estimate |
| 21 | Nádražní | columns at U 2.5, 8.9, 15.3, 21.7, 28.1 | column | — | — | c5 (estimated pitch, omit the post inside the solid pier) | estimate |
| 20 | Nádražní return | 0–5.65 | pier | — | 0 | footprint | estimate |
| 19 | Nádražní | 0–0.6, 0.6–11.53 | pier, shop with yellow band | Pizza Patro | 0.35 | OSM restaurant node 995953390 on level 1; c4 band | estimate |
| 18 | Nádražní | 0–1.93 | pier | — | 0 | footprint | estimate |
| 17 | Nádražní, E6 | 0–5.96 | metro passage, unchanged | B Anděl E6 | 11.97 | OSM entrance node 3779187897 (E6, ref U1040S1E6); c4 | mapped position, estimated depth |
| 16 | Nádražní | 0–8.0, 8.0–9.4, 9.4–20.78 | shop, service, shop | Lípa banka, —, Krok | 0.35 | OSM bank node 287757496 near the south end | estimate |
| 12 | Nádražní | 0–3.2, 3.2–15.0, 15.0–16.4, 16.4–29.4, 29.4–30.4, 30.4–38.4, 38.4–39.4, 39.4–50.0, 50.0–58.0, 58.0–69.6 | pier, shop, pier, shop, pier, shop, pier, shop, lobby (no house number), pier | —, Řízkárna, —, Křupka, —, Lípa banka, —, Grilovna, —, — | 0, 0.35, 0, 0.35, 0, 0.35, 0, 0.35, lobby, 0 | OSM restaurant node 13435954548 at U 9.3, fast_food nodes 12445455750 at U 24.6 and 12445455749 at U 44.4, bank node 287757494 at U 34.3, office node 10996704397 at U 55.9 (api.openstreetmap.org nodes call 2026-12-19); E7 stair node 4789030269 lies 9.4 m out on the pavement; details in NadrazniRow/ | estimate |
| 6 | Stroupežnického | 0–6.1, 6.1–12.25 | shop, shop | doma, ULICE | 0.35 | footprint only | estimate |
| 7 | Stroupežnického | 0–8.0, 8.0–9.4, 9.4–16.0, 16.0–23.81 | shop, service, shop, shop | Krok, —, Mobil Hned, ULICE | 0.35 | footprint only | estimate |

Edges 6 and 7 face Stroupežnického, out of view from Plzeňská. They use
the same kit with fictional fascias and have no tenant evidence.

Shared dimensions, all estimates: soffit and glazing head 4.19 m above the
local grade, transom 2.60–2.68 m, mullions about 1.35 m apart, kick plate
0.30 m, sliding door pairs 1.8–2.1 m, fascia boxes 0.56 m tall (0.70 m on
bays wider than 6 m, 0.58 m above the metro band, 0.46 m on the bakery
fascia), columns 0.54 m in
diameter, rooms 2.6 m deep (1.3 m behind the narrow corner facets).

The canopy springs at 2.96 m and projects 0.90 m from the glazing. Its
valance clears the sampled pavement by over 2.30 m. A 0.54 m fascia follows
the glass corner and carries the bakery's fascia box. The bay and columns retain
their original estimates. [Bakery survey and source records](../ShopSurvey/README.md)

## Lettering and display art

Each shop has a lit fascia box with a simple mark, a shop name and a
category line, drawn in DejaVu Sans Bold. **Every shop name is fictional**,
made up for the game (studio packet 7, 2026-12-19) so the street reads as
present day. None is a real tenant, and no brand name, logo, livery or
typeface was copied. The category follows the OSM tenant where one is
mapped; where the tenant is unknown, the category is a design choice.

| Shop | Fictional name | Category line | Category from |
| --- | --- | --- | --- |
| 0 | Zrnko | PEKÁRNA · KÁVA | OSM bakery 12053113534 |
| 1 | Trafika 24 | NOVINY · KÁVA · JÍZDENKY | OSM newsagent 10162084948 |
| 2 | Jasný zrak | OPTIKA | OSM optician 12053169643 |
| 3 | Sýkorka | POTRAVINY | OSM convenience 995953415 |
| 4 | vlna | MÓDA | OSM clothes 4988974321 |
| 5 | pěna | DROGERIE | OSM chemist 338836219 |
| 6 | Pizza Patro | PIZZERIE · 1. PATRO | OSM restaurant 995953390 (italian, level 1) |
| 7 | Mobil Hned | SERVIS · PŘÍSLUŠENSTVÍ | design, tenant unknown |
| 8 | Krok | OBUV · TENISKY | design, tenant unknown |
| 9 | Lípa banka | BANKA · BANKOMAT | OSM bank 287757496; the cash machine is design |
| 10 | doma | BYTOVÉ DOPLŇKY | design, tenant unknown |
| 11 | ULICE | STREETWEAR | design, tenant unknown |
| 12 | Řízkárna | ČESKÁ · RAKOUSKÁ KUCHYNĚ | OSM restaurant 13435954548 (austrian;czech) |
| 13 | Křupka | KUŘE · TAKE-AWAY | OSM fast_food 12445455750 (chicken, takeaway) |
| 14 | Grilovna | BULKY · TAKE-AWAY | OSM fast_food 12445455749 (burger, takeaway) |

OSM categories were re-read from an `api.openstreetmap.org` map call on
2026-12-19 (ODbL 1.0); the tenant categories at these bays had not changed
since 2026-12-16. Shops 7, 8, 10 and 11 replace the old OBCHOD and PRODEJNA
boards, which marked bays whose tenant is
unknown. Back walls, goods and fittings are new drawings. They do not
depict any real shop interior. Present-day set dressing (2026-12-19): neutral
LED downlights, white window ledges, a phone-accessory wall and repair
counter, a bank screen wall with two cash machines, a drinks fridge at the
newsagent and a pizza menu board. All of it is design, not observed.

The bakery shares one back-wall illustration across its five short facets.
The Nádražní drugstore uses a painted aisle behind the sliding doors,
projecting shelf edges, two hanging botanical prints and stepped groups of
bottles and cartons. These are original set dressing. The shelf art, aisle
and prints share tile 5 in the existing AndelShops atlas. The room shading
and dimmer spill on the paving account for the warm light applied to the
entire upper portion of this sheet at blue hour.

Shops 12 to 14 (Nádražní south frontage, edge 12, packet W5) have no
back-wall tile of their own: they borrow the dining wall of shop 6 and carry
their lettering in a 512 px strip added to the right of the sheet, which is
now 2560 by 2048 px. No existing row of the sheet moved, so the shader's
V threshold for interior light is unchanged. Edge 12 has no mapped house
number, so its office door (lobby, `plaque: null`) draws no plaque. The
Bays table was prepared in [NadrazniRow](../NadrazniRow/README.md).

## Opposite Plzeňská row (report only, not changed here)

The north side of Plzeňská across from the corner is generated by
`unity/Tools/Smichov/buildings.py` (owned elsewhere). Compared with OSM on
2026-12-16:

- Plzeňská 23/2 and 232/4 (buildings 35184401000472 and 35184401000471 in
  `buildings.json`) carry fast-food and restaurant tenant points in OSM:
  nodes 317864100, 317864098 and 11516194339 (the last checked
  2026-09-04). The game shows **Galerie** and **Cukrárna** displays there
  (a tram print and cakes). The categories do not match.
- c7 (2020) shows the same beige block with a lit ground floor and a wide
  fascia. The game's arched shop windows on that building are an
  interpretation; no evidence for arches was found in the viewed files.
- Heights agree: OSM gives 6 levels for ways 28911639 and 28911640, the
  game uses 20 m.

Suggested fix for the owner of that file: neutral category lettering
(for example RESTAURACE) and food-service displays, or keep the current
art and record it as fictional.

## Upper floors beside the glass corner

Rows 5 and 6 of the Anděl photo-mismatch table (studio wave 2, packet W4)
say the blocks behind the glass corner are clad, not glazed. `cladding()`
in [andel.mjs](../andel.mjs) now draws every upper-floor face outside the
rounded glass corner (`crest` frames) in that style.

| What | Game | Source | Status |
| --- | --- | --- | --- |
| Which faces | Nádražní faces south of the corner (edges 21, 19, 16 at 11 m; the long east face at 14–17 m; the east face of `rings[1]`, the Nádražní wing), plus the south and courtyard faces | c7 (author: "viewed from southeast") and c11 show grey cladding left of the glass, that is south along Nádražní; the table's "west block" label is read as this block | inferred from layout |
| West return facing Stroupežnického | earlier glass grid kept | c8 shows the Plzeňská glass running to the synagogue; no dated photo shows this face | unchanged, unknown |
| South and courtyard faces | same cladding, no trays | no photo | design |
| Cladding | light grey 0xc0c5c4 with horizontal ribs every 0.115 m and a light floor line | c7, c11 | colour and rib pitch estimated |
| Ribbon windows | one band per storey, sill 0.95 m above the floor, head 0.42 m below the next, panes about 1.3 m, silver frames | c11 | estimate |
| Faces under 5 m | blank ribbed cladding | c7 (windowless ribbed pier beside the corner) | estimate |
| Balcony trays | dark slab 1.25 m deep with a louvred front 1.08 m high, about 8.6 m long, staggered storey to storey, only on east (Nádražní) faces at least 9 m long and from the second office storey up | c11, row 6 ("stepped dark balcony terraces") | count, spacing and depth are design |

Not changed: storey count (row 7 counts about 8 window rows on the long
Nádražní block by eye; the game keeps 6 tiers to 23 m), the crown and the
corner glass. The corner keeps its random sequence, so its glass is
byte-identical to the earlier bake.

## Limits

- Collision follows the recessed fronts on edges 21 and 25–32, including
  the columns. The shops and E6 metro passage remain exterior scenery.
- No door position is mapped in OSM along these edges. Door positions are
  chosen to sit near the tenant points and away from columns.
- The shop sequence south of E6 (edge 16) and on Stroupežnického has no
  photographic evidence.

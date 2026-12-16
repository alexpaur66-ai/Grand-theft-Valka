# Plzeňská 232/4 and 23/2 · eatery frontages

From the starting crossing at Anděl, look north across the tram stop. The two six-storey blocks between Štefánikova and Nový Smíchov now show food service behind flat graphite glazing: a lettered **RESTAURACE** and two **BISTRO** fascias, plain fascias elsewhere, and three shallow rooms behind the glass (a window bar with stools, an espresso counter with illustrated menus, and dining tables with chairs). The earlier **Galerie** print and **Cukrárna** cakes are gone. The upper façades, footprints, grade, doors, thresholds, paths and collision are unchanged.

## Which sides face the driver

| Game id | OSM way | Address (OSM point) | Side towards Plzeňská | Other sides |
| --- | --- | --- | --- | --- |
| 35184401000471 | [28911639](https://www.openstreetmap.org/way/28911639) | 232/4 | south edge, 21.06 m, from (−44.77, 13.44) to (−23.84, 15.73) | west 17.0 m and north: courtyards and neighbours, grade 1 |
| 35184401000472 | [28911640](https://www.openstreetmap.org/way/28911640) | 23/2 | south edge, 20.10 m, from (−23.84, 15.73) to (−3.87, 18.03) | east 16.6 m towards Štefánikova (pedestrian), north: courtyard |

Game id = 2⁴⁵ + OSM way id. Coordinates are game metres (+X east, +Z north) from the mapped outline. The route leaves Anděl heading west along Plzeňská about 12 m south of both buildings. Only the south edges face the driver (`visible()` grade 2, direction 1.00). The east edge of 23/2 also appears at a shallow angle from the starting lane. It fills almost 6° of the view at (3, 1.5). The 2020 photo below shows glazing on that corner as well. The [Štefánikova return](#štefánikova-return-of-232-tasks-6264) continues the front round it.

## Evidence

OSM (© OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)), read from api.openstreetmap.org on 2026-12-16:

- Way 28911639: `building=residential`, `building:levels=6`, `building:flats=15`, `source=cuzk:ruian`. Version 8 of 2021-03-09; history from 2008-12-10.
- Way 28911640: `building=residential`, `building:levels=6`, `building:flats=14`, `source=cuzk:ruian`. Version 7 of 2022-12-30; history from 2008-12-10.
- Node 317864098, `amenity=fast_food`, `cuisine=burger`, addr 232/4, version 16 of 2026-05-29. Projected to U ≈ 8.2 m on the 232/4 south edge, 2.6 m inside.
- Node 317864100, `amenity=fast_food`, `cuisine=chicken`, addr 23/2, version 14 of 2026-05-29. U ≈ 15.1 m on the 23/2 edge.
- Node 11516194339, `amenity=restaurant`, `cuisine=asian`, addr **232/4**, `check_date=2026-09-04`. Its point lies inside 23/2 at U ≈ 5.5 m. The address and the position disagree. Treated as a restaurant near the shared party wall.
- No other shop or amenity point falls inside either outline. All three points carry brand or tenant names. None is used.

Wikimedia Commons, viewed at 1280 px for proportions only. No pixels are saved, traced or embedded:

| File | Author | Date | Licence | What it shows here |
| --- | --- | --- | --- | --- |
| [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg) | Martin2035 | 2020-02-08 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | 23/2 from the south-east at dusk: plain beige render, rectangular windows, corner balconies, a ground floor of flat full-height glazing with lit interiors under a continuous dark fascia, also around the Štefánikova corner. No arches or awnings. |
| [Plzeňská, Anděl, v noci.jpg](https://commons.wikimedia.org/wiki/File:Plzeňská,_Anděl,_v_noci.jpg) | ŠJů | 2016-11-21 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Looking east past Nový Smíchov at night: the 232/4 ground floor lit, at a distance. |

Both files come from a prior metadata list kept outside the repository in the project's shared open-data folder (`commons/zlaty-andel-plzenska-files.csv`, fetched 2026-12-16 from *Category:Zlatý Anděl (Prague)* and *Category:Anděl (tram stop, Plzeňská)*, 61 files). Neither category is about these two buildings, and no category for them was looked up further. Commons answered HTTP 429 for *Tram in Prag.jpg* (Plzeňská and Štefánikova corner, 2004) and *Smíchov, Plzeňská, zastávka Anděl, pohled k Lidické.jpg* (2015) during this pass, so they were not viewed.

## What is measured, estimated or invented

| Item | Status |
| --- | --- |
| Outlines, edge lengths, which edge faces the route | measured (OSM outline, game projection) |
| Food service in both ground floors | mapped (three OSM points, dated above) |
| Tenant extents along each edge | **estimate**: points are ±3 m and no unit boundaries are mapped |
| Sign per bay | **estimate**. Each mapped food-service point gets one lettered fascia near a seeded door. Other bays stay plain |
| Flat glazing, dark fascia, dark ground-floor cladding | photographed (2020), colour approximate |
| Room contents, furniture, lamps, artwork, menu boards | **invented**, generic, no text, logos or liveries |
| Bay widths, door positions, case positions | unchanged seeded layout, not surveyed |

Bay table in `buildings.py` (`EATERIES`), U from the west end of each south edge:

| Building | Bay U (m) | Glazing | Fascia | Case |
| --- | --- | --- | --- | --- |
| 232/4 | 0.47–3.34 · 3.34–6.22 | dining (tile 8) | plain | – |
| 232/4 | 9.09–11.96 | dining | **BISTRO** (burger point at 8.2) | – |
| 232/4 | 11.96–20.59 (three bays) | dining | plain | – |
| 23/2 | 0.47–3.21 | dining | **RESTAURACE** (restaurant point at 5.5) | – |
| 23/2 | 3.21–5.94 | dining | plain | – |
| 23/2 | 8.68–11.42 | – | plain | window bar and stools |
| 23/2 | 11.42–14.16 | – | **BISTRO** (chicken point at 15.1) | service counter, menu boards |
| 23/2 | 14.16–16.89 | – | plain | two tables, four chairs |
| 23/2 | 16.89–19.63 | dining | plain | – |

`BISTRO` is the closest generic food category already in the sign atlas. Its red ground is the existing tile colour, not a brand reference. The non-shop bays (a door between 6 and 9 m on each edge) keep their existing doors.

## At pavement height

The true 3D windows use pendant lamps, oak wall panels and a level floor 7 cm above each bay datum. The plinth clears the highest pavement incursion of 4.2 cm beneath the dining room. All stools, plinths and chair legs reach the floor. Look for breakfast at the window, the twin-group espresso machine, takeaway cups and food tray, and four chairs with place settings and a potted plant. These details are original. They use the existing display and glass materials.

## Bounds and generated files

Changed geometry lies inside x −47.32…−3.80, y −0.44…22.36, z 13.12…34.38 m (both buildings' full bounds; the edit is limited to the south ground floor, y < 4.9 m above the bay ground). The rooms reach 2.4 m behind the façade and stay inside the outline, apart from the 5 cm lining that meets the glass behind the 5.5 cm surround.

Generated: `unity/Assets/PragueDrive/Resources/Smichov/Houses.bytes` only (601,680 triangles at integration, previously 602,740). `FacadeBays.png`, `FacadeLime.png`, `RoofTile.jpg` and every `.meta` are unchanged. No collision, street, ground, route, Domovy or Architecture file is touched.

## Checks

```sh
python3 unity/Tools/Smichov/buildings.py                       # bake
python3 unity/Tools/Smichov/buildings.py --check               # rebuild in temp storage, byte compare all four outputs
python3 unity/Tools/Smichov/Plzenska/check_plzenska.py
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
python3 unity/Tools/Smichov/check_showcases.py
python3 unity/Tools/Smichov/Plzenska/views.py --chromium /path/to/chrome
```

`check_plzenska.py` bakes the district with and without the eatery table. Both frontages must change, all other footprints must match, and the two buildings must keep their random streams and entrances. The check also verifies the atlas bytes.

For the historical comparison, run `check_plzenska.py --base a161114` at revision `b56a979`. It loads the earlier generator only after checking its SHA-256. That comparison found exactly two changes among 631 footprints and confirmed every atlas cell stayed identical. Starting at `d45bedb`, comparing to `a161114` also finds two unrelated hillside outbuildings and rightly fails the two-house limit. Use the default comparison on current work.

[Day](views/plzenska-day.jpg) and [blue hour](views/plzenska-night.jpg) sheets pair the base (left) with this bake (right) from two GT-eye and two kerb positions. They are offline Three.js renders in Chromium (SwiftShader), not Unity captures. The blue hour pass reproduces the shop-pane, fascia and lamp terms of `PragueSurface.Interior()` only.

## Štefánikova return of 23/2 (tasks 62–64)

Walk from the starting crossing to the Štefánikova crossing, or stand on the Štefánikova pavement, and look west. The flat graphite glazing, dark cladding and fascia of 23/2 now turn the corner and run along the whole east wall to the neighbour. The plinth, belt courses, frieze, cornice, corner pilaster and quoins of the front continue round the return, with short blocks that close the outside angle. Three stacked balconies sit in the first bay of the return, next to the corner. The whole block is rendered in a warmer beige. From Plzeňská the return is edge-on or turned away, so only the balcony ends and the corner pier read from the lane.

### Evidence

Both Commons files were viewed at 1280 px on 2026-12-16 for proportions only. No pixels are saved, traced or embedded.

| File | Author, date, licence | What it supports here |
| --- | --- | --- |
| [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg) | Martin2035, 2020-02-08, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Taken from the east, across the junction. Both walls of 23/2 at dusk: lit full-height glazing under a continuous dark fascia along the whole visible return, plain render without ornament, rectangular windows, and three balconies stacked in the return bay next to the corner on the 2nd, 3rd and 4th floors above the shops. Their slabs reach slightly past the corner. Above them the real block has a fifth full floor with a long balcony along the return and a set-back top floor with a terrace rail. |
| [Smíchov, Plzeňská, zastávka Anděl, pohled k Lidické.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_zastávka_Anděl,_pohled_k_Lidické.jpg) | ŠJů, 2015-09-07, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Overcast. The left edge shows a warm beige-tan render, dark window frames and stacked balconies with thin steel rails at a corner. Read as 23/2 from the west, but the frame is too tight to confirm the building. Used only as a second colour reference. |

*Tram in Prag.jpg* (2004, the corner from Plzeňská) still answered HTTP 429 after repeated tries 8 s to 150 s apart and was not viewed. The photographs show tenant lettering, a lit strip on the fascia and an advertising screen on the return. None of them is reproduced.

### Sight lines

`stefanikova.py` checks each wall in plan, every 0.25 m, against all mapped footprints. The lane rows use the GT driver's eye from `Survey/Views`. The other rows are 1.6 m above the pavement. Trees and the tram shelter do not block a line and are only counted. U runs from the west end of the front, and from the corner northwards on the return.

| Viewpoint | Eye (x, y, z) | Plzeňská front, U 0–20.10 | Štefánikova return, U 0–16.56 |
| --- | --- | --- | --- |
| lane, GT eye at 0 m | −0.1, 1.10, −0.3 | 0–20.1 m (100 %, 44°, 1 tree) | edge-on |
| lane, GT eye at 5, 10, 15, 20, 30 m | | 100 %, 38–76° | – |
| Plzeňská zebra, north kerb / middle / south kerb | −1.9…−1.2, 1.64, 4.8…−8.0 | 100 %, 37–54° | – |
| tram stop U1040Z1 (Anděl) | −15.1, 1.72, −8.7 | 100 %, 42°, 1 tree | – |
| Štefánikova crossing, west end | 5.3, 1.64, 11.1 | 100 %, 27° | 0–16.6 m (100 %, 25°) |
| Štefánikova crossing, middle | 11.7, 1.68, 12.0 | 100 %, 15° | 0–16.6 m (100 %, 28°) |
| Štefánikova crossing, east end | 18.0, 1.70, 12.9 | 100 %, 9° | 0–16.6 m (100 %, 27°, 1 tree) |
| Štefánikova pavement, 18.6 m north | 1.3, 1.75, 18.6 | edge-on | 0–16.6 m (100 %, 67°) |
| Štefánikova pavement by the north corner | 2.8, 2.16, 31.5 | – | 0–16.6 m (100 %, 79°) |

The return faces east-north-east, so its plane passes in front of the lane, the zebra and the tram stop: from there it is never seen face-on. It is seen in full from the Štefánikova crossing and pavement, which are therefore the views to judge it by. Neighbour 35184401000473 (11 m) abuts its north end and projects 7.5 m further east.

### What is measured, photographed or estimated

| Item | Status |
| --- | --- |
| Return outline, 16.56 m from (−3.87, 18.03) to (−6.94, 34.31) | measured (OSM outline, game projection) |
| Glazing and dark fascia along the whole return | photographed (2020). Six 2.60 m bays from U 0.47 to 16.09 m are an **estimate** that mirrors the front's 0.47 m corner pier. No new entrance: none is mapped and the photo cannot show one through the crowd |
| Three balconies in the first return bay, floors 2–4 | photographed (2020). The game has four upper rows below the eaves, the photo five plus a set-back attic, so the rows are matched by position: all upper floors except the first. The 0.75 m depth and the 0.35 m reach past the corner are **estimates**. Their windows become balcony doors in the same openings |
| Beige render `d3b9a2` on both walls | photographed, colour **approximate** (overcast 2015 and dusk 2020; neither is calibrated). Replaces the seeded grey-beige `d4cbb9` |
| Belt courses, frieze, cornice, corner pilaster and quoins on the return | continue the game's existing front. Neither photo shows this ornament, which stays the interpretation noted in #112 |
| Upper window rhythm on the return, the fifth floor, the long top balcony, the set-back attic and the flat roof | photographed, **not modelled**. They would change the seeded bays, storeys and roof shared with the front |

### Generator

The `RETURN` table in `buildings.py` names the glazing span, the balcony floors, the overhang and the render for this one id. It acts only together with the eatery table, so the plain bake in `check_plzenska.py` is unaffected. The return keeps its seeded grade for `windows()`, so no random number, bay, door, threshold, path or collision changes. `exterior()` draws the return at the front's finish and `stefanikova_return()` adds the glazing through `modern_front()` with no door and no random stream. The existing shop tile 8 and lime texture are reused. No atlas cell, shop room, glass pane or print changes.

The geometry changes only on this footprint: +2,402 triangles (601,690 → 604,092 in Houses on 9807f92), six fewer ground-floor windows and three more balconies. Added parts stay outside the outline (beyond the 6 cm lining), touch no neighbour and lie within x −6.94…−3.07, y −0.44…16.74, z 17.69…34.35 m.

### Rebake and checks

The installed `Houses.bytes` includes the six bays and three balconies. The corner is slightly off square. The ledges now meet the adjoining face, and each projecting balcony has a return on its slab and handrail. The tests check these surfaces from a pedestrian's eye on Plzeňská.

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only          # Houses.bytes only, 604,092 triangles on 9807f92
python3 unity/Tools/Smichov/buildings.py --check --mesh-only  # byte compare
python3 unity/Tools/Smichov/Plzenska/stefanikova.py           # sight lines and façade audit, prints OK
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
python3 unity/Tools/Smichov/Plzenska/check_plzenska.py
python3 unity/Tools/Smichov/Plzenska/return_views.py --before 9807f92 --chromium /path/to/chrome
```

Use `--mesh-only` for this change. The three textures `FacadeBays.png`, `FacadeLime.png` and `RoofTile.jpg` remain unchanged.

[Day](views/stefanikova-day.jpg) and [blue hour](views/stefanikova-dusk.jpg) show the initial proposal in an offline Three.js viewer. They compare `9807f92` on the left with `3e4bd4f` on the right, before the ledge fixes. The views cover the lane, tram stop, crossings and pavement. The [updated street](../../../../docs/unity/Stefanikova-corner.jpg) and [evening crossing](../../../../docs/unity/Stefanikova-evening.jpg) use the baked game assets and shader in an offline Vulkan render. The six side bays currently reuse two flat dining panels. The more detailed interiors face Plzeňská.

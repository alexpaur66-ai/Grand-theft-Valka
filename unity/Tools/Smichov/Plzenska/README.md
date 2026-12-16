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

Walk from the starting crossing to the Štefánikova crossing, or stand on the Štefánikova pavement, and look west. The flat graphite glazing, dark cladding and fascia of 23/2 now turn the corner and run along the whole east wall to the neighbour. The plinth, belt courses, frieze, cornice, corner pilaster and quoins of the front continue round the return, with short blocks that close the outside angle. Three stacked balconies, first placed in the first bay of the return, now sit in the east bay of the Plzeňská front beside the corner ([tasks 83–85](#stacked-balconies-on-the-plzeňská-face-tasks-8385)). The whole block is rendered in a warmer beige. From Plzeňská the return is edge-on or turned away, so only the corner pier reads from the lane.

### Evidence

Both Commons files were viewed at 1280 px on 2026-12-16 for proportions only. No pixels are saved, traced or embedded.

| File | Author, date, licence | What it supports here |
| --- | --- | --- |
| [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg) | Martin2035, 2020-02-08, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Taken from the east, across the junction. Both walls of 23/2 at dusk: lit full-height glazing under a continuous dark fascia along the whole visible return, plain render without ornament, rectangular windows, and three balconies stacked next to the corner on the 2nd, 3rd and 4th floors above the shops. *Corrected in tasks 83–85:* a closer reading puts them on the Plzeňská face, in its east bay, ending short of the corner. Above them the real block has a fifth full floor with a long balcony along the return and a set-back top floor with a terrace rail. |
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
| Three balconies, floors 2–4 | photographed (2020). The game has four upper rows below the eaves, the photo five plus a set-back attic, so the rows are matched by position: all upper floors except the first. The 0.75 m depth is an **estimate**. Their windows become balcony doors in the same openings. Moved from the first return bay to the east bay of the front in [tasks 83–85](#stacked-balconies-on-the-plzeňská-face-tasks-8385) |
| Beige render `d3b9a2` on both walls | photographed, colour **approximate** (overcast 2015 and dusk 2020; neither is calibrated). Replaces the seeded grey-beige `d4cbb9` |
| Belt courses, frieze, cornice, corner pilaster and quoins on the return | continue the game's existing front. Neither photo shows this ornament, which stays the interpretation noted in #112 |
| Upper window rhythm on the return, the fifth floor, the long top balcony, the set-back attic and the flat roof | photographed. Modelled since tasks 65–67 by the [upper shell](#upper-shell-of-232-tasks-6567), which also removes this ornament above the first-floor belt |

### Generator

The `RETURN` table in `buildings.py` names the glazing span, the balcony floors, the bay of the stack (`stack`, the last front bay), its clearance from the corner (`corner`) and the render for this one id. It acts only together with the eatery table, so the plain bake in `check_plzenska.py` is unaffected. The return keeps its seeded grade for `windows()`, so no random number, bay, door, threshold, path or collision changes. `exterior()` draws the return at the front's finish and `stefanikova_return()` adds the glazing through `modern_front()` with no door and no random stream. The existing shop tile 8 and lime texture are reused. The original Plzeňská rooms, glass panes, prints and atlas cells stay unchanged.

The original exterior pass added 2,402 triangles to this footprint (601,690 → 604,092 in Houses on 9807f92). It replaced six ground-floor windows and added three balconies. Those exterior details stay outside the outline (beyond the 6 cm lining), touch no neighbour and lie within x −6.94…−3.07, y −0.44…16.74, z 17.69…34.35 m.

### Dining bays on Štefánikova

The photographs support the corner glazing. The interiors are original interpretations. From Plzeňská northwards, look for a host stand and palm, an upholstered booth, a shade, a drinks bar, a second shade and a coffee table. The four furnished rooms use the existing 2.4 m depth, warm vertex lighting and separate glass. The two shallower panels retain the original printed glazing behind fabric shades. The exterior entrance and BISTRO sign remain on Plzeňská.

The four rooms and two shades add 5,618 triangles. The floor plinth clears the highest pavement point by 28 mm. The corner room stays 76 cm from the nearest front room. The façade audit runs with `dining=False` to preserve the original comparison. `test_side_dining.py` compares that exterior with the full bake, checks the glazing and fits the floors against the installed PG01 triangles.

### Rebake and checks

The exterior includes the six bays and three balconies. The corner is slightly off square. The ledges now meet the adjoining face, and each projecting balcony has a return on its slab and handrail. The tests check these surfaces from a pedestrian's eye on Plzeňská.

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only          # Houses.bytes only
python3 unity/Tools/Smichov/buildings.py --check --mesh-only  # byte compare
python3 unity/Tools/Smichov/Plzenska/stefanikova.py           # sight lines and façade audit, prints OK
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
python3 unity/Tools/Smichov/Plzenska/check_plzenska.py
python3 unity/Tools/Smichov/Plzenska/return_views.py --before 9807f92 --chromium /path/to/chrome
```

Use `--mesh-only` for this change. The three textures `FacadeBays.png`, `FacadeLime.png` and `RoofTile.jpg` remain unchanged.

[Day](views/stefanikova-day.jpg) and [blue hour](views/stefanikova-dusk.jpg) show the initial proposal in an offline Three.js viewer. They compare `9807f92` on the left with `3e4bd4f` on the right, before the ledge fixes. The views cover the lane, tram stop, crossings and pavement. The [updated street](../../../../docs/unity/Stefanikova-corner.jpg) and [evening crossing](../../../../docs/unity/Stefanikova-evening.jpg) use the baked game assets and shader in an offline Vulkan render. These images show the six flat panels before the dining rooms were added.

## Upper shell of 23/2 (tasks 65–67)

From the tram stop or the Štefánikova crossing, look at 23/2 above the shops. The block now has five plain upper rows instead of four, a long balcony on the fifth row along both street faces, a top floor set back behind a steel terrace rail, and a flat roof in place of the tiled hip. The dentil frieze, the upper belt course, the quoins and corner pilasters above the shop floor, the pediments, aprons and classical window surrounds are gone. The three short balcony slabs now face Plzeňská. The upper shell leaves the furnished shop floor, glazing, fascia, entry, seeded bays and streams and the neighbours unchanged.

### Evidence (task 65)

| Source | Read on 2026-12-16 | What it supports |
| --- | --- | --- |
| OSM way [28911640](https://www.openstreetmap.org/way/28911640), v7 2022-12-30 (© OpenStreetMap contributors, ODbL 1.0) | `building=residential`, `building:levels=6`, `building:flats=14`, `source=cuzk:ruian`, RÚIAN building 21911461. `building:levels` was 1 in v2–v3 (2015) and 6 since v4 (2016-12-29) | Six levels. The tag does not say whether the set-back floor counts. No `roof:*`, `height` or `roof:levels` tag |
| IPR Praha "Budovy 3D", from the project's open-data analysis (`analysis/building-heights-measured.csv`, outside the repository; data base © IPR Praha, CC BY 4.0) | Model 104925, updated 2009-08. Roof top 26.16 m over the median lidar ground on the outline, flat-roof share 1.00, class *flat*. 232/4 next door: 25.78 m, also flat | **Measured**: flat roof, top about 26 m. The model is from 2009 and its highest point can be a lift room or a parapet |
| [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg), Martin2035, 2020-02-08, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Viewed at 1280 px, cropped and enlarged in memory | From the south-east: shop floor, **five** full upper rows, then a **set-back top floor** behind a thin rail on the main cornice, and a flat roof with small rooftop housings and antennas. A **long balcony** on the fifth row runs along both street faces; on the Plzeňská face it stops at the corner bay that carries the stacked balconies. Plain render, rectangular windows, some roller shutters, no belt courses, frieze, quoins or window surrounds |
| [Smíchov, Plzeňská, zastávka Anděl, pohled k Lidické.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_zastávka_Anděl,_pohled_k_Lidické.jpg), ŠJů, 2015-09-07, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | Viewed at 1280 px (it had answered HTTP 429 in tasks 62–64) | From the west along Plzeňská: the stacked balconies project from the Plzeňská face at its east end; a billboard hangs on the Štefánikova face |
| Panoramax [89a95f2d](https://api.panoramax.xyz/api/collections/635c1e44-a955-49a9-bec2-c2daa950fa19/items/89a95f2d-fa25-41e9-8434-c6d27824b1bb), Ondřej Lopatka, 2025-11-03, CC BY-SA 4.0 | Viewed at the 2048 px derivative | From the south-east, looking up Štefánikova: the corner bay balcony on the Plzeňská face, plain render, the billboard and the corner fast-food glazing on the Štefánikova face |

No pixels are saved, traced or embedded. *Tram in Prag.jpg* (2004) still answered HTTP 429. The other Panoramax frames near the corner (2025-10 to 2026-03) look along Plzeňská or Štefánikova and show the block only at the edge or behind trees.

**Rhythm.** The 2020 photo shows at least four window axes plus the balcony bay on the Plzeňská face (the glass building hides its west end) and about five narrower axes on the return. The game's seeded layout has seven bays on the front (2.74 m) and six on the return (2.60 m). The bays are kept: changing them would move doors, thresholds and paths. **Setback.** The top floor stands behind the terrace rail on the main cornice on both street faces; its depth is not measurable from these photos.

### Height envelope

| | Height above the median ground on the outline |
| --- | --- |
| Shop floor top (unchanged) | 3.98 m |
| Storey pitch above (unchanged) | 3.07 m |
| Street walls (main roof) | 19.32 m, coping 19.36 m: **inside the 20 m envelope** |
| Terrace rail top | 20.38 m |
| Set-back top floor | 22.21 m including its coping |
| Before: eaves and hip ridge | 16.25 m and 20.00 m |
| Measured roof top (IPR, 2009 model) | 26.16 m |

The street walls stay inside 20 m. Only the rail and the set-back floor rise above it, by 0.4 m and 2.2 m, and the whole block stays 4 m below the measured roof. Fitting five rows *and* the top floor into 20 m would need 2.6 m storeys and would move every upper window and the three stacked balconies. Raising the whole block to the measured 26 m would also call for 232/4 (25.78 m, now 20 m) and for a rebake of the lightmap and reflections, so it is left to the owner.

### What is measured, photographed or estimated

| Item | Status |
| --- | --- |
| Flat roof | measured (IPR model) and photographed |
| Five upper rows, set-back top floor, long fifth-row balcony, terrace rail, plain render | photographed (2020, 2015, 2025) |
| Storey levels, bay positions, window sizes and tiles of rows 1–4 | unchanged seeded layout, not surveyed |
| Fifth-row windows | repeat the seeded fourth-row bays one pitch higher, tile shifted within its group of four, plain surrounds. Behind a long balcony they become doors |
| 1.6 m setback, 2.85 m top-floor wall, 1.06 m rails, 1.2 m post spacing | **estimates** |
| Top-floor windows | **estimate**: one over each fifth-row bay that fits the set-back wall. The photo shows fewer, irregular windows |
| Top floor along the party walls and the courtyard | **estimate**: flush with the walls below |
| Rooftop housings and antennas | photographed, **not modelled** |
| Long balcony extent | photographed rule: it skips the bay that carries the stacked balconies. Since tasks 83–85 that is the east front bay: the front balcony stops at bay 6 and the return balcony runs from its first bay |

**Answered in tasks 83–85.** The 2020 and 2015 Commons photos and the 2025 Panoramax frame all show the three stacked balconies on the *Plzeňská* face, in its east bay beside the corner, not on the first bay of the Štefánikova return where tasks 62–64 placed them. They now stand there; see below.

### Generator

`upper_shell.py` holds the table (`SHELL`, this id only) and all new drawing. `buildings.py` calls `upper_shell.fit()` at the end of `Building.__init__` and `upper_shell.build()` at the end of `bake()`, and reads `building.shell` to leave out the period ornament above the first-floor belt. The shell draws no random number: the fifth row reuses the seeded fourth-row bays, and roof colour and shape still draw from the same stream, so all four seeded streams end in the same state. The pilasters and quoins of the shop floor stop at the dado, so the shop floor looks the same: 48 pilaster triangles there are re-cut, none removed. The return keeps the first-floor belt and its corner blocks; the upper belt and its three corner blocks are gone.

Before the dining bays were added, an empty `SHELL` table reproduced the `Houses.bytes` on d9d221b byte for byte (604,092 triangles). The upper shell alone reduced that to 601,019 triangles, as removing the old ornament more than offset the 1,924 new triangles. The combined shell and dining bays export 606,637 triangles on ce8c4a1b. Changed geometry stays on this footprint, x −26.20…−3.07, y −0.44…22.66, z 15.04…34.38 m. No atlas cell, texture, collision, street, ground or path changes.

### Checks (task 67)

```sh
python3 unity/Tools/Smichov/Plzenska/check_upper_shell.py          # prints the tables below and OK
python3 -I -m unittest discover -s unity/Tools/Smichov/Plzenska -p 'test_*.py'
python3 unity/Tools/Smichov/Plzenska/check_plzenska.py
python3 unity/Tools/Smichov/Plzenska/stefanikova.py
python3 unity/Tools/Smichov/buildings.py --mesh-only              # integrator's rebake, Houses.bytes only
```

`check_upper_shell.py` bakes 23/2 with and without the shell. Both bakes include the furnished return and compare its shop geometry.

- **Cap closure.** All 145 added slabs, rails and posts are closed boxes (81) or open only on a back face that lies flat on its own wall (64). The top floor has a wall on all 8 outline edges; its roof (253.73 m²) and the main roof (309.72 m²) cover their outlines exactly.
- **Roof fit.** No tiled triangle is left. The top floor lies inside the footprint, 1.60 m behind both street faces, and flush with the party and courtyard walls. Highest point 22.21 m.
- **Sight lines.** Angles above the eye to the coping, the rail and the top floor, and how much of the top floor shows over the rail. The rail is treated as opaque, so the shown heights are a lower bound.

| Viewpoint | Front: coping, rail, top floor (°), top floor shown | Return: same | Sky cut over the front, before → after |
| --- | --- | --- | --- |
| lane, GT eye at 0 m | 44.9, 46.3, 46.6, 0.19 m | 44.2, 45.7, 48.1, 1.74 m | 36.5° → 41.8° |
| lane, GT eye at 10 m | 54.2, 55.6, 55.0, 0.00 m | – | 48.4° → 54.6° |
| lane, GT eye at 30 m | 51.7, 53.2, 53.1, 0.00 m | – | 37.8° → 44.4° |
| Plzeňská zebra, south kerb | 34.8, 36.2, 37.1, 0.68 m | – | 30.1° → 35.3° |
| Štefánikova crossing, east end | 38.3, 39.8, 41.7, 1.35 m | 38.6, 40.1, 40.9, 0.63 m | 29.4° → 35.6° |
| tram stop U1040Z1 (Anděl) | 35.6, 37.1, 37.9, 0.64 m | – | 31.3° → 37.2° |
| Plzeňská pavement under the front, 3 m out | 80.5, 80.9, 77.5, 0.00 m | – | 78.9° → 81.8° |
| Štefánikova pavement under the return, 4 m out | – | 77.2, 77.7, 74.7, 0.00 m | 73.3° → 76.1° |

  From the lane beside the block and the near pavements the set-back floor is hidden by the rail; it reads from the tram stop, the far kerb and the Štefánikova crossing, as in the photos. The full table has 17 viewpoints.
- **Shade.** Both long balconies have a contact shade line under the slab. The taller street wall cuts 5–7° more sky over Plzeňská. The afternoon shadow over Štefánikova reaches 37.0 m instead of 34.8 m at 30° sun (81.4 instead of 75.0 m at 15°, 20.8 instead of 20.1 m at 45°). The lightmap and reflection probes should be rebaked with the houses.
- **Both corners at street height.** Eleven sight rays land on an outward face: the coping, both terrace rails, both balcony end caps and the handrail end, and the fifth-row render above the stacked balconies (on the front since tasks 83–85) at the Štefánikova corner, from the Plzeňská zebra and the Štefánikova crossing; and at the party wall with 232/4 (its eaves at 16.70 m), the wall and the top floor above that block, the west balcony cap and the coping, from the lane and the tram stop.

These are geometric checks of the generator. No Unity editor or player ran here, and there is no render of this change.

## Stacked balconies on the Plzeňská face (tasks 83–85)

From the tram stop or the Štefánikova crossing, look at the east end of the Plzeňská front of 23/2. The three short balconies on the 2nd, 3rd and 4th rows above the shops now stand in the last front bay beside the corner, not in the first bay of the Štefánikova return. The return windows there are ordinary windows again. On the fifth row the long front balcony stops before the stack bay, which keeps a plain window, and the long return balcony now runs through its first bay to 0.47 m from the corner. The shop floor, the glazing, the fascia, the shop rooms, the set-back top floor and every other house are unchanged. `Houses.bytes` is **not** rebaked here.

### Evidence (task 83)

| Source | Read on 2026-12-16 | What it shows |
| --- | --- | --- |
| [Anděl in the evening.jpg](https://commons.wikimedia.org/wiki/File:Anděl_in_the_evening.jpg), Martin2035, 2020-02-08, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | 1920 px thumbnail, cropped and enlarged in memory | The wide Plzeňská face with four full window axes, then a separate east axis carrying the three short balconies, then the corner and the narrower Štefánikova axes. Rows: no balcony on the first upper row, balconies on rows 2–4, a plain window on row 5 where the long balcony breaks, then the set-back floor. Each slab is about twice as wide as its door and ends a little short of the corner. The long fifth-row balcony on the return runs up to the corner |
| Panoramax [89a95f2d](https://api.panoramax.xyz/api/collections/635c1e44-a955-49a9-bec2-c2daa950fa19/items/89a95f2d-fa25-41e9-8434-c6d27824b1bb), Ondřej Lopatka, 2025-11-03, CC BY-SA 4.0 | 2048 px derivative, cropped in memory | From Štefánikova looking north: a balcony with a steel rail on the face that turns towards the camera, i.e. the Plzeňská face, its side rail at the corner edge. The billboard and fast-food glazing are on the Štefánikova face, which has no balcony at that height |
| [Smíchov, Plzeňská, zastávka Anděl, pohled k Lidické.jpg](https://commons.wikimedia.org/wiki/File:Smíchov,_Plzeňská,_zastávka_Anděl,_pohled_k_Lidické.jpg), ŠJů, 2015-09-07, CC BY 4.0 | **not re-read**: Commons answered HTTP 429 again | Recorded in tasks 65–67 as the stack on the Plzeňská face at its east end |

No pixels are saved, traced or embedded.

**Bay.** The street is certain: all three sources put the stack on the Plzeňská face, in its easternmost axis. The game keeps its seeded seven front bays (2.74 m), so the stack takes bay 6, the last one, centred 1.84 m from the corner. The 2020 photo, read by pixel proportion on an oblique face, puts the stack's centre roughly 2.3–2.6 m from the corner and its slab about 3 m wide. That offset is an **estimate**: the face is foreshortened and the photo has no scale. Moving the axis by about 0.6 m would move the seeded bays and is not done.

| Item | Status |
| --- | --- |
| Face (Plzeňská) and axis (east, beside the corner) | photographed (2020, 2025; 2015 per tasks 65–67) |
| Rows 2–4 with balconies, row 1 and row 5 without | photographed (2020) |
| Slab across the whole bay, 2.74 m, ending 0.47 m short of the corner | **estimate** from the 2020 proportions, fitted to the seeded bay |
| 0.75 m depth, 0.98 m rail, door sill 0.12 m above the floor level | **estimates**, as before |

### What moved (task 84)

`RETURN` in `buildings.py` gains `stack: -1` (the last front bay) and `corner: .47`, and loses `overhang`. In `windows()` the three balcony doors and `balcony()` calls move from return bay 0 to that front bay, on the same floors; the slab, its end caps, handrail and posts move together. The slab no longer reaches past the corner, so the reversed slab back that closed it there (`past_corner`) is gone. Return bay 0 draws its seeded window on rows 2–4 again. In `upper_shell.py` the long balcony skips front bay 6 instead of return bay 0, so the fifth-row opening over the stack is a window and the one over the old bay becomes a door onto the return balcony. No random number, bay, tile, door below the shops, threshold, path or collision changes. The stack is drawn only with the eatery and return tables, as before.

On 23/2 the bake goes from 12,951 to 12,939 triangles (−12, the reversed slab backs and their rail returns). All changes lie at 7.25 m game height or above (the door shade line under the 2nd-row door); every triangle up to 0.2 m above the first-floor level is identical. A bake of all 631 other footprints gives the same digests as `ce8c4a1`.

**Contact area.** The slabs sit flat on the front render over 16.89–19.63 m and touch nothing else: not the corner pier, the fascia or glazing below (more than 3 m lower), the return, or the neighbouring window (0.62 m away). The old contact past the corner is gone. Nothing in the contact area is compromised.

### Checks (task 85)

`check_upper_shell.py` adds a `stack` section and fails if any of these breaks:

- **Corners.** The east end cap and handrail end of each slab from the Štefánikova crossing, the west end cap from the tram stop and the slab front from the Plzeňská zebra land on an outward face (12 new rays; 23 in all). The fifth-row render probe moved above the stack on the front.
- **Access.** Each slab has exactly one door, sill 0.12 m (0.025 m above the slab), 1.49 × 2.46 m. Return bay 0 on rows 2–4: windows, sill 0.82 m. Row 5: window over the stack, door over the old bay.
- **Rail clearance.** Handrail ends 0.60 m past both door jambs, slab 0.47 m short of the corner and 0.62 m from the window of bay 5; 1.97 m from rail top to the slab above, 2.89 m headroom (2.85 m under the fifth-row render), 0.41 m from each slab's underside to the door head below.
- **Interrupted long balcony.** The front run ends at 16.75 m (slab 16.89 m), exactly at the stack bay's edge; the return run starts at 0.61 m and covers the old bay.
- **Camera lines.** For 17 eyes, the slab front and both end caps of every slab must face the eye, lie in the plan view past other footprints (`stefanikova.py`) and not be hidden by the building itself (ray test against its mesh). All three slab fronts read from every Plzeňská eye and from the three Štefánikova crossing eyes; the east caps from the crossing and the zebra, the west caps from the tram stop and the lane. From the Štefánikova pavements under the return the stack is round the corner and out of sight.

`test_stefanikova.py` and `test_upper_shell.py` check the same from the bake (34 tests). These are geometric checks of the generator. No Unity editor or player ran, and there is no render.

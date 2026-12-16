# Plzeňská 232/4 and 23/2 · eatery frontages

From the starting crossing at Anděl, look north across the tram stop. The two six-storey blocks between Štefánikova and Nový Smíchov now show food service behind flat graphite glazing: a lettered **RESTAURACE** and two **BISTRO** fascias, plain fascias elsewhere, and three shallow rooms behind the glass (a window bar with stools, an espresso counter with illustrated menus, and dining tables with chairs). The earlier **Galerie** print and **Cukrárna** cakes are gone. The upper façades, footprints, grade, doors, thresholds, paths and collision are unchanged.

## Which sides face the driver

| Game id | OSM way | Address (OSM point) | Side towards Plzeňská | Other sides |
| --- | --- | --- | --- | --- |
| 35184401000471 | [28911639](https://www.openstreetmap.org/way/28911639) | 232/4 | south edge, 21.06 m, from (−44.77, 13.44) to (−23.84, 15.73) | west 17.0 m and north: courtyards and neighbours, grade 1 |
| 35184401000472 | [28911640](https://www.openstreetmap.org/way/28911640) | 23/2 | south edge, 20.10 m, from (−23.84, 15.73) to (−3.87, 18.03) | east 16.6 m towards Štefánikova (pedestrian), north: courtyard |

Game id = 2⁴⁵ + OSM way id. Coordinates are game metres (+X east, +Z north) from the mapped outline. The route leaves Anděl heading west along Plzeňská about 12 m south of both buildings. Only the south edges face the driver (`visible()` grade 2, direction 1.00). The east edge of 23/2 also appears at a shallow angle from the starting lane. It fills almost 6° of the view at (3, 1.5). The frontage in this pass stops at the corner. The 2020 photo below shows glazing on that corner as well.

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

For the historical comparison use `check_plzenska.py --base a161114` on this integration. That option loads the earlier generator only after checking its SHA-256. It compared all 631 footprints, found exactly two changes, and confirmed every atlas cell stayed identical. Later edits to unrelated houses will appear in the historical comparison.

[Day](views/plzenska-day.jpg) and [blue hour](views/plzenska-night.jpg) sheets pair the base (left) with this bake (right) from two GT-eye and two kerb positions. They are offline Three.js renders in Chromium (SwiftShader), not Unity captures. The blue hour pass reproduces the shop-pane, fascia and lamp terms of `PragueSurface.Interior()` only.

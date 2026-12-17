# AndelFronts: the long front on Stroupežnického (tasks 401–403)

## In the game

[Compare the street, shop windows and roof](../../../../docs/unity/Stroupeznickeho-comparison.jpg) · [Hotel entrance](../../../../docs/unity/Stroupeznickeho-hotel.jpg). These paired views use the original and fitted geometry, the same cameras and the game shaders in an offline Vulkan renderer.

From Anděl, follow Plzeňská west and turn south onto Stroupežnického.
The bookshop, gallery and recessed hotel doors sit on the right behind the
row of trees. The doors are closed scenery. The planted strip and the
pavement follow the existing street bake.

The [shipping façade](streetfront.py) uses the five surveyed wall runs
and four suggested door positions. The six-storey grid and its materials
are original designs. Existing lime, office and shop textures furnish
the bays, with closed bronze-framed hotel doors, separate sills and
recessed panes. The roof deck has standing seams below a 21.4 m street
parapet, measured above the game's local building base. The 20.55 m deck
and coping dimensions are estimates. The lower 8.5 m roof reading in
`heights.json` has insufficient positional detail for a separate volume.
The back and party walls retain their earlier finish up to the original
eave.

The full house bake replaces only this footprint's visible triangles.
The same building still owns the existing threshold layout and ground
contacts. Tests project the generated façade triangles onto all five wall
planes and check for holes between the windows, sills, shopfronts and
coping. The exact packed triangles for neighbouring buildings are
preserved, including the Radlická corner, Fotografie and the Plzeňská
shops. The two existing material batches gain 6,548 triangles in total.

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only
python3 unity/Tools/Smichov/buildings.py --mesh-only --check
python3 -B -m unittest discover -s unity/Tools/Architecture/AndelFronts -p 'test_*.py'
python3 -I unity/Tools/EveningRooms/evening_rooms.py --check
```

## Archived study

The initial study records observations from main at `a845ffa`. Its
survey, object, statistics and images remain available for reproduction.

![Walk view south from Plzeňská, the opposite pavement and a mid-street silhouette; day left, night right](views.jpg)

The views are flat-shaded software renders from `render.py` (no textures, shadows, fog, reflections or production shader). Neighbours are grey blocks at their current game heights. Not a Unity frame.

## Which front, and why

`survey.py` follows the street centre line from the Anděl crossing along Plzeňská, south down Stroupežnického and west on Ostrovského to the Ženské domovy entrance (499 m; centre lines from `Smichov/data/roads.json`, not a LongWalk planner run). It keeps every mapped wall of at least 3 m whose midpoint is within 30 m of that line and faces it, then counts the OSM shop, amenity, office, leisure and tourism points within 4 m of those walls (category only).

- 34 buildings face the walk. 8 have their own study or generator (277 m of wall). **26 are drawn by the generic procedural facade (564 m).**
- The longest generic front, and the one with the most public uses, is **OSM way 30635558** (`35184402724390`, Stroupežnického 3181/21 and 3181/23): five wall edges, **82.18 m** in all, 9.7–16 m from the street line, 110–210 m into the walk. Next are 525/20 (24.2 m, café and restaurant) and 522/18 (23.9 m, pharmacy and dentist).
- OSM tags it `building=hotel`, 6 levels, flat roof, `start_date` 2002-10-16. Ground-floor points within 4 m: a bookshop and a fitness centre; a museum point and a hotel point sit inside the outline.

This is the biggest remaining public-street mismatch on the walk by that measure: the generic tenement facade is drawn on a 2002 six-storey hotel and commercial front with three public ground-floor uses.

## Measured, approximate, unverified

| | Value | Basis |
| --- | --- | --- |
| Wall edges 19, 15, 11, 9, 7 | 4.66 + 19.77 + 12.03 + 7.56 + 38.16 m | **Measured**: OSM outline in `buildings.json` |
| Roof top | **21.4 m** above the median lidar ground (game today 20.0 m) | **Measured lead**: IPR Praha model, sheet 7-2, `heights.json` (`several_model_buildings`: the same model building also covers the Radlická corner block, see `RadlickaCorner/roof-levels.json`) |
| Ground under the outline | −0.3 to +0.7 m about the median | **Measured**: DMR 5G PRAH72 |
| Levels, flat roof | 6, flat | **Mapped**: OSM tags |
| Shop doors | bookshop edge 15 u 16.16; museum edge 15 u 11.25; fitness edge 11 u 10.83 | **Approximate**: OSM points projected 3.5–4.4 m onto the nearest wall |
| Hotel entrance | edge 9 (the recessed step), u 3.78, with a canopy | **Design, unverified**: the hotel point is inside the building |
| Storeys | ground floor 4.6 m, five upper storeys of 3.18 m, 0.9 m parapet | **Design**: fitted to the measured top and the mapped level count |
| Bays, glazing, fascia, colours, lighting | 3 m pier rhythm, 0.18 m reveals, fascia 3.55–4.35 m | **Original interpretation, unverified** |

No photograph of this front was read: the Commons API answered with an error page from this container, and the project's Panoramax response has no image within x −140…−40, z −200…−40. So the appearance is a placeholder for an independent comparison, not a match. Sign plates are blank. There are no names, brands or copied photos.

## Run

Python 3 with NumPy and Shapely; `heights.py` also needs pyproj, SciPy and laspy with lazrs, and `render.py` needs Pillow. From the repository root:

```sh
python3 unity/Tools/Architecture/AndelFronts/survey.py            # add --check to compare with survey.json
python3 unity/Tools/Architecture/AndelFronts/heights.py --model <BD3_Prah_7-2_shp.zip> --ground <PRAH72.zip> [--check]
python3 unity/Tools/Architecture/AndelFronts/front.py --obj /tmp/front.obj   # --check compares counts and the OBJ hash
python3 unity/Tools/Architecture/AndelFronts/render.py --out /tmp/views.jpg
python3 -m unittest discover -s unity/Tools/Architecture/AndelFronts -p 'test_*.py'
```

`heights.py` checks both archives and their members against `sha256.txt` and extracts nothing. It reuses `HillHeights/hill_heights.py` read-only. The OBJ (914,329 bytes) is not kept in Git; `front.json` records its SHA-256.

## Geometry and costs (`front.json`)

- 13,250 triangles, 26,522 vertices in nine material groups: Render 4,678, Frame 4,260, Stone 1,822, Glass 1,210, ShopGlass 630, Lamp 350, LitGlass 240, Fascia 50, Canopy 10. That includes the plain shell on the other 19 walls and the flat roof, so the mesh can replace the generic house. Box back faces inside the wall are left out.
- Faces wind counter-clockwise seen from outside in the right-handed X east, Y up, Z north frame (tested). Unity's import flips handedness; check winding there.
- Below 2.5 m nothing stands more than 0.12 m outside the mapped wall line, so pavement contact and collisions are unchanged. The shop doors are drawn shut; the canopy underside is at 3.25 m.
- At night the ground-floor glass, sign plates, downlights and 24 of 145 upper windows (fixed hash) are emissive. Render, stone and frames take a dark night colour.
- Render time for the six views: about 3 s on this container.

## Other finding on the same walk

On the same sheet, four generic houses on the walk stand well below the model eaves with no hold or note flag (`heights.json`). Their game heights look like level counts, not measurements:

| OSM way | Address points | Game | Model eave | Model top |
| --- | --- | ---: | ---: | ---: |
| 30636668 | Bozděchova 970/11, Stroupežnického 14 | 14.0 | 17.2 | 22.1 |
| 30636489 | Stroupežnického 122/11 | 11.0 | 13.6 | 18.3 |
| 30636490 | Klicperova 570/2, Stroupežnického 570/9 | 11.0 | 14.9 | 19.1 |
| 30625808 | Ostrovského 1720/10, Stroupežnického 1720/3 | 14.0 | 19.1 | 19.1 |

These are leads from two overlapping maps, not verified houses.

## Archived installer proposal

`python3 install.py --dry-run` reproduces the old proposal to add this
footprint to the `ANDEL` landmark set. The CLI is read-only. The
production hook fits the new walls in place, since excluding the
footprint from the generic generator also excludes its entrance paths.
The original OBJ remains a concept sketch. Its upper window frames leave
gaps between the bays. The shipping wall uses continuous spandrel and
jamb panels, with coverage tested across the whole frontage.

## Study follow-up

- A real photograph or site visit of the Stroupežnického front, then a revision of the storeys, bay rhythm, materials and entrances.
- Check the new window scale, letter visibility and approach in the Windows player.

## Credits

Map data © OpenStreetMap contributors, ODbL 1.0 (`osm-snapshot.json` keeps category, level, entrance and address tags only). Datový podklad © IPR Praha (Budovy 3D, CC BY 4.0). Ground © ČÚZK, 2026, ZABAGED® DMR 5G (CC BY 4.0). `heights.json` clips the model to OSM outlines, so treat it as a derived database under ODbL 1.0, like HillHeights. Sources and access dates: `sources.csv`.

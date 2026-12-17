# AndelFronts: the long front on Stroupežnického (tasks 401–403)

Base: main `a845ffa`. Only new files in this folder. Nothing here changes a shared file, pack or bake, and nothing ran in Unity.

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

## Integration (not applied)

`install.py` makes one anchored replacement in `Smichov/buildings.py` (exact match count 1, refuses to run twice): it adds `35184402724390` to the `ANDEL` landmark set, so `Houses.bytes` no longer bakes the generic house there. Then encode `front.obj` into its own pack and load it at the world origin with identity rotation, lifted to the outline's terrain. `python3 install.py --dry-run` reports the change. The replacement is checked by the tests against the current file.

## Still needed

- A real photograph or site visit of the Stroupežnického front, then a revision of the storeys, bay rhythm, materials and entrances.
- Pack encoding, terrain lift and the `Houses.bytes` rebake; `check_massing.py` and the street bake may count this footprint.
- Collisions: the companion mesh keeps the mapped wall line, but the shell has no collider of its own.
- Unity editor or player check: not run.

## Credits

Map data © OpenStreetMap contributors, ODbL 1.0 (`osm-snapshot.json` keeps category, level, entrance and address tags only). Datový podklad © IPR Praha (Budovy 3D, CC BY 4.0). Ground © ČÚZK, 2026, ZABAGED® DMR 5G (CC BY 4.0). `heights.json` clips the model to OSM outlines, so treat it as a derived database under ODbL 1.0, like HillHeights. Sources and access dates: `sources.csv`.

# The corner into Radlická

Tasks 203–205 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7792821152). The commercial block on the Plzeňská / Radlická corner (OSM way 30635554, game id `35184402724386`) is the second most visible frontage between the Anděl crossing and the Radlická turn ([CornerStudy](../CornerStudy/README.md), 38.8 + 20.2 sr·m). The old district bake drew a period townhouse under a tiled roof. The new one uses the surveyed stepped roofline and eleven fitted street edges.

[Compare the same two daytime views and see the corner at dusk](../../../../docs/unity/Radlicka-corner.jpg). Both daytime pairs use identical cameras in an offline Vulkan renderer with the game assets and shaders. They show the change in the game. The street elevations still need an independent real-world comparison.

**Data credit.** Roof levels are derived from IPR Praha *Budovy 3D* (Datový podklad © IPR Praha, CC BY 4.0), ČÚZK DMR 5G lidar ground and the OSM outline (© OpenStreetMap contributors, ODbL 1.0). `roof-levels.json` clips the model to the OSM outline, so treat it as a derived database under ODbL 1.0, like HillHeights.

## Files

| File | What it is |
| --- | --- |
| [measure.py](measure.py), [roof-levels.json](roof-levels.json), [sha256.txt](sha256.txt) | Offline, hash-checked measurement of this outline on sheet 7-2 (task 203). Reuses the readers of [HillHeights](../../HillHeights/hill_heights.py) read-only |
| [corner.py](corner.py) | The shell: `fit`, `owns`, `build`, `anchors` (task 204) |
| [check_corner.py](check_corner.py), [corner-anchors.json](corner-anchors.json) | Bakes the whole building with the three hooks applied to this one instance, then checks it (task 205) |
| [test_corner.py](test_corner.py) | Regression tests, no network or archive needed |

## Evidence and estimates

| Item | Status | Value | Source |
| --- | --- | --- | --- |
| Outline, street walls | measured | Plzeňská 51.4 m in three edges, rounded corner 7.3 m in three, Radlická 43.3 m in five (`corner-anchors.json`) | OSM via `Smichov/data/buildings.json` |
| Use, levels, date | mapped | `building=commercial`, `building:levels=7`, `start_date=2003-01-21`, RÚIAN building 25226304 | OSM way 30635554 v6 (2017-08-17), read 2026-12-17 from api.openstreetmap.org |
| Roof form | measured | all pieces flat (slope under 10°) | Budovy 3D, model month 2009-08 |
| Street band, Plzeňská | measured | 21.27 m above the median lidar ground, a strip about 3 m deep along the Plzeňská front and along the court side (256 m² over two pieces at 21.16 and 21.36 m) | Budovy 3D |
| Main block | measured | 25.17 m (1,156 m², 74 % of the outline) | Budovy 3D |
| Corner tower | measured | 28.47 m (64 m² over two pieces at 28.13 and 28.55 m) at the rounded corner | Budovy 3D |
| Roof plant | measured, not drawn | detail pieces up to 30.83 m | Budovy 3D |
| Street façades | **not seen** | no dated view found | see below |
| Storey grid, piers, ribbon windows, colours | **original design** | shop floor 4.40 m, six storeys of 3.35 m, piers about 5.4 m apart, 1.5 m glazing module, light grey cladding | estimates that fit the mapped seven levels inside the 25.17 m level |

**Search for a view, 2026-12-17.** Wikimedia Commons answered HTTP 429 for both the search API and image thumbnails. Of the project's saved Commons metadata (`open-data/commons`, outside the repository), the nearest geotagged files are 89–147 m away and describe Zlatý Anděl, Nový Smíchov and *Andel City.jpg*. None names this building. A Panoramax search for the box 14.4005–14.4025 E, 50.0710–50.0722 N returned no pictures, and the StreetLab shortlist row for this building has no frame. So the elevations stay neutral and claim nothing about the real façade, its signs or its tenants.

**Independent of Palác Anděl.** The IPR model building that covers this corner also covers Palác Anděl and two other outlines (`model_building_also_covers`). Only 37 % of its footprint is on this outline. The pieces are clipped to this outline before any height is taken, and the ground is sampled on this outline only.

**Difference from CornerStudy.** CornerStudy's evidence row gives 31.19 m top and 18.01 m lowest roof edge from the project's analysis table, which is outside the repository. This clip gives a 28.55 m roof top, 30.83 m detail top and 21.16 m lowest roof piece. The two methods were not reconciled. The difference is consistent with the analysis table reading the whole shared model building and including details, but that is an inference.

**Outline offset.** About 95 m² (6 %) of the outline has no roof piece, mostly a strip up to about 2 m wide along Radlická and the corner. It reads as an offset between the OSM outline and the model. `fit()` gives each strip to the roof piece within 2.5 m (`FILL`) instead of dropping it to the street band. The 3 m band on Plzeňská is a measured roof piece, not a strip, so the main block steps back from Plzeňská.

## The shell

| | Earlier bake | Current bake |
| --- | --- | --- |
| Style | period, cream render, 6 storeys | ribbon glazing above shops, generic courtyard and party walls |
| Roof | tiled, eaves 19.25 m, ridge 23.0 m | flat at 21.27 m, raised main block at 25.17 m, corner tower at 28.47 m |
| Plzeňská | 23 m wall with tiled roof | 21.27 m street wall for 40 m, then the tower, main block 3 m behind |
| Radlická | same | tower for 7.3 m, then 25.17 m |
| Triangles | 26,067 for the whole building | 11,406 in all, including 2,289 generic and 9,117 fitted triangles |

`build()` draws the eleven street edges (piers, recessed shop glazing, dark fascia with no lettering, ribbon storeys, parapet and coping to the level measured just inside each run), closes every other outline wall from the street band up to the raised level behind it (plain cladding on party walls), draws the inner step walls, and puts flat roofs on the raised levels. Materials are the generator's `FacadeLime` and `FacadeBays` batches with existing `office` and `shop` tiles. No texture, atlas, shader or signage change.

No tenant, brand or sign is drawn. Shop tiles are unbranded displays from the existing atlas.

## Walking the frontage

Seven pairs of modelled doors sit behind the pillars. Each leaf is 920 mm wide, with a kickplate, horizontal safety band and a metal pull on two stand-offs. The display glazing starts above a plinth that follows the street grade. Divided transoms keep each pane within the tested size of the room shader. The retail bays are street scenery. The playable print counter remains in Fotografie on Plzeňská.

The house generator calls `corner.fit` to set its lower roof at 21.27 m. It skips the eleven street edges when drawing generic walls, keeps the seeded courtyard openings and calls `corner.build` for the replacement surfaces. `palace._clearance` keeps wall ends out of neighbouring outlines. Rebuild with `python3 unity/Tools/Smichov/buildings.py --mesh-only` and refresh the [evening survey](../../EveningRooms/README.md) if a pane changes.

## Checks

```sh
python3 unity/Tools/Smichov/buildings.py --mesh-only --check
python3 unity/Tools/Architecture/RadlickaCorner/Clearance/check_clearance.py
dotnet run -c Release --project unity/Tools/Architecture/RadlickaCorner/Clearance
python3 unity/Tools/Architecture/RadlickaCorner/check_corner.py --check    # corner-anchors.json current
python3 -I -m unittest discover -s unity/Tools/Architecture/RadlickaCorner -p 'test_*.py'
python3 -I unity/Tools/Architecture/RadlickaCorner/measure.py --model <BD3_Prah_7-2_shp.zip> --ground <PRAH72.zip> --check
```

The checks cover the following features.

- **Roof edges.** Nothing above the tower coping. A flat roof exists at each measured level, and every street run's coping takes the level measured 0.35 m inside it.
- **Front.** Every street pane faces out.
- **Back.** Every outline wall is closed from 1 m above base to the roof level behind it (raster coverage ≥ 97 %; measured 100 %).
- **Neighbours.** New geometry stays within 0.1 m of the outline (0.084 m) and 0 m inside any neighbouring footprint, including Palác Anděl.
- **Grade.** The street grade runs from −0.73 to +0.72 m about the pad, between the plinth and the shop glazing head.
- **Existing signs and furniture.** No collision row from the fixture, foliage, fleet, garden, terminal or distance layers touches the new walls. These layers hold the street plates, crossing signs and lamps. The closest fixture has 0.475 m of clearance. The parked saloon’s enclosing circle came within 9 mm. Its oriented collision box clears the wall by 1.458 m. [The clearance replay](Clearance/README.md) checks bodywork, mirrors, walks, sprints and wet drives in both directions. The nearest furniture is a waste basket at 2.08 m, the bus stop at 2.24 m and a lamp at 2.46 m.

measure.py needs numpy, shapely 2, pyproj, scipy, laspy and lazrs. The other scripts need the generator's dependencies (numpy, shapely 2, Pillow).

## What still needs checking

The outside cladding, doors and display tiles are estimates. We have no dated view of the current façade. The model omits the 30.83 m rooftop plant and retains generic windows on the court and party walls up to 21.27 m. Check the sill at each end of the slope, the turn from Plzeňská and the sightline past the saloon in a native Unity player.

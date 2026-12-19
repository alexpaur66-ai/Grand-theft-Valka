# Roof heights for the hillside targets

The [Na Konvářce survey](PICKS.md) checks 28 candidates against the generated buildings and more recent map outlines. Four deserve a closer look. See the eave, dormer and ground checks before trying a new silhouette. All heights in the running game remain unchanged by the survey.

The [first detailed roof comparison](ROOF-CHECK.md) covers both approaches to pick `35184422304309`. Changing its height alone raises the eaves too far and changes the house type. Keep this house as it is pending better evidence for the roof shape. Run `python3 unity/Tools/HillHeights/roof_check.py --check` to reproduce the comparison using the stored measurements.

Task 24 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7758047298). An offline tool measures how high Prague's public 3D building model puts each roof above the lidar ground, for the 104 survey targets. [heights.csv](heights.csv) holds the result. Nothing here changes the game, the house generator or `facades.json`.

A row is a lead from two maps that overlap. It does not verify a house, a façade, a floor count or the present state of a property.

**Not ready for `height_m`.** Do not copy `top_m` into `Survey/facades.json` as `height_m` before each chosen row has an audit of its façade style, its entrances and the terrain around it. A different height can change the style and the pad that the generator picks: a generator test reported on [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7776213422) found that importing the 74 leads of the first version of this table changed 34 façade styles and seven pads. Using a row is a separate geometry decision.

```
python3 -I -m unittest discover -s unity/Tools/HillHeights -p 'test_*.py'
python3 -I unity/Tools/HillHeights/hill_heights.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check
python3 -I unity/Tools/HillHeights/hill_heights.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --out /path/new.csv
```

No network. The two downloads stay outside the repository and stay zipped. The script checks the SHA-256 values in [sha256.txt](sha256.txt) for both archives and for the three files it reads inside them, and it never replaces an existing output. Tested with Python 3.13, NumPy 2.5.5, Shapely 2.2.0 (GEOS 3.14.1), pyproj 3.8.0 (PROJ 9.8.1), SciPy 1.18.1 and laspy 2.7.0 with lazrs 0.8.2. The tests need NumPy, Shapely and pyproj. Two tests also use laspy and SciPy and are skipped without them. One of these, `SyntheticSceneTests`, is a reduced offline example of the whole path: it writes a small shapefile and lidar file into zipped archives in a temporary folder, checks their hashes, reads them back and measures four synthetic houses, one for each fix in the drift test and the roof extrema. This folder is not in the workflow's test list.

[route_tops.py](route_tops.py) applies the same rules to the 55 route-facing footprints in [route-targets.csv](route-targets.csv), on model sheet Prah 7-2 and lidar sheet PRAH72 ([route-sha256.txt](route-sha256.txt)). Result in [route-tops.csv](route-tops.csv): 38 leads (29 high, 9 medium) and 17 held (11 low roof cover, 5 no model building, 1 low shifted cover). These ids are not in `Survey/Evidence`, so no deleted-way check ran. 24 of the leads feed `Smichov/data/model-heights.csv`; see [Houses.md](../Smichov/Houses.md#measured-roof-tops).

```
python3 -I unity/Tools/HillHeights/route_tops.py --model /path/BD3_Prah_7-2_shp.zip --ground /path/PRAH72.zip --check
```

[street_tops.py](street_tops.py) applies the same rules, on sheet Prah 7-3 and PRAH73 ([sha256.txt](sha256.txt)), to the 23 Pod Závěrkou and Na Konvářce footprints in [street-targets.csv](street-targets.csv): the houses the house survey of 2026-12-19 found 3 m or more off and that batches 1 and 2 do not cover, plus Na Konvářce 1/1753 and 2/1732, which are outer blocks in `Architecture/distance-sites.json`. Result in [street-tops.csv](street-tops.csv): 19 leads (13 high, 6 medium) and 4 held. Rows also in [heights.csv](heights.csv) give the same values. 11 leads feed `Smichov/data/model-heights.csv` (batch 3) and 2 feed the outer blocks in `Architecture/distance.py`.

```
python3 -I unity/Tools/HillHeights/street_tops.py --model /path/BD3_Prah_7-3_shp.zip --ground /path/PRAH73.zip --check
```

[PICKS.md](PICKS.md) audits the Na Konvářce rows against the generated houses and picks four for a later decision (tasks 71–73).

## Result

| | Targets | Leads, high | Leads, medium | Held |
| --- | --- | --- | --- | --- |
| All | 104 | 51 | 18 | 35 |
| Mapped garages (`Survey/garages.csv`) | 33 | 4 | 7 | 22 |
| Other targets | 71 | 47 | 11 | 13 |

By zone, leads and holds are 15 and 13 in A, 8 and 7 in B, 46 and 15 in C.

- The 58 leads outside the garage list have a median `top_m` of 12.3 m, from 2.1 to 16.0 m. 51 of them reach 8 m or more.
- 54 leads have a tile height in `targets.csv`. The measured top is more than 3 m above the tile height for 35, within 3 m for 16 and more than 3 m below it for 3.
- 34 leads carry the 5.0 m tile height that follows from one mapped level. Their measured tops run from 6.3 to 16.0 m, with a median of 12.3 m. 30 reach 8 m or more.
- Held: 7 for low roof cover, 6 with no model building, 13 with a roof under 2 m (6 of these also have a base far from the ground), 6 with low roof cover once the outline moves (2 of these also move with the outline), 1 that only moves with the outline and 2 deleted ways.

Against the first version of this table, five leads became holds and no hold became a lead. One, in zone B, moves with the outline: moving the outline 0.5 m east and 0.5 m north leaves the absolute top unchanged and raises the top above the new median ground by 0.83 m. Four lose roof cover when the outline moves: two cover 96% or more of the unmoved outline but lose a roof face under the sliver rule (rule 4) when it moves, and two pass the 90% cover rule on the unmoved outline by less than one percentage point. Two earlier holds now carry both hold flags. No measured value of a remaining lead changed.

## Source and terms of the buildings layer

| Item | Value | Where it comes from |
| --- | --- | --- |
| Catalogue record | **Budovy 3D / Buildings 3D model**, publisher Institut plánování a rozvoje hl. m. Prahy (IPR Praha): https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b | City open data catalogue, [DCAT feed](https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json) read 2026-12-16 |
| File | Sheet `BD3_Prah_7-3_shp`, a zipped ESRI shapefile of type PolygonZ with 61,323 features: https://www.arcgis.com/sharing/rest/content/items/0ba3a3b307d146438c672f588ea36a25/data . 58,474,911 bytes | Download of 2026-12-16, hash in `sha256.txt` |
| Other formats | The record also lists multipatch, DWG and DGN files per 1:5000 map sheet | Feed |
| Horizontal CRS | S-JTSK Krovak East North, EPSG:5514, metres | `.prj` in the archive and the feed |
| Vertical datum | **Not stated** in the feed, the `.prj` or the sheet metadata | See the datum check below |
| Release | Sheet file created and last changed 2023-04-06. Record issued 2023-08-03 and modified 2026-07-21. Each building carries its own update month | Sheet metadata, feed, attribute `AKTUALIZAC` |
| How it was made | Photogrammetry, modelled in MicroStation, converted to 3D shapefile and split by map sheets | Feed description (Czech) |
| Licence | CC BY 4.0. The record's own licence field says "CC BY" with no version | Terms below |
| Required attribution | The clause "IPR Prague data source" and a licence reference. The open data page gives the credit text „data base © IPR Praha“ | Terms below |

**Terms.** Two first-party pages, both read on 2026-12-16:

1. [Rules for the provision of data and outputs from the data warehouse of the Geographical Information System of Prague](https://geoportalpraha.cz/backend/getdokument/1/en), Annex No. 1 to Prague City Council Resolution No. 80 dated 22.1.2024, English version. Part I item 4(a) calls typed datasets available without registration "open data". Item 8 says the use of open data "is subject to the CC-BY 4.0 license", that "the user may copy and redistribute the work in any medium and format" and "may modify, transform or incorporate the work for any purpose, including commercial use", and that "works created using data and outputs from the GIS Prague data warehouse shall include the clause: 'IPR Prague data source'".
2. The [open data page](https://geoportalpraha.cz/en/data-and-services/open-data) of the Prague geoportal: "You may continue to use the open data without restriction under" CC BY, linked to https://creativecommons.org/licenses/by/4.0/ , with the text „data base © IPR Praha“.

Inferred, not stated: neither page names the buildings layer. The link is that the record sits in the city's open data catalogue, downloads without registration, and has "CC BY" in its licence field. The record's page on the geoportal renders in the browser only and was not read. The Czech wording of the clause was not read.

**Not the imagery mesh.** "Texturovaný 3D mesh" is a separate record: https://opendata.geoportalpraha.cz/datasets/1d468ed856cb4361bc034863c212cba4_0 . The feed describes a textured triangle mesh from oblique aerial photographs and lists only a coverage polygon. This tool does not use it. The buildings layer has no textures and no photographs. Its features are planar polygons with a type: base slab, wall, roof or roof detail.

**Ground.** ČÚZK DMR 5G, sheet `PRAH73.zip` from https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH73.zip , 3,117,814 bytes, release 19 January 2026. It is the same file and hash as in [TerrainEvidence](../TerrainEvidence/README.md), which records the sources of the terms, the Bpv height system and the stated accuracy. Bare-earth lidar points about 3 m apart. The product metadata gives CC BY 4.0 and ČÚZK's terms page asks for the credit „ČÚZK, [year]“. The Atom feed says "žádné podmínky neplatí" (no conditions apply). Which statement governs is not verified. This table follows CC BY 4.0.

## Method

1. Outlines of all 633 buildings in `Smichov/data/buildings.json` go from game metres to EPSG:5514 through WGS 84. The step from WGS 84 to S-JTSK is EPSG operation 5239, written out in the script so that every PROJ installation takes the same path. Its stated accuracy is 1 m. Here the model footprints sit 0.08 m west and 0.04 m south of the outlines, as the median of 198 clean pairs. The script stops if that offset reaches 0.5 m.
2. The shapefile is read straight from the archive. On this sheet the built-in reader returns the same coordinates, rings and attributes as pyshp 3.2.0 for all 61,323 records. Features are grouped by the model's building key, which stays inside the process.
3. A model building belongs to an outline when more than half of its base lies on the outline, or when it covers more than half of the outline.
4. Each roof face of those buildings is fitted with a plane and clipped to the outline. A clipped piece counts when it is at least half of its own face or a fifth of the outline. This drops slivers of a neighbouring roof. Among the 1,414 roof faces read, no vertex is more than 0.07 m from its plane.
5. Ground is a linear TIN over the lidar points, sampled every 2.5 m along the outline, as `Smichov/buildings.py` samples its own ground. `ground_bpv_m` is the median.
6. `top_m` is the highest point of the counted roof pieces above that median. This is the same definition as the generator's `height`, so a value can be compared with `tile_height_m`, and used as `height_m` only after the audit above.
7. The outline moves 0.5 m east or west, north or south, or along both axes at once. These eight offsets include four diagonal moves of about 0.71 m. Each moved outline takes its own model buildings (rule 3), roof pieces (rule 4) and ground samples (rule 5). The row is held as `moves_with_outline` if, for any direction, the highest roof point or the top above the moved outline's median ground differs from the unmoved values by more than 0.5 m. On a slope the median ground moves with the outline, so a flat roof can fail the second test while passing the first. The row is held as `low_shifted_cover` if the outlines share no area or the moved roof pieces cover less than 90% of their shared area. That happens when a roof face drops out under rule 4, or when the unmoved outline only just passes the cover rule.
8. A roof face clipped to an outline can give a polygon together with a separate line or point where the face only touches the outline. Only the polygonal part counts. Touches are left out of the roof area and of the roof's highest and lowest points.

All targets lie at least 30 m inside sheet Praha 7-3. Adding the neighbouring model sheet 7-2 (`BD3_Prah_7-2_shp.zip`, SHA-256 `34ea64d1…a141c292`) and lidar sheet PRAH72 (`PRAH72.zip`, SHA-256 `884f8073…8794664e`) to this version of the method changed no row under the `--check` rule.

`--check` compares every cell. Only the measured columns from `top_m` to `spill` may differ by one unit of their last printed digit. The counts `buildings` and `shared`, and every word and month, must match exactly.

## Columns

Lengths are metres with one decimal. Shares have two decimals. Held rows keep the match columns from `roof_cover` to `shared` where they exist and leave every height blank.

| Column | Meaning |
| --- | --- |
| `target_id` | Survey id, 2^45 plus the OSM way id. Keep it as text |
| `status` | `lead` or `hold` |
| `confidence` | `high` for one model building on one outline with no notes other than `detail_above_roof`. Otherwise `medium` |
| `flags` | Reasons for a hold, or notes on a lead. Listed below |
| `top_m` | Highest roof point over the outline, above the median ground |
| `eave_m` | Lowest point of each counted roof piece, then the median weighted by plan area. A small porch roof does not pull it down. On a mansard it can be the break line |
| `low_m` | Lowest roof point over the outline |
| `flat_share` | Share of the counted roof area that slopes less than 10 degrees |
| `ground_bpv_m` | Median lidar ground on the outline, metres above sea level in Bpv |
| `ground_low_m`, `ground_high_m` | Lowest and highest ground on the outline, relative to the median. `top_m − ground_low_m` is the height above the lowest side |
| `base_gap_m` | Lowest vertex of the model's base slab minus the lowest lidar ground on the outline |
| `roof_cover` | Share of the outline under counted roof pieces |
| `iou` | Outline against the model footprint: common area divided by joint area |
| `spill` | Share of the model footprint that lies on other outlines |
| `buildings` | Model buildings on the outline |
| `shared` | Outlines that the same model building belongs to |
| `model_month` | Update month of the model building, `yyyymm`. 65 of the 69 leads say 200908, three 201007 and one 201508 |

| Hold flag | Meaning |
| --- | --- |
| `deleted_way` | The way is no longer in OSM (`Survey/Evidence/building-evidence.csv`) |
| `no_model_building` | No model building passes rule 3 |
| `low_roof_cover` | Less than 90% of the outline lies under counted roof pieces |
| `bent_roof_face` | A roof vertex is more than 0.10 m from its plane. None in this run |
| `low_shifted_cover` | Rule 7: the moved outline shares no area with the original, or its roof pieces cover less than 90% of the shared area |
| `moves_with_outline` | Rule 7: a moved outline changes the highest roof point, or the top above its own median ground, by more than 0.5 m |
| `roof_under_2m` | The roof is less than 2 m above the median ground. `Smichov/survey.py` accepts `height_m` from 2 m. These are garages set into the slope |
| `base_far_from_ground` | `base_gap_m` is beyond 3 m. The ground under the outline is not what the model stands on |

| Note on a lead | Meaning |
| --- | --- |
| `shared_model_building` | The model does not separate this outline from its neighbours. The height comes from the roof over this outline only |
| `several_model_buildings` | More than one model building lies on the outline |
| `loose_outline` | `iou` below 0.80 |
| `covers_other_outlines` | `spill` above 0.05 |
| `detail_above_roof` | A roof detail in the model rises more than 0.3 m above `top_m`. Details are never part of `top_m` |
| `mixed_model_months` | The model buildings have different update months |

The thresholds are choices. `iou`, `roof_cover`, `spill` and `shared` are in the table so that a reviewer can apply stricter ones. 42 leads have an `iou` of 0.85 or more.

## Limits

- **Datum.** The model states no height system. Across the 69 leads the model's lowest base vertex is a median 0.1 m below the lowest lidar ground on the outline, between −0.9 and +0.5 m for the middle 80%, and within 1 m for 62. That is consistent with Bpv. It does not prove it, and every height can carry an offset of that size.
- **Age.** 65 of the 69 leads come from model buildings last updated in August 2009. A later extension, a new roof or a demolition is not in the numbers. The ground is from a 2026 release. Its product metadata gives a time span of 2010 to 2025.
- **Ground under buildings.** Bare-earth lidar has no points under a roof. The TIN bridges the gap from the points around it. On a terraced slope the median on the outline can differ from the street side by the amounts in `ground_low_m` and `ground_high_m`.
- **Roof, not ornament.** `top_m` uses roof faces only. Model details such as dormers are left out. Chimneys and aerials are not in the model.
- **No roof shape.** `flat_share`, `top_m` and `eave_m` describe the model's faces. They do not establish gable, hip or mansard for `facades.json`.
- **Matching.** A row joins an OSM-derived outline to the model by overlap alone. The model's building keys, cadastral codes and all address data stay out of the table and the repository.
- **Not run.** No Unity editor or player, and no rebake. Nothing was compared with photographs.

## Using the table

- Keep the measured data separate from the original OSM observations. Document any later selected measurements, geometry changes and credits. The source licences for the model and terrain continue to apply. The project makes the database derived from mapped outlines available under ODbL 1.0 alongside the source used to derive it.
- One way in, after the audit at the top of this file: add `height_m` to `Survey/facades.json` for chosen leads, with the catalogue record as the source URL, licence `CC-BY-4.0` and credit `IPR Praha`. `Smichov/buildings.py` then uses it in place of the tile height, and it already leaves the roof-rise adjustment alone when `height_m` is present. That changes `Houses.bytes`, so the integrator needs to rebake.
- A shipped build that uses the values needs a line in `unity/Notices/CREDITS.txt`. Suggested wording, beside the existing ČÚZK entry:

  ```
  Building heights adapted from IPR Praha • Budovy 3D • data base © IPR Praha • CC BY 4.0.
  IPR Prague data source. Datový podklad © IPR Praha. Sheet Prah 7-3, 2023. We clipped roof faces to mapped outlines
  and measured them above ČÚZK DMR 5G ground.
  https://creativecommons.org/licenses/by/4.0/
  https://opendata.geoportalpraha.cz/maps/7e6316e95cfe4f36ae06bbfb687bf34b
  ```

## Licence and credit

The building model is **Budovy 3D**, data base © IPR Praha. IPR Prague data source. Datový podklad © IPR Praha. Terrain uses ČÚZK, 2026, ZABAGED® DMR 5G. Follow the [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/) above when reusing model and terrain inputs. The tool clips roof faces to mapped outlines and measures heights above lidar ground. The outlines and target identifiers are derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The [derived database](heights.csv) is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The script and synthetic tests contain no original rooftop or lidar files.

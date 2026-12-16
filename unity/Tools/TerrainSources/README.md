# Terrain source probe

An offline check of public Prague height data against the free-drive route. It finds the route extent in S-JTSK, reads LAS, LAZ and XYZ headers and points, reports the axes, units, vertical datum and whether the heights are terrain or surface, checks coverage along the route and compares a terrain profile with `route-elevated.csv`. Python 3 standard library only. It reads local files and prints to stdout. It has no network access and never writes files. Neither the terrain generator nor the geometry generator is touched.

```sh
cd unity/Tools/TerrainSources
python3 -I -m unittest                                   # synthetic fixture, 27 tests
python3 -I terrain_sources.py extent ../Smichov/data/route.csv --margin 50
python3 -I terrain_sources.py inspect PRAH72.zip PRAH73.zip --route ../Smichov/data/route.csv --require-full
python3 -I terrain_sources.py profile PRAH72.las PRAH73.las --route ../Smichov/data/route-elevated.csv --summary
```

Keep downloaded sheets outside the repository. Exit status: 0 for success, 1 when `--require-full` finds a gap and 2 for bad input.

## Sources and reuse terms

The rights text and URLs below come from the research thread's feed reads on 2026-12-16. **This tool did not fetch them again.** From this session, `atom.cuzk.gov.cz` was refused by the network proxy, so the rights text was not re-read here.

| Source | Kind | Rights as stated by the publisher | Credit |
| --- | --- | --- | --- |
| ČÚZK [DMR 5G, S-JTSK](https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml) sheets [PRAH72](https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH72.zip) and [PRAH73](https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH73.zip) | terrain (bare-earth relief) | "žádné podmínky neplatí" (no conditions apply), verbatim from the Atom feed | "ČÚZK" as a courtesy |
| IPR Praha [Digitální model terénu – rastr](https://www.arcgis.com/sharing/rest/content/items/97d2c9c11aa9478cb21b469b8a4f820e/data), listed in the [DCAT feed](https://opendata.geoportalpraha.cz/api/feed/dcat-ap/2.1.1.json) | terrain raster | "CC BY". The feed gives no version and no licence URL | "data base © IPR Praha" (from IPR's open-data page, not from the feed) |
| IPR Praha [Digitální model povrchu – 1m](https://www.arcgis.com/sharing/rest/content/items/a6120ef1652e4df2b1202c1a8ad4e0c7/data) | **surface** (roofs, trees) | "CC BY". No version and no licence URL | "data base © IPR Praha" |

An earlier project note says ČÚZK open data uses CC BY 4.0. The DMR 5G feed states the text above instead. The IPR "CC BY" has no version, so the exact attribution obligations are unknown. **The owner must decide the licence and credit text before any derived table, profile or mesh enters the repository.** This PR adds code and a synthetic fixture only.

The IPR rasters are single ZIPs of about 2.05 GB (DTM) and 1.8 GB (DSM). They are too large for this probe, and the tool does not read GeoTIFF. Use DMR 5G for the route, or crop the IPR rasters elsewhere and export XYZ. The pixel size of the IPR DTM is not stated in the feed.

## Reading the data

- **Route extent.** Route longitude and latitude become EPSG:5514 through a Krovak projection on the Bessel 1841 ellipsoid with the 7-parameter Helmert transformation "S-JTSK to WGS 84 (1)" (570.8, 85.7, 462.8 m; 4.998, 1.587, 5.261″; 3.56 ppm; position vector, about 1 m accuracy). The tests compare five points with PROJ 9.8.1, and agree within 1 mm (test tolerance 5 mm). `sjtsk_to_game` maps back to the game frame through `../Smichov/data/projection.py`: X east and Z north in metres from Anděl, Y up.
- **Axes.** EPSG:5514 stores east and north, and both are negative in Czechia: the route is near east −744 500 m, north −1 045 500 m. The older S-JTSK convention (EPSG:5513 or 2065) stores positive Y westing and X southing, sometimes with southing first. `classify_axes` recognises all three by magnitude and converts to EPSG:5514. Anything else, such as UTM, is refused.
- **Terrain or surface.** LAS classes decide when present: 2 ground, 9 water, 11 road and 8 count as terrain. Classes 3–6, 10 and 17 count as surface. `profile` keeps only terrain classes. Class 8 is "model key-point" in LAS 1.0–1.3 and reserved in 1.4. DMR 5G uses it for all points, so treating it as terrain relies on the product definition. With no usable classes, the file or folder name decides (DMR/DTM terrain, DMP/DSM surface), and the report labels it an assumption.
- **Units and datum.** An embedded GeoTIFF key or WKT is preferred. Without one, the report says "assumption" and only checks that heights fit Prague in metres above sea level (150–450 m). Bpv (EPSG:5705) can't be told apart from another national datum this way, because the offsets are well below a metre.
- **Coverage.** The route is sampled every `--step` metres. With readable points, a sample counts when a point lies within `--radius`. For LAZ, only the header bounding box can be checked. Gaps are listed as along-route intervals.
- **Profile.** Inverse-distance weighting of terrain points within `--radius` of each sample, aligned to the repo height at the first sample. No triangulation, so it differs slightly from the research thread's linear interpolation.

## What was measured, by whom

Measured with this tool on 2026-12-16 from the research thread's local copies of PRAH72 and PRAH73. Those files are not in the repo. The LAZ points were decompressed outside the repo with laspy 2.7.0 for the profile only:

- Both sheets: LAS 1.4, point format 6, scale 0.01 m. **No CRS, WKT or GeoKey VLR**: only the `laszip encoded` VLR. So EPSG:5514 comes from the feed path (`epsg-5514`) and the coordinate magnitudes, and Bpv comes from the national metadata record that the research thread cited. Neither is stated in the file.
- PRAH72 header box: east −745 000 to −742 500, north −1 046 000 to −1 044 000, height 186.01–295.70 m, 436 823 points. PRAH73: north −1 048 000 to −1 046 000, height 186.70–309.52 m, 554 938 points. Every point in both sheets is class 8.
- Mean spacing from point density: 3.38 m (PRAH72) and 3.0 m (PRAH73). All 409 route samples have a point within 10 m.
- Profile along `route-elevated.csv` (samples at most 10 m apart, 6 m IDW radius): end minus start 92.26 m against the repo's 87.73 m. Lidar minus repo ranges from −8.00 m at 2,267 m to +5.50 m. RMS 3.62 m. Steepest 10 m grade 11.9 % at 2,817 m.

Reported by the research thread on 2026-12-16 with its own scripts (scipy linear interpolation, route every 10 m) and **not reproduced exactly here**: total climb 92.27 m (repo 87.73 m), lidar minus repo −7.99 m at 2,266 m to +5.41 m at 2,916 m, RMS 3.47 m, steepest 14.1 % at 2,820 m, nearest-neighbour point spacing about 3.2 m. The climb and the low extreme agree with this tool. The RMS, high extreme and steepest grade differ because of sampling and interpolation. The research thread also notes a 3.3 m dip on Radlická (562–912 m) that may be ground beside a raised road. Bare-earth lidar does not measure bridge or ramp decks. Survey the road deck before replacing heights.

## Limits

- LAZ points need an external decompressor. Do the decompression outside the repo, and do not commit the result.
- GeoTIFF, multipatch and DGN aren't read. IPR Budovy 3D (CC BY, "data base © IPR Praha") is a building model, not terrain, and is outside this tool.
- Each source file is read into memory, with ZIP members capped at 1 GiB. A route-sized pair of DMR 5G sheets (about 30 MB uncompressed) takes about a second.
- The synthetic fixture is a made-up route and a tilted plane with roofs, trees and a hole. It tests the logic, not real-world accuracy.

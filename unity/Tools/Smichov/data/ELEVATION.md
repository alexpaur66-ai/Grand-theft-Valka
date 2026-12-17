# Smíchov road height

The fitted road climbs **92.30 m** over 3,198.884 m from the east end of Plzeňská to Pod Děvínem at K Závěrce. Unity Y measures metres above the first point. X and Z still follow the same 183 mapped positions.

| Distance along route | Location | Modelled height above the start |
| ---: | --- | ---: |
| 0 m | Plzeňská near Anděl | 0 m |
| 215 m | Turn onto Radlická | 2.7 m |
| 1,271 m | Start of Křížová | 10.1 m |
| 2,068 m | Turn onto Na Konvářce | 23.6 m |
| 2,427 m | Start of Pod Děvínem | 55.8 m |
| 2,644 m | Kroupova | 69.4 m |
| 3,199 m | K Závěrce | 92.3 m |

## How the game uses terrain data

**ČÚZK, 2026** · [DMR 5G ground data, PRAH72 and PRAH73](../../TerrainEvidence/README.md) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [ČÚZK terms](https://www.cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx). We use the January 2026 release year. The evidence notes distinguish survey age, file creation and release, and explain why we retained the stricter terms in the product metadata. The alignment and derived street data are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0.

We interpolated the bare-earth terrain at 800 positions spaced 4 m apart along the alignment. The last regular position is at 3,196 m. We evaluated the road end separately. [The fit](../route_heights.py) smooths changes in slope, fixes the ends and limits steep sustained grades near parking areas. The fitted station grades range from −3.84% to +9.52%. Wheel contact depends on the actual triangles below the car.

The ground beside the road is the same DMR 5G bare earth, linearly interpolated on the 2 m district grid ([ground-dmr5g.csv.gz](ground-dmr5g.csv.gz), built by [derive_ground.py](../../TerrainEvidence/derive_ground.py)). The carriageway is level across within 5 m of the centre line and eases into the measured cross slope by 12 m. A smooth offset field keeps the road on the fitted profile. Building pads level the ground under each footprint and fade out within 6 m. The apron of Zlatý Anděl is preserved. The [inferred garden paths](entrance-paths.json) are pinned so a terrain change cannot move the paved layout. Retaining walls are not modelled, so banks are smooth slopes. Stopgaps keep earlier game heights where fixed interiors or doors were built on them. [kept-ground.json](kept-ground.json) holds the earlier ground in three zones: the fictional Na Konvářce west garden set (both garden houses, the walk-in Hill flat and its steps; about 2,600 m², up to 10.5 m below the lidar bank, temporary until the set is lifted onto the measured ground), the Nádražní tram terminus platform (a permanent platform pad at the alighting doors), and the Fotografie shop front at Anděl (temporary until the door, landing and interior are lowered 0.47 m to the lidar pavement). `buildings.FIXED_BASES` keeps the base of the Anděl house that holds the City flat. `geometry.level_aprons()` levels two paved areas: the Radlická service apron (median lidar height) and the drivable Pod Děvínem hill garage floor with its apron, which stays level with the route road at the door (70.30 m above the start); the fill of up to about 4.4 m under its downhill edge is an estimated appearance. Streets and pavements stay on the lidar grade in both places. [Side-street grading](../Grading.md) limits banking and twisting. We retained the original building footprints and pedestrian paths. The [parking layout](../../Fleet/README.md) now gives the GT more room on the return drive.

The root-mean-square difference between the tyre surface and the source profile is 0.104 m over 800 stations. On the old radar reference the difference was 3.471 m. Between 1,800 m and 2,400 m it fell from 6.609 m to 0.074 m. These figures measure how closely the model follows its input. Real carriageways may be offset from the trace. The ground data cannot resolve individual curbs, lane camber, driveways or road decks. The tunnel connections on Radlická still merit field checks.

## Rebuild the drive

From the repository root, use the [district dependencies and bake order](../README.md#rebuild-affected-assets). Keep the original radar table as the comparison input to the terrain tools.

```sh
python3 unity/Tools/Smichov/route_heights.py --check
python3 unity/Tools/Smichov/check_route_heights.py
python3 -I unity/Tools/Editor/probe_positions.py
```

For a source change, review the hashes, station alignment, bridge and tunnel flags in `route_heights.py`. Use `--write` to update the runtime Route.csv. Refit the local grades and rebuild dependent assets including the tram track. Update both arrays of reflection positions with `python3 -I unity/Tools/Editor/probe_positions.py --write`. [Capture the 48 faces](../../Editor/Reflections.md) before running the checks above and testing both driving directions.

## Original radar reference

The section below documents the original 87.73 m estimate in `route-elevated.csv`. The district no longer uses the radar grid. The game reads the newer profile from `Resources/Smichov/Route.csv`.

### Radar data and attribution

**Terrain** comes from the NASA/NGA Shuttle Radar Topography Mission (SRTM), February 2000, distributed by USGS as public domain elevation data. See the [USGS EROS SRTM archive](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm). The three-arcsecond SRTM grid samples the surface about every 60 metres east to west and 93 metres north to south at this latitude. The mission predates recent developments in Smíchov.

The working copy of the N50E014 HGT tile was obtained from an [archived copy dated March 2014](https://github.com/swistak35/uwr_basics_of_graphics/blob/20c68edd66dd7c74b63eb829588ca94b3538f60f/zadanie5mapa/zadanie5mapa/maps/n50e014.hgt). It is a 1,201 × 1,201 grid of signed big-endian integers in metres. The tile name, grid and unfilled voids match the [historical SRTM3 index](https://github.com/klamann/maps4cim/blob/d3c38e9fba419ff6ab1d42fee7912e6bdf3fc680/maps4cim-core/src/test/resources/srtm/Eurasia.html). The mirror omits the original archive metadata, so its exact product revision is uncertain. Only elevation measurements were taken. No third-party project code or art is included.

- HGT SHA-256 `d0f5378bae428b0772aa2fcabc3ac020bc142a69193c3245474d8e244f285444`
- CSV crop SHA-256 `5cbf13da7a34285b23ffec03996e4c84a5af5d010d3a49a11208899050532c49`

**Route** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The combined route table uses the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See the adjacent route source notes for the horizontal geometry.

### Radar reference rebuild

Run this from the directory containing the script and grid. The input is the ordered route CSV. An existing Y column is replaced. No network connection or Python libraries beyond the standard library are required.

```sh
python3 elevation.py route.csv route-elevated.csv
```

To reconstruct the crop, add `--crop N50E014.hgt` to the command using the [source bytes](https://raw.githubusercontent.com/swistak35/uwr_basics_of_graphics/20c68edd66dd7c74b63eb829588ca94b3538f60f/zadanie5mapa/zadanie5mapa/maps/n50e014.hgt). The script checks the tile hash first.

The 61-column by 55-row crop covers 14.375° to 14.425° E and 50.040° to 50.085° N inclusive. Row zero is north. Column zero is west. Each increment is 1/1200°. Heights of –32768 mark six missing samples near the river. None touches the bilinear interpolation neighbourhood of the road. The script refuses to interpolate through missing cells.

### Radar processing and limits

1. Interpolate the ordered road at intervals of at most 4 m. Bilinearly sample the radar grid. This makes filtering independent of node spacing.
2. In the lower, dense part of Smíchov, use a 166 m Gaussian baseline. Reduce 80% of any positive departure more than 1.5 m above that baseline, then smooth the result with a 158 m Gaussian. This reduces the influence of rooftops and canopy. Individual buildings cannot be distinguished at this resolution.
3. Blend to an 86 m Gaussian on the unmodified samples between 1,200 and 1,730 m along the road. Continue with the shorter filter up the hill. Gaussian distances are standard deviations. Endpoints are reflected to avoid artificial drops at either end.
4. Sample the profile at the 183 original nodes, subtract the initial height, and retain three decimals for smooth interpolation. Only Y changes. In this version the steepest uphill segment is about 11.1% and the steepest descent is about 0.3%.

At these nodes the median change from unfiltered radar heights is 2.4 m and the largest change is 6.8 m. These values describe filtering. They do not measure accuracy. Roof and tree returns, coarse sampling and subsequent construction may cause larger errors. Use the audible and visible climb as a landscape cue. For a surveyed model, compare against modern bare-earth LiDAR and measure the road deck independently.

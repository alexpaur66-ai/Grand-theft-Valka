# Smíchov road height

The climb from Anděl to the K Závěrce end of Pod Děvínem is approximately **88 metres** in this model. Unity Y is in metres relative to the starting point. The height is a smoothed estimate of the landscape. Street-level measurements, ramps, tunnels and the clearance under bridges require separate survey data.

| Distance along route | Location | Estimated height above the start |
| ---: | --- | ---: |
| 0 m | Plzeňská near Anděl | 0 m |
| 215 m | Turn onto Radlická | 1 m |
| 1,271 m | Start of Křížová | 8 m |
| 2,068 m | Turn onto Na Konvářce | 30 m |
| 2,427 m | Start of Pod Děvínem | 57 m |
| 2,644 m | Kroupova | 70 m |
| 3,199 m | K Závěrce | 88 m |

## Data and attribution

**Terrain** comes from the NASA/NGA Shuttle Radar Topography Mission (SRTM), February 2000, distributed by USGS as public domain elevation data. See the [USGS EROS SRTM archive](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm). The three-arcsecond SRTM grid samples the surface about every 60 metres east to west and 93 metres north to south at this latitude. The mission predates recent developments in Smíchov.

The working copy of the N50E014 HGT tile was obtained from an [archived copy dated March 2014](https://github.com/swistak35/uwr_basics_of_graphics/blob/20c68edd66dd7c74b63eb829588ca94b3538f60f/zadanie5mapa/zadanie5mapa/maps/n50e014.hgt). It is a 1,201 × 1,201 grid of signed big-endian integers in metres. The tile name, grid and unfilled voids match the [historical SRTM3 index](https://github.com/klamann/maps4cim/blob/d3c38e9fba419ff6ab1d42fee7912e6bdf3fc680/maps4cim-core/src/test/resources/srtm/Eurasia.html). The mirror omits the original archive metadata, so its exact product revision is uncertain. Only elevation measurements were taken. No third-party project code or art is included.

- HGT SHA-256 `d0f5378bae428b0772aa2fcabc3ac020bc142a69193c3245474d8e244f285444`
- CSV crop SHA-256 `5cbf13da7a34285b23ffec03996e4c84a5af5d010d3a49a11208899050532c49`

**Route** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The combined route table uses the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See the adjacent route source notes for the horizontal geometry.

## Offline rebuild

Run this from the directory containing the script and grid. The input is the ordered route CSV. An existing Y column is replaced. No network connection or Python libraries beyond the standard library are required.

```sh
python3 elevation.py route.csv route-elevated.csv
```

To reconstruct the crop, add `--crop N50E014.hgt` to the command using the [source bytes](https://raw.githubusercontent.com/swistak35/uwr_basics_of_graphics/20c68edd66dd7c74b63eb829588ca94b3538f60f/zadanie5mapa/zadanie5mapa/maps/n50e014.hgt). The script checks the tile hash first.

The 61-column by 55-row crop covers 14.375° to 14.425° E and 50.040° to 50.085° N inclusive. Row zero is north. Column zero is west. Each increment is 1/1200°. Heights of –32768 mark six missing samples near the river. None touches the bilinear interpolation neighbourhood of the road. The script refuses to interpolate through missing cells.

## Processing and limits

1. Interpolate the ordered road at intervals of at most 4 m. Bilinearly sample the radar grid. This makes filtering independent of node spacing.
2. In the lower, dense part of Smíchov, use a 166 m Gaussian baseline. Reduce 80% of any positive departure more than 1.5 m above that baseline, then smooth the result with a 158 m Gaussian. This reduces the influence of rooftops and canopy. Individual buildings cannot be distinguished at this resolution.
3. Blend to an 86 m Gaussian on the unmodified samples between 1,200 and 1,730 m along the road. Continue with the shorter filter up the hill. Gaussian distances are standard deviations. Endpoints are reflected to avoid artificial drops at either end.
4. Sample the profile at the 183 original nodes, subtract the initial height, and retain three decimals for smooth interpolation. Only Y changes. In this version the steepest uphill segment is about 11.1% and the steepest descent is about 0.3%.

At these nodes the median change from unfiltered radar heights is 2.4 m and the largest change is 6.8 m. These values describe filtering. They do not measure accuracy. Roof and tree returns, coarse sampling and subsequent construction may cause larger errors. Use the audible and visible climb as a landscape cue. For a surveyed model, compare against modern bare-earth LiDAR and measure the road deck independently.

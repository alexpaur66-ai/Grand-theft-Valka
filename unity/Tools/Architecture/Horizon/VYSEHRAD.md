# Vyšehrad from Na Konvářce

From the southern pavement, look northeast toward the Basilica of Saints Peter and Paul. A few steps along the road change the view. From the Pankrác reference eye `(34.2, 54.157, −2108.19)`, garage `35184422304175` hides the spires behind its roof. At `(32.697, 54.129, −2104.482)`, about four metres away and 1.65 m above the pavement, both appear above the hill. [Compare the two views](../../../../docs/unity/Na-Konvarce-skyline.jpg).

## Mapped features

The centre of the basilica is about 1,593 m from the first eye at 37.442° clockwise from north. The spire centres are about 16.9 m apart, which gives just 0.335° of separation from the street. Heights in the map describe the whole part relative to its base. The points where the spires taper and the colours of the roof and masonry are estimates.

| Part | Centre X, Z (m) | Minimum rectangle (m) | Tile height above base | Estimated top Y | Elevation at original eye |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parent footprint | 1002.52, −843.60 | 30.61 × 56.16 | 11 m | 43.35 m | −0.389° |
| Nave | 1004.62, −844.11 | 10.94 × 52.42 | 27 m | 59.35 m | +0.186° |
| North aisle | 1005.93, −834.49 | 8.82 × 39.27 | 17 m | 49.35 m | −0.172° |
| South aisle | 1002.71, −853.72 | 8.64 × 35.23 | 17 m | 49.35 m | −0.174° |
| North spire | 982.86, −834.33 | 5.95 × 6.58 | 60 m | 92.35 m | +1.377° |
| South spire | 981.81, −851.19 | 5.95 × 6.78 | 60 m | 92.35 m | +1.390° |

Seven elevations from NASA/NGA SRTM inside the park and at least 15 m clear of mapped roofs give a median base of 228 m, or Y 32.35 m above the Anděl datum. The samples range from 219 to 233 m. Radar can include roofs and trees. Even a small difference in the base estimate can affect the view of the nave.

The mapped cliff edge and bare-rock area inform the [near layer](RIDGE.md#texture-and-draw-cost) at X 982 m. Its trees, rock exposure, shadows and the small features of the church are original artwork. The mapped points for the ramparts give no wall heights. The cliff in the scene represents natural rock.

## Verification

The [data](vysehrad.json) use the pinned [Protomaps extract](../../Smichov/data/SURROUNDINGS.md) and [SRTM tile](../../Smichov/data/ELEVATION.md). From the repository root with the documented Python dependencies, run the following command.

```sh
python3 -B unity/Tools/Architecture/Horizon/vysehrad.py /path/to/prague.pmtiles /path/to/N50E014.hgt --check
```

Geography © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), derived data under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Terrain uses NASA/NGA SRTM distributed by USGS. See [the skyline study](RIDGE.md) for limitations and the full rebuild.

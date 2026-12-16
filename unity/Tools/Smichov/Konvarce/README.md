# Na Konvářce frontage survey (task 35)

The longest run of bare samples on the climb is **left at 2,145–2,200 m**. On the right it is **2,333–2,363 m**. These are candidates for the [task 35](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7770944195) driver’s-seat review. This tool checks the district in plan view. It produces no images and cannot establish what a driver sees.

```sh
python3 -I unity/Tools/Smichov/Konvarce/frontage.py           # rewrite gaps.csv and samples.csv
python3 -I unity/Tools/Smichov/Konvarce/frontage.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Smichov/Konvarce
```

The survey runs offline with the Python 3 standard library.

## Where to look

Coordinates are on the centre line in metres, +X east and +Z north. Left and right follow the drive uphill from Křížová to Pod Děvínem. The table shows the three longest runs per side.

| Side | Stations (m) | Bare samples | From X, Z | To X, Z | Grade | Mapped land cover | Building hits at 15–45 m |
| --- | --- | ---: | --- | --- | ---: | --- | --- |
| Left | 2,145–2,200 | 56 | 66.62, −1853.63 | 15.68, −1865.83 | 8.9% | residential | 35, nearest 18.0 m |
| Left | 2,109–2,143 | 35 | 85.37, −1823.36 | 68.15, −1852.33 | 8.6% | residential | 12, nearest 38.1 m |
| Left | 2,202–2,233 | 32 | 13.76, −1865.28 | −14.65, −1852.93 | 9.3% | residential | 20, nearest 18.5 m |
| Right | 2,333–2,363 | 31 | −73.15, −1884.73 | −57.76, −1910.47 | 9.5% | residential | 30, nearest 17.1 m |
| Right | 2,400–2,427 | 28 | −35.13, −1939.53 | −28.63, −1964.65 | 8.8% | residential | 0 |
| Right | 2,141–2,165 | 25 | 69.52, −1850.89 | 49.90, −1864.36 | 8.7% | forest | 0 |

Tree trunks about 11 m from the centre line at stations 2,144 and 2,201 separate those three left runs. The last column counts sample rays that reach a building footprint in a separate check using only buildings and extending the ray from 15 to 45 m. These hits do not affect the gap ranking.

The **south continuation** starts at station 0 at the junction, facing south. Longest left run (53 samples) at 29–81 m, from (−20.06, −1992.65) to (1.82, −2039.65). Longest right run (57 samples) at 94–150 m, from (8.55, −2050.77) to (34.91, −2100.04). Z near −2100 marks the original survey extent. The survey makes no claim about where the road ends or the frontage beyond this point.

| Stretch and side | Samples | Bare | Building | Garden | Tree trunk | Fixture |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Route left | 360 | 270 | 82 | 0 | 3 | 5 |
| Route right | 360 | 204 | 109 | 35 | 7 | 5 |
| South left | 151 | 123 | 27 | 0 | 1 | 0 |
| South right | 151 | 125 | 14 | 11 | 1 | 0 |

## How to read the CSVs

- [samples.csv](samples.csv) records both sides at whole metres, including 2,068 and 2,427 on the route and 0 through 150 on the original south way. At each station the survey tests the entire perpendicular segment from 3.5 to 15 m off the centre line. Contact at either end, grazing an edge or starting inside counts. Courtyard interiors are open. The closest hit wins before rounding `hit_d` to 0.1 m. `bare` means no footprint or garden, tree trunk or fixture collision intersects this segment. Parked cars are checked independently across the full segment. Land cover is sampled at its midpoint.
- [gaps.csv](gaps.csv) ranks runs of at least four consecutive bare samples on the same side. Both station endpoints count. `length_m` estimates coverage as sample count × 1 m, so 2,145–2,200 gives 56 samples with 55 m between the first and last. `parked_car_m` counts those samples with a car. `facing_deg` gives the compass bearing towards that side at the middle sample. `grade_pct` uses the route height difference divided by the station difference. The south way has no height profile here.

## Inputs and limits

| Committed file | Used for |
| --- | --- |
| [Route.csv](../../../Assets/PragueDrive/Resources/Smichov/Route.csv) | Drive line, stations and current fitted heights |
| [roads.json](../data/roads.json) | Original south continuation, way `35184408235286` |
| [buildings.json](../data/buildings.json), [landuse.json](../data/landuse.json) | Footprints with holes, mapped land cover |
| [garden-collisions.json](../data/garden-collisions.json), [foliage-collisions.json](../data/foliage-collisions.json), [fixture-collisions.json](../data/fixture-collisions.json) | Garden fences and beds, tree trunks, street fixtures |
| [fleet-collisions.json](../data/fleet-collisions.json) | Parked cars |

Spatial data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), including extracts via Protomaps. The survey CSVs are derived data under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [route](../data/SOURCES.md) and [surroundings](../data/SURROUNDINGS.md). Grades use the [fitted profile](../data/ELEVATION.md) derived from ČÚZK DMR 5G, 2026 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

Features can fall between stations. Terrain, banks, shrubs and canopies can fill a view despite a bare sample. Use the baked ground for fitting geometry.

The [garden boundaries](../Gardens.md) and much of the [planting](../foliage-design.md) are inferred artwork. A separate live OSM check reported on 2026-12-16 found two retaining walls and one gate in the area (14.4024, 50.0525 to 14.4062, 50.0562). The closest reported wall, way 542664297, approached the route before this stretch near station 2,056. That query is outside the committed inputs. Preserve forests, open ground and access routes. Neither a gap nor a residential land-cover label verifies a real property boundary.

## What the driver sees

![Six uphill views of Na Konvářce from the GT eye position](../../../../docs/unity/Na-Konvarce-survey.jpg)

The separate visual check at [c3862e6](https://github.com/alexpaur66-ai/Grand-theft-Valka/commit/c3862e63d69379423e7eb9c49dbf942d15f4e862) shows a garage and open grassy slope at 2,178 m, and a door high on the bank at 2,335 m. Retain the garage approach, tree trunks and access to that door. Consider short, stepped edges near the houses and space for planting either side of the entrance.

To match the [GT eye positions](../../Survey/Views/README.md), call `Route.eye` at the six labelled stations. In reading order the yaw offsets are −25°, −29°, −27°, −28°, +29° and +30°. Pitch is 2° above horizontal and vertical field of view is 68° at 16∶9. The offline Vulkan renderer uses the game's baked geometry, shaders and simulated walkers. It omits the cockpit, moving traffic, wind, interface and Unity post-processing. These views document the model and do not verify real-world appearances or Windows performance.

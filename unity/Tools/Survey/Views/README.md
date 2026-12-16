# Driver-eye reference views for the roof-coverage shortlist

Task 34 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7760244193). For each of the top 20 targets in [RoofCoverage](../../RoofCoverage/README.md), suggest one camera at the GT driver's eye on the drive line: station, position, direction, field of view, a confidence level and occlusion warnings. A second table lists pairs of targets that one camera can frame together.

```sh
python3 -I unity/Tools/Survey/Views/views.py           # rewrite views.csv and shared.csv
python3 -I unity/Tools/Survey/Views/views.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Survey/Views
```

Python 3 standard library only. The generator runs offline against the committed data.

## Inputs, all already in the repository

| File | Used for |
| --- | --- |
| `unity/Tools/RoofCoverage/coverage.csv` | The ranked top 20 and their closest route station |
| `unity/Tools/Smichov/data/buildings.json` | Footprints of the targets and of every other building, as 2D occluders |
| `unity/Tools/Smichov/data/furniture.json` | Mapped trees, for a sight-line warning only |
| `unity/Assets/PragueDrive/Resources/Smichov/Route.csv` | Runtime route stations and the drive line's X and Z coordinates |
| `unity/Assets/PragueDrive/Resources/Smichov/Ground.bytes` | Height of the baked asphalt and cobble triangles under the eye |
| `unity/Assets/PragueDrive/Cabin/GtCabin.cs`, `CabinLook.cs` | Driver's eye offset (0.361 m left, 0.090 m back, 1.085 m up), 68° vertical seat FOV and aspect-dependent mouse look |

## Conventions

Metres, +X east, +Y up, +Z north, as in the route table. `yaw_deg` is a compass bearing clockwise from north, which is also Unity's yaw about +Y for a camera facing +Z. `relative_yaw_deg` is the same direction relative to the car's uphill heading, positive to the right. `look_reachable` says whether the seat view's mouse look can centre that bearing in plan view. At 16:9, the 68° vertical seat FOV gives a 100.3° horizontal FOV and about ±39.8° of mouse look. `hfov_deg` suggests a crop with 8° added to the visible span, between 30° and the seat's horizontal limit. `vfov_deg` is the matching 16:9 vertical value for a Unity `Camera.fieldOfView`. `eye_y` is the baked pavement height at the eye's X and Z plus 1.085 m.

## Method

1. Sample stations every 2 m within 80 m of the target's closest station. Put the car on the drive line and interpolate the baked pavement below the offset eye. Skip stations where the eye falls outside the asphalt and cobble surface.
2. Sample every 0.5 m along the target's walls that face the eye (exterior rings are counterclockwise, so the outward side is known).
3. A sample is hidden if the straight sight line crosses any other footprint or another edge of the target itself (concave footprints hide their own wings). Building heights are ignored, so a low garage counts as a full wall.
4. Prefer stations where at least half the facing walls are visible and the seat can centre the full span with its framing margin. Within that preference, score by visible fraction × how well the visible span fills 45° × a penalty for exceeding the seat FOV. Tie scores go to the station nearest the target's closest station. When seat framing is unavailable, the geometric score can still suggest a reference view.
5. Confidence: **high** if at least 80% of the facing walls are visible and there is no warning, **medium** if at least 50%, otherwise **low**. It rates the geometry only.

A pair shares an angle when both targets are within their search windows, each shows at least half its facing walls and their combined span fits the seat's horizontal FOV with the margin. Choose one station per pair, giving priority to a reachable combined bearing before comparing the lower of the two targets' geometric scores.

## Result

Ten views have high confidence and ten have medium confidence. Seventeen of 20 bearings are within the seat's look range. Ranks 4, 13 and 16 need a camera that can turn farther. Nine have some facing walls hidden by another mapped building (ranks 1, 5, 11 and 13) or another wing of the same footprint (ranks 3, 7, 11, 12, 13, 16 and 17). The central sight-line check issued zero mapped-tree warnings. `shared.csv` lists 31 pairs, 21 within the look range.

On Na Konvářce, rank 4 at 2,222 m has a bearing of 48.4° (113.9° right of the uphill heading). Rank 8 at 2,382 m has a bearing of 105.9° (39.6° left of the uphill heading) and is inside the 16:9 seat-look range. The shortlist yields no shared view on this street.

| Rank | Target | Station m | Yaw ° | Off heading ° | HFOV ° | Nearest m | Visible | Confidence | Warning |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | `35184753018197` | 2698.0 | 343.8 | -33.5 | 62.7 | 6.5 | 0.74 | medium | 1 other mapped building(s) hide 26% of the facing walls |
| 2 | `35184422304318` | 2806.0 | 119.3 | 38.5 | 51.7 | 13.5 | 1.00 | high | – |
| 3 | `35184422304253` | 2542.0 | 342.4 | 37.8 | 48.5 | 16.4 | 0.84 | medium | the target's own wings hide 16% of the facing walls |
| 4 | `35184422304438` | 2222.0 | 48.4 | 113.9 | 87.5 | 7.9 | 1.00 | medium | outside the seat view's ±39.8° look range |
| 5 | `35184538896363` | 2902.0 | 81.2 | 35.1 | 47.7 | 9.0 | 0.93 | medium | 1 other mapped building(s) hide 7% of the facing walls |
| 6 | `35184422304303` | 2752.0 | 116.3 | 35.5 | 49.3 | 8.3 | 1.00 | high | – |
| 7 | `35184422304320` | 2846.0 | 114.4 | 37.6 | 42.2 | 16.5 | 0.90 | medium | the target's own wings hide 10% of the facing walls |
| 8 | `35185747734297` | 2382.0 | 105.9 | -39.6 | 33.9 | 12.2 | 1.00 | high | – |
| 9 | `35184422304316` | 2840.0 | 37.2 | -39.6 | 48.6 | 12.9 | 1.00 | high | – |
| 10 | `35184422304289` | 2778.0 | 44.7 | -36.1 | 50.3 | 6.5 | 1.00 | high | – |
| 11 | `35184422304440` | 2892.0 | 96.7 | 38.5 | 40.1 | 14.7 | 0.65 | medium | 1 other mapped building(s) and the target's own wings hide 35% of the facing walls |
| 12 | `35184422304274` | 2486.0 | 317.4 | 37.4 | 39.6 | 17.3 | 0.79 | medium | the target's own wings hide 21% of the facing walls |
| 13 | `35184422304285` | 2784.0 | 198.8 | 118.0 | 62.7 | 10.1 | 0.68 | medium | 1 other mapped building(s) and the target's own wings hide 32% of the facing walls; outside the seat view's ±39.8° look range |
| 14 | `35184422304214` | 2870.0 | 115.3 | 38.5 | 51.0 | 11.8 | 1.00 | high | – |
| 15 | `35184422304298` | 2688.0 | 56.1 | 38.9 | 46.2 | 8.4 | 1.00 | high | – |
| 16 | `35184422304290` | 2736.0 | 164.5 | 107.5 | 55.9 | 9.1 | 0.98 | medium | the target's own wings hide 2% of the facing walls; outside the seat view's ±39.8° look range |
| 17 | `35184422304273` | 2448.0 | 241.0 | -39.4 | 42.4 | 27.4 | 0.94 | medium | the target's own wings hide 6% of the facing walls |
| 18 | `35184422304286` | 2778.0 | 117.5 | 36.7 | 43.6 | 7.7 | 1.00 | high | – |
| 19 | `35184422304300` | 2652.0 | 20.6 | 39.1 | 34.2 | 11.6 | 1.00 | high | – |
| 20 | `35184760471952` | 3184.0 | 308.0 | 31.7 | 40.4 | 9.8 | 1.00 | high | – |

## Limits

- The eye height and bearing approximate a level, stationary car on the route centreline. The live seat camera follows tyre contact, pitch and roll. A lane offset, cockpit trim or the height of a target above the road can change the framing.
- Terrain is not an occluder. The hill section climbs steeply, so a bank or retaining wall can hide a facade the table calls visible.
- Walls, fences, hedges, parked cars and unmapped trees are absent. Tree crowns use an assumed 2.5 m radius.
- Footprint outlines are simplified tiles from OSM via Protomaps (see [SURROUNDINGS.md](../../Smichov/data/SURROUNDINGS.md)). A suggested camera frames a footprint, not a verified house.
- Garages near the road (ranks 4, 5, 6, 8, 10, 15, 18, 20) fill wide angles at short range, as in RoofCoverage.

## Licence

The map-derived data in `views.csv` and `shared.csv` is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Eye heights interpolate the game's paved triangles and add the seat offset. The [road bake's height profile](../../Smichov/data/ELEVATION.md) uses ČÚZK, 2026, DMR 5G sheets PRAH72 and PRAH73. [ČÚZK terms](https://www.cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

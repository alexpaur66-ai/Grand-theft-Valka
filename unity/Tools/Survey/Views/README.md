# Driver-eye reference views for the roof-coverage shortlist

Task 34 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7760244193). For each of the top 20 targets in [RoofCoverage](../../RoofCoverage/README.md), suggest one camera at the GT driver's eye on the drive line: station, position, direction, field of view, a confidence level and occlusion warnings. A second table lists pairs of targets that one camera can frame together.

```sh
python3 -I unity/Tools/Survey/Views/views.py           # rewrite views.csv and shared.csv
python3 -I unity/Tools/Survey/Views/views.py --check   # fail if either is stale
python3 -I -B -m unittest discover -s unity/Tools/Survey/Views
```

Standard library only, about one second. No network, photos, addresses or new datasets.

## Inputs, all already in the repository

| File | Used for |
| --- | --- |
| `unity/Tools/RoofCoverage/coverage.csv` | The ranked top 20 and their closest route station |
| `unity/Tools/Smichov/data/buildings.json` | Footprints of the targets and of every other building, as 2D occluders |
| `unity/Tools/Smichov/data/furniture.json` | Mapped trees, for a sight-line warning only |
| `unity/Tools/Smichov/data/route-elevated.csv` | Drive line position, height and heading |
| `unity/Assets/PragueDrive/Cabin/GtCabin.cs`, `CabinLook.cs` | Driver's eye offset (0.361 m left, 1.085 m up), 68° vertical seat FOV, ±40° mouse look |

## Conventions

Metres, +X east, +Y up, +Z north, as in the route table. `yaw_deg` is a compass bearing clockwise from north, which is also Unity's yaw about +Y for a camera facing +Z. `relative_yaw_deg` is the same direction relative to the car's heading, positive to the right. `look_reachable` says whether the seat view's mouse look can reach it. `hfov_deg` is the visible span plus 8°, between 30° and the seat's 100.3° (68° vertical at 16:9). `vfov_deg` is the matching 16:9 vertical value for a Unity `Camera.fieldOfView`. `eye_y` is the route height plus 1.085 m.

## Method

1. Stations every 2 m within 80 m of the target's closest station. The car sits on the drive line, so the eye is 0.361 m left of it. Real lane position is not modelled.
2. Sample every 0.5 m along the target's walls that face the eye (exterior rings are counterclockwise, so the outward side is known).
3. A sample is hidden if the straight sight line crosses any other footprint or another edge of the target itself (concave footprints hide their own wings). Building heights are ignored, so a low garage counts as a full wall.
4. Score = visible fraction × how well the visible span fills 45° × a penalty if the span plus margin is wider than the seat view × 0.6 outside the ±40° look range. The highest score wins, ties go to the station nearest the closest station.
5. Confidence: **high** if at least 80% of the facing walls are visible and there is no warning, **medium** if at least 50%, otherwise **low**. It rates the geometry only.

A pair shares a useful angle when, from one station, both targets show at least half their facing walls and both fit in the seat's horizontal view with the margin. For each pair the best station is listed once.

## Result

8 high and 12 medium. 14 of 20 directions are reachable from the seat with mouse look. Six need the camera turned further aside (ranks 4, 8, 12, 13, 16 and 19). Nine have part of their facing walls hidden, by another mapped building (ranks 1, 5, 11, 13) or by another wing of the same footprint (ranks 3, 7, 11, 12, 13, 16, 17). No mapped tree falls within 2.5 m of a chosen central sight line. `shared.csv` lists 31 pairs, 9 of them within the look range.

| Rank | Target | Station m | Yaw ° | Off heading ° | HFOV ° | Nearest m | Visible | Confidence | Warning |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | `35184753018197` | 2698.0 | 343.4 | -33.8 | 63.4 | 6.4 | 0.74 | medium | 1 other mapped building(s) hide 26% of the facing walls |
| 2 | `35184422304318` | 2806.0 | 119.5 | 38.7 | 51.8 | 13.4 | 1.00 | high | – |
| 3 | `35184422304253` | 2542.0 | 342.5 | 37.9 | 48.6 | 16.3 | 0.84 | medium | the target's own wings hide 16% of the facing walls |
| 4 | `35184422304438` | 2220.0 | 41.7 | 107.2 | 98.7 | 8.4 | 1.00 | medium | outside the seat view's ±40° look range; stop and look aside |
| 5 | `35184538896363` | 2902.0 | 81.4 | 35.3 | 47.9 | 8.9 | 0.93 | medium | 1 other mapped building(s) hide 7% of the facing walls |
| 6 | `35184422304303` | 2752.0 | 116.6 | 35.7 | 49.5 | 8.2 | 1.00 | high | – |
| 7 | `35184422304320` | 2846.0 | 114.5 | 37.7 | 42.3 | 16.5 | 0.90 | medium | the target's own wings hide 10% of the facing walls |
| 8 | `35185747734297` | 2394.0 | 61.5 | -73.6 | 73.0 | 5.2 | 1.00 | medium | outside the seat view's ±40° look range; stop and look aside |
| 9 | `35184422304316` | 2840.0 | 37.0 | -39.8 | 48.7 | 12.8 | 1.00 | high | – |
| 10 | `35184422304289` | 2778.0 | 44.5 | -36.3 | 50.6 | 6.4 | 1.00 | high | – |
| 11 | `35184422304440` | 2892.0 | 96.9 | 38.6 | 40.2 | 14.6 | 0.65 | medium | 1 other mapped building(s) and the target's own wings hide 35% of the facing walls |
| 12 | `35184422304274` | 2508.0 | 16.8 | 88.8 | 74.9 | 8.7 | 0.93 | medium | the target's own wings hide 7% of the facing walls; outside the seat view's ±40° look range; stop and look aside |
| 13 | `35184422304285` | 2784.0 | 199.4 | 118.6 | 63.3 | 10.1 | 0.70 | medium | 1 other mapped building(s) and the target's own wings hide 30% of the facing walls; outside the seat view's ±40° look range; stop and look aside |
| 14 | `35184422304214` | 2870.0 | 115.4 | 38.6 | 51.1 | 11.7 | 1.00 | high | – |
| 15 | `35184422304298` | 2688.0 | 56.4 | 39.1 | 46.4 | 8.3 | 1.00 | high | – |
| 16 | `35184422304290` | 2736.0 | 164.8 | 107.7 | 55.9 | 9.1 | 0.98 | medium | the target's own wings hide 2% of the facing walls; outside the seat view's ±40° look range; stop and look aside |
| 17 | `35184422304273` | 2448.0 | 240.9 | -39.5 | 42.4 | 27.3 | 0.94 | medium | the target's own wings hide 6% of the facing walls |
| 18 | `35184422304286` | 2778.0 | 117.8 | 36.9 | 43.8 | 7.6 | 1.00 | high | – |
| 19 | `35184422304300` | 2662.0 | 59.2 | 69.5 | 53.4 | 4.9 | 1.00 | medium | outside the seat view's ±40° look range; stop and look aside |
| 20 | `35184760471952` | 3184.0 | 308.2 | 31.9 | 40.6 | 9.7 | 1.00 | high | – |

## Limits

- Terrain is not an occluder. The hill section climbs steeply, so a bank or retaining wall can hide a facade the table calls visible.
- Walls, fences, hedges, parked cars and unmapped trees are absent. Tree crowns use an assumed 2.5 m radius.
- Footprint outlines are simplified tiles from OSM via Protomaps (see [SURROUNDINGS.md](../../Smichov/data/SURROUNDINGS.md)). A suggested camera frames a footprint, not a verified house.
- Garages near the road (ranks 4, 5, 6, 8, 10, 15, 18, 20) fill wide angles at short range, as in RoofCoverage.

## Licence

Derived from OpenStreetMap data, © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). `views.csv` and `shared.csv` are derived databases under the same licence.

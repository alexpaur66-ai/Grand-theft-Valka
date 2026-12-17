# Parked cars on Na Konvářce

Four hatchbacks line the left kerb on the climb from Křížová to Pod Děvínem. All face uphill with the one-way street. The placements are game design estimates. Neither the exact spaces nor permission to park here have been verified.

| Route station (m) | X (m) | Z (m) | Yaw | Grade | Player clearance on the line | Clearance shifted 30 cm towards car |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2211.17 | 4.391 | −1863.765 | −65.445° | 9.20% | 398 mm | 98 mm |
| 2225.67 | −8.807 | −1857.849 | −66.404° | 9.39% | 456 mm | 156 mm |
| 2346.17 | −64.585 | −1894.971 | 149.494° | 9.59% | 398 mm | 98 mm |
| 2363.67 | −55.570 | −1909.840 | 146.683° | 9.59% | 398 mm | 98 mm |

These are rounded geometric margins. The sweep uses the larger of the GT, crossover and shared collision dimensions on each axis, giving half-width 0.915 m and half-length 2.1346 m. It samples the driving line at 25 cm intervals in both directions using the same symmetric rectangle. The driven replay measures actual poses separately.

## How the spaces were chosen

The [Fleet planner](../../Fleet/parking.py) keeps its normal 1.43 m centreline rule on this part of the route. No model fits at that limit. The separate search here uses the 1.30 m Pod Děvínem limit on selected straight stretches only. It tests both kerbs every half metre across route stations 2068–2427 with all five Fleet bodies.

Of [7,070 poses tried](candidates.csv), 207 passed, all hatchbacks. The [four picks](picks.csv) leave at least 10 m between same-side stations. Picks on opposing sides would require 15 m. The [report](report.json) includes first-failure counts and the exact obstacle boxes. The [inputs](inputs.json) cover crossing and footway ends, bus stop U562Z1, a service road, the three HillHomes doors, two hillside photo views and the Pod Děvínem garage.

Each body sits on the triangulated asphalt used for driving. The greatest hub adjustment is about 1.3 mm against a 35 mm travel limit. The fitted 160 mm lower bumper line clears the road by at least 159 mm. A hypothetical 850 mm kerb-side door swing clears fixed obstacles by at least 487 mm. An open traffic-side door would reach into a centred player's path. These stationary cars keep all doors shut.

## Reproduce

Run from the repository root with the [district Python dependencies](../../Smichov/README.md) and .NET 8.

```sh
python3 -B unity/Tools/MotorPool/HillParking/hill_parking.py --check
python3 -B -m unittest discover -s unity/Tools/MotorPool/HillParking
python3 -B unity/Tools/Fleet/check.py
dotnet run -c Release --project unity/Tools/MotorPool/HillParking/Check
```

The Python tests check the generated picks against the installed fleet, both player envelopes, crowd paths and the actual granite mesh. They require the whole parked box with 40 mm extra space to stay on asphalt and an 800 mm wide strip past it to stay on pavement. The Fleet check additionally measures all 32 tread edges on the four hatches and the height of each contact shadow.

The C# check loads two copies of the same baked district and disables only the selected boxes in one copy. From either direction it drives straight for 12 m using the GT and crossover, first dry on the line, then on wet asphalt 30 cm closer to the parked car. It also walks and sprints along 8 m of pavement beside every car. It checks every frame for matching positions and headings, required surface and absence of collisions with nearby residents. The first integrated bake produced 48 matching pairs and 7,799 matching frames, with minimum side clearances of 97 mm driving and 197 mm walking. For full-route analogue and keyboard runs and the rebake order, see [integration](HOOKS.md).

## Map evidence

OpenStreetMap way 4672709 v18 is one-way uphill, posted at 30 km/h with asphalt. The study found no parking tags on either 4672709 or 1475113265 and no mapped parking area along the climb. The StreetLab Panoramax response (CC BY-SA 4.0) reaches only route metre 2097 here. Image 379e846f-3186-4a55-b334-479c5d4320e8 from 27 February 2026 shows a parking sign and cars near the foot of the climb, without a reliable match to these frontages. No imagery was copied.

Map data © OpenStreetMap contributors, ODbL 1.0. See [elevation sources](../../Smichov/data/ELEVATION.md).

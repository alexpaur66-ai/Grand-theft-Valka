# The garden gate on Na Konvářce

Driving uphill past the fourth parked hatchback, look left at 2,366–2,381 m. The wall follows the climb in five steps. The gate at 2,372.84 m opens onto a short garden path. Follow the stones downhill to a flower bed and a shallow water dish. The public footway continues past the orange box at the uphill end of the wall. Both passages stay open.

## What is known

The [local extract](sources.json) dated 17 December 2026 shows footway 743436344 and garage 1375645465. It records no barrier way here. The stepped wall, hedge, inward-opening iron leaf and garden are original artwork. The gate stands permanently open. It carries no address or resident details. The garage and door approaches used for clearance are the game's inferred approaches.

Footprints, paths and land cover © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), including data via Protomaps. The derived spatial data in [cluster.json](cluster.json) and [sources.json](sources.json) are available under ODbL 1.0. Ground elevations follow ČÚZK DMR 5G, 2026, CC BY 4.0.

The [district land cover](../data/landuse.json) places the gate in residential land. The closest [mapped house](../data/buildings.json) lies about 10.5 m downhill, across existing planting. The path curves toward it and ends in the garden. The house approach, public footway and open hillside beyond the beds stay clear.

## Walking from the car

[Original short threshold](walk-before.jpg) · [Garden walk](walk-after.jpg) · [Watch the seven-second walk](../../../../docs/unity/Na-Konvarce-garden-walk.mp4)

The silent clip follows the walker's simulated camera from the parked GT into the garden at 30 Hz. It uses a static car and offline Vulkan rendering without the interface or moving crowd. The game uses the existing grass for movement and footstep sounds here.

![Leaving the GT and following the path through the gate to the bed](walk-after.jpg)

The six pairs show the same GT, cameras, time, daylight shaders, ground and district assets. Only `Konvarce.bytes` changes. These are offline Vulkan frames at 960 × 540 with 4× MSAA. They follow the production walker at 30 Hz with a 67° vertical field of view. The car uses a static parked pose. Frames 1, 42, 76, 105, 142 and 195 show the approach, passage and arrival in order.

The [replay](Check/Program.cs) checks the four tyres on asphalt, exits to the pavement, follows the bend and returns to the same door. The GT and crossover both complete the 20.27–20.41 m round trip at 30, 60 and 144 Hz. At each frame the full walking body clears every hedge and bed outline by at least 10 cm. To inspect the camera path, run `dotnet run -c Release --project unity/Tools/Smichov/HillGates/Check -- --trace`. The columns are frame, parked X, Z, yaw, walker eye X, Y, Z, yaw and pitch. The seven-second outward leg uses frames 0–209.

## Original gate study

[Before](before.jpg) · [After](after.jpg) · [Plan](plan.png) · [Elevation](elevation.png)

![The approach, gate from the pavement, view from the garden, and downhill view from the footway](after.jpg)

The before and after sheets use the game packs and daylight shaders in an offline Vulkan renderer. Each of the four views was rendered at 1,280 × 720 with 4× MSAA. Read across from the GT on the climb to the pavement, then from behind the gate to the corner. These views check the geometry and sight lines. Unity player performance and live wind still need in-engine verification.

## Fit and movement

The 360 mm thick wall steps up the roughly 9.5% grade. Each coping sits 630 mm above the highest sampled ground under its length. The three capped piers and open leaf have their own hard contacts. The hinges bridge the stile and jamb. [The garden](garden.py) uses 17 weathered flags and three fitted stones against a tile edge. The tops split along the installed terrain triangles, 7 mm above the supporting grass. The path descends 77 cm with the terrain and adds no stair steps. The [fit test](test_gates.py) intersects every tread with its supporting grass triangles to check the height at each grade break. Three beds cover 6.41 m², with low foliage, warm flowers and a level terracotta dish set into the bank. The dish rim stays below 90 mm above ground. The garden and hedges remain passable. Walking and tyre sounds still use the underlying grass surface.

| Measurement | Result |
| --- | ---: |
| Clear opening including the open leaf | 0.990 m |
| Garden walking line from the first flag to the standing point | 6.37 m |
| Minimum garden centre line clearance to stone or planted edges | 0.480 m |
| Straight walk through the gate, centre line to nearest hard or planted edge | 0.436 m |
| Nearest older contact at the footway corner | 0.907 m |
| Hard edge to paving | 0.401 m |
| Footway paving covered by the frontage | 0 m² |
| Door and garage approaches | 2.811 m |
| Parked hatchback at 2,363.67 m, installed 1.73 × 3.824 m box | 2.956 m |
| Downhill porch at way 50215380 | 18.035 m |
| Drive line | 5.551 m |

There is no return wall at the corner. The existing fixture there leaves too little room to add one while keeping 0.90 m clear. A separate replay goes from the pavement through the gate, touches the leaf, returns to the pavement, visits the public footway and comes back to the wall. It covers 51.72–51.92 m at 30, 60 and 144 Hz. Low camera rays stop at all nine contacts. Rising arms clear their measured tops. The replay also checks that the same high rays would be blocked without those tops.

The [hill parking comparison](../../MotorPool/HillParking/README.md) passed 48 paired runs with both cars, walking and sprinting. All four installed hatches stay in place. Only 14 unused parking candidates have different kerb-side door distances. The selected car closest to the gate still has 487 mm of clearance beyond its hypothetical kerb-side door swing.

## Installed resources

- `Ground.bytes` retains all 164,119 surface triangles and the first 12,965 obstacle rows byte for byte. The nine contacts occupy zero-based rows 12,965–12,973. `CameraTops.csv` keeps 137 earlier caps and appends nine in matching order.
- `Konvarce.bytes` keeps the first five batches intact and uses 1,726 triangles on `FacadeLime` and 1,668 on `LeafCanopy` for the frontage. The garden replaces the 70-triangle threshold with 1,720 triangles in the same batches. The pack has 17,918 triangles. [The planting list](../Konvarce/passable.json) includes both hedge strips and all three beds.
- `Foliage.bytes` loses 140 triangles in `LeafCanopy_2320`. Seven generic hedge plants and seven ground-cover plants overlapped the new frontage. All 81 other batches, including all tree trunks and grates, remain identical. No texture or runtime changes are required.

## Rebuild and verify

Run from the project root with the Smíchov Python dependencies and .NET 8 installed. The garden uses the existing district and requires only a local pack rebuild. If gate contacts or the wall footprint change, also rerun `street.py`, `foliage.py --hill-frontage` and the hill parking planner before verification.

```sh
S=unity/Tools/Smichov
python3 -B "$S/HillGates/gates.py" --plan
python3 -B "$S/Konvarce/layer.py"
python3 -B "$S/HillHomes/draw.py"
python3 -B unity/Tools/MotorPool/HillParking/hill_parking.py --check
python3 -B "$S/HillGates/gates.py" --check
python3 -B -m unittest discover -s "$S/HillGates"
python3 -B "$S/Konvarce/layer.py" --check
python3 -B "$S/foliage.py" --check-ground
python3 -B "$S/check_route_heights.py"
dotnet run -c Release --project "$S/HillGates/Check"
dotnet run -c Release --project unity/Tools/MotorPool/HillParking/Check
dotnet run -c Release --project unity/Checks/FootRoute
dotnet run -c Release --project unity/Checks/Walking
```

[Tasks 290–292](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794863622) use the fourth left-side gap in the [Na Konvářce study](../Konvarce/gaps.csv). The plan and elevation are schematic projections. The sight count in the generated report tests building footprints in plan only.

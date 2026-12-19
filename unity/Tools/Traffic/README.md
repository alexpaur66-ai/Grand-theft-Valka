# Passing cars in Smíchov

Eleven independent drives add light traffic on side streets, the divided roads near the GT route and two stretches of the route itself. Cars steer through bends, signal at selected turns, slow at crossings and wait for the player. The cars and tram yield to the player both in the GT and on foot.

| First street | Model | Length | Path |
| --- | --- | ---: | --- |
| Radlická | Saloon | 884 m | North towards Anděl, east on Ostrovského, north on Stroupežnického |
| Radlická at Kartouzská | Hatchback | 249 m | South, then west along the motor road on Plzeňská |
| Dobříšská | Crossover | 488 m | South on the west carriageway |
| Dobříšská | Estate | 461 m | North on the east carriageway |
| Kroupova | Delivery van | 159 m | Past the parked pair, stopping beyond the turn into K Závěrce |
| Kováků | Hatchback | 233 m | North, turning east towards the Ostrovského junction |
| Ostrovského at Na Knížecí | City saloon | 352 m | East along the station, then right onto Nádražní and right onto Za Ženskými domovy |
| Na Konvářce after Pod Děvínem | Crossover | 193 m | South past the junction, finishing beyond the GT recovery line |
| Radlická towards Anděl | Delivery van | 165 m | North on the tram side of the route, stopping short of the parked pair before Plzeňská |
| Křížová downhill | Saloon | 348 m | North on the two-way section from beyond the Na Konvářce turn, stopping behind a parked car |
| Křížová uphill | Hatchback | 310 m | South on the two-way section, stopping behind a parked car before the Na Konvářce turn |

The pedestrian part of Plzeňská stays clear. The GT remains free to leave the route and cross these lanes. A car at the end of its path waits while the player can see it. An arrival or departure needs at least 125 m of separation and nine blocked sight lines across the chase camera and car, or more than 800 m of separation. The GT's camera has a 780 m far plane. A car or tram cannot appear or disappear within 145 m of the walker. At greater distances up to 800 m, five rays from the walking camera must all be blocked before a vehicle can appear or disappear. The rays span 6 m for a car and 16 m for the tram. This is a horizontal visibility estimate based on long wall segments. In Unity, check around corners and slopes where road and roof heights differ.

## Direction evidence for the two extensions

The [station extract](../Smichov/data/terminal.json) and the [named OSM ways](../Smichov/data/SOURCES.md) agree on the order of the one-way sections. The city saloon follows Ostrovského east (ways 97540687, 1037205044 and 94838187) and takes link 204833418. It heads south on Nádražní (39548686 and 231190930), then west on Za Ženskými domovy. Only the short section without a one-way tag (183414342) runs against way order. The car follows the one-way section 464938188 past the marked crossing, leaving space at the western junction.

The crossover follows way 36146454 south from just past the Pod Děvínem turn. This continues the direction of the preceding one-way section (1475113265). The spur itself has no one-way tag in the extract. Both extracts come from OpenStreetMap. Way order is a direction clue, and missing tags leave actual permissions uncertain.

## Passing traffic on the route (tasks 101–103)

Before these three lanes, two long parts of the free-drive line had no moving car on the same street. Measured every 5 m against the previous `Lanes.csv`, the nearest lane on the same street was a median 101 m away along Radlická (route metres 215–520) and 352 m away on the two-way part of Křížová (1424–2068). Dobříšská runs parallel to Křížová about 30 m away, but it is a separate road. Now 66 % and 64 % of those stretches pass within 15 m of a lane. Na Konvářce (2068–2427) and Pod Děvínem (2427–3199) are still quiet. Those streets are about 6 m of asphalt with the GT line on the centre, so a car cannot keep the clearance used here. The street extract also maps the Na Konvářce climb one-way in the GT's direction.

Mapped sources, read from the OpenStreetMap API on 17 December 2026 (© OpenStreetMap contributors, ODbL 1.0):

- **Radlická towards Anděl** follows ways 482737725 and 1448149354, `secondary`, `oneway=yes`, `lanes=1`, `maxspeed=50`, mapped northbound. The northbound tram track (way 915118976) runs alongside. The lane uses road feature 442 from 392 m to 564 m, 2.3 m right of its centreline. The fleet cars parked at 326 m and 371–384 m leave no room beside the tram, so the van starts after them. It also stops before the parked pair at the start of feature 579. It does not reach the tram crossing at the Plzeňská junction. Its padded body keeps at least 2.61 m from the tram line and 8.06 m from the GT line.
- **Křížová** follows ways 1433365416, 378016298 and 620366130, `tertiary` with no one-way tag, `lanes=2`, `maxspeed=50`. North of 620366130 the street splits into one-way ways 30624517 (south) and 30624518 (north). Both lanes stay on the two-way section, more than 200 m south of that split, and neither crosses the Na Konvářce junction. Fleet cars are parked along both kerbs, so each lane only covers the gap between two of them. Each car stops 8–15 m (centre to centre) behind the next parked car. The two lanes run 4.5 m apart in opposite directions. The baker allows this for `ONCOMING` pairs whose padded bodies stay apart, instead of the usual 6 m separation.
- The GT line follows the centre of Křížová, which is 7.1–7.2 m of asphalt. Both cars keep 2.25 m right of the mapped centreline, the most the asphalt allows for the padded body. That leaves their padded bodies 0.96 m and 1.15 m from the line, below the usual 1.85 m (`NARROW_ROUTE_GAP` in the baker). A GT exactly on the line keeps 0.19 m (downhill) and 0.38 m (uphill) from the real body. The traffic controller slows the car for an oncoming GT. Speeds of 9.7 m/s and the lane positions are game design choices.

`Passing.cs` in the traffic check drives the GT model with pure pursuit along the free-drive line at 13 m/s. It covers each new lane, outbound and on the return, after 16 traffic clock offsets from 0 to 60 s, with the tram and all eleven lanes running. It fails on any contact with the GT, on a car appearing or vanishing within 124 m, on a jump, or on a car overlapping the tram or another car. Head-on, a moving car must come within 30 m in at least a quarter of the timings. The results at the time of writing were as follows.

| Lane | GT outbound (south) | GT return (north) |
| --- | --- | --- |
| Radlická towards Anděl | Head-on on 10 of 16, closest 7.28 m | Following, never within 30 m |
| Křížová downhill | Head-on on 10 of 16, closest 0.24 m with the car slowed to 2.2 m/s | Overtaken on 7 of 16, closest 0.36 m |
| Křížová uphill | Following, never within 30 m | Head-on on 14 of 16, closest 0.39 m with the car slowed to 4.3 m/s |

Closest values are lower bounds from the separating axes of the two boxes. A car only departs out of sight, so a GT travelling in the same direction meets it only by catching up. The route check's full autopilot drive from Anděl to Pod Děvínem now passes a moving car with at least 0.28 m (dry) and 0.39 m (rain) projected clearance. It previously met no car closer than 8.25 m on the gold line. In Unity, check the mirrors and the view from the cabin when passing on Křížová. The boxes do not include mirrors.

Three rare local cars (the Na Konvářce climb and two on Pod Závěrkou) run as a separate small system, [`HillInflow`](../HillInflow/README.md). They are not part of `Lanes.csv`, so the eleven lanes, their sound voices and this README's tables are unchanged.

## Rebuild and verify

Use Python 3 with NumPy and Shapely 2.1 or later. Build from the existing district and tram resources in the repository root.

```sh
python3 unity/Tools/Traffic/bake.py
python3 unity/Tools/Traffic/bake.py --check
dotnet run --project unity/Checks/Traffic -c Release
dotnet run --project unity/Checks/Route -c Release
dotnet run --project unity/Checks/Packs -c Release
```

The baker takes street centrelines, offsets them into the appropriate carriageways and smooths the joins. Each lane starts with an `@name,modelIndex,initialMetre` row. Each subsequent metre records east, north, speed limit in m/s, indicator direction and a crossing flag. The paths stay apart by construction. The runtime can therefore reserve space for the GT and tram without managing vehicle queues at shared junctions.

The .NET traffic check exercises both directions of approach, GT drives past the three route lanes, recovery, a physical impact, waiting before blocked zebras on Radlická and Za Ženskými domovy, room to pass at the station, clearance at the southern recovery line, terminal visibility, tyre contact, six starts and obstacle clearance. It also covers a sprint towards traffic, braking for a walker followed by a parked GT, emergency stops in the last centimetre at road and rail stops, and sight lines from the walking camera. It uses the same controller and loaded PG01 triangles as the game. Run it again whenever changing roads, parking, curbs or terrain. Ground which passes the asphalt test can still have implausible slopes. Pod Závěrkou was excluded and the southern ends of both Dobříšská routes were shortened after measuring excessive crossfall.

## Runtime contract

`StreetVehicles` creates a `StreetTraffic` controller from the text of `Traffic/Lanes`, the loaded district and the tram's obstacle array. Register `StreetVehicles.Boxes` once with the GT and chase camera. Call `Step` before each GT step and `MakeRoom` after a recovery. Both refresh the same buffer, tram first. Call `TrafficView.Sync` with the simulation clock for wheel placement and lights. A disabled vehicle has zero half-width and half-length. Its model index stays fixed.

### On foot

Pass the current body to `StreetVehicles.Step(car, dt, walk.Body)` before advancing the walking model. The same `Boxes` buffer then supplies the walker’s movement checks. Leave the parked GT in the simulation. A default body restores ordinary driving. On fast travel or recovery, leave walking mode and call `MakeRoom(car)` to clear the last observation.

The walker occupies an axis-aligned 0.56 m square. Approaching vehicles look for the actual body and estimate up to 1.25 seconds of movement from consecutive frames. Prediction only affects braking. Every proposed 120 Hz move checks the current body, even when the vehicle is turning away or almost stationary. A very late cut-in can cause an abrupt stop.

## Hear the passing cars

The eleven lane headers in `Lanes.csv` each have an independent voice in the sound mixer. This keeps the direction and pitch with the correct vehicle as others enter and leave. In the Sound checks, removing each of the three new voices isolates the missing pass on the expected side. The same checks compare the number of headers with the voice count. When extending the street network, update `DriveFrame`, `DriveSound.UpdateDrive`, `DriveSynth.Listen` and the test fleet in `Checks/Sound/Passing.cs` together.

## Sources and limits

[The street and crossing data](../Smichov/data/ROADS.md) and [Lanes.csv](../../Assets/PragueDrive/Resources/Traffic/Lanes.csv) are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps, available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep this credit and access to the derived data with distributed builds. See the [terrain notes](../Smichov/data/ELEVATION.md) for elevation sources. The lane positions, speeds, parking behavior and routes are game design choices. This small traffic system does not model real signal timings, traffic volumes, road permissions or pedestrian behavior.

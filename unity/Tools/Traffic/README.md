# Passing cars in Smíchov

Eight independent drives add light traffic on side streets and the divided roads near the GT route. Cars steer through bends, signal at selected turns, slow at crossings and wait for the player. The cars and tram yield to the player both in the GT and on foot.

| First street | Model | Length | Path |
| --- | --- | ---: | --- |
| Radlická | Saloon | 884 m | North towards Anděl, east on Ostrovského, north on Stroupežnického |
| Radlická at Kartouzská | Hatchback | 249 m | South, then west along the motor road on Plzeňská |
| Dobříšská | Crossover | 488 m | South on the west carriageway |
| Dobříšská | Estate | 461 m | North on the east carriageway |
| Kroupova | Delivery van | 159 m | Past the parked pair, stopping beyond the turn into K Závěrce |
| Kováků | Hatchback | 233 m | North, turning east towards the Ostrovského junction |
| Ostrovského at Na Knížecí | Estate | 352 m | East along the station, then right onto Nádražní and right onto Za Ženskými domovy |
| Na Konvářce after Pod Děvínem | Crossover | 193 m | South past the junction, finishing beyond the GT recovery line |

The pedestrian part of Plzeňská stays clear. The GT remains free to leave the route and cross these lanes. A car at the end of its path waits while the player can see it. An arrival or departure needs at least 125 m of separation and nine blocked sight lines across the chase camera and car, or more than 800 m of separation. The GT's camera has a 780 m far plane. A car or tram cannot appear or disappear within 145 m of the walker. At greater distances up to 800 m, five rays from the walking camera must all be blocked before a vehicle can appear or disappear. The rays span 6 m for a car and 16 m for the tram. This is a horizontal visibility estimate based on long wall segments. In Unity, check around corners and slopes where road and roof heights differ.

## Direction evidence for the two extensions

The [station extract](../Smichov/data/terminal.json) and the [named OSM ways](../Smichov/data/SOURCES.md) agree on the order of the one-way sections. The estate follows Ostrovského east (ways 97540687, 1037205044 and 94838187) and takes link 204833418. It heads south on Nádražní (39548686 and 231190930), then west on Za Ženskými domovy. Only the short section without a one-way tag (183414342) runs against way order. The car follows the one-way section 464938188 past the marked crossing, leaving space at the western junction.

The crossover follows way 36146454 south from just past the Pod Děvínem turn. This continues the direction of the preceding one-way section (1475113265). The spur itself has no one-way tag in the extract. Both extracts come from OpenStreetMap. Way order is a direction clue, and missing tags leave actual permissions uncertain.

## Rebuild and verify

Use Python 3 with NumPy and Shapely 2.1 or later. Build from the existing district and tram resources in the repository root.

```sh
python3 unity/Tools/Traffic/bake.py
dotnet run --project unity/Checks/Traffic -c Release
dotnet run --project unity/Checks/Route -c Release
dotnet run --project unity/Checks/Packs -c Release
```

The baker takes street centrelines, offsets them into the appropriate carriageways and smooths the joins. Each lane starts with an `@name,modelIndex,initialMetre` row. Each subsequent metre records east, north, speed limit in m/s, indicator direction and a crossing flag. The eight paths stay apart by construction. The runtime can therefore reserve space for the GT and tram without managing vehicle queues at shared junctions.

The .NET traffic check exercises both directions of approach, recovery, a physical impact, waiting before blocked zebras on Radlická and Za Ženskými domovy, room to pass at the station, clearance at the southern recovery line, terminal visibility, tyre contact, six starts and obstacle clearance. It also covers a sprint towards traffic, braking for a walker followed by a parked GT, emergency stops in the last centimetre at road and rail stops, and sight lines from the walking camera. It uses the same controller and loaded PG01 triangles as the game. Run it again whenever changing roads, parking, curbs or terrain. Ground which passes the asphalt test can still have implausible slopes. Pod Závěrkou was excluded and the southern ends of both Dobříšská routes were shortened after measuring excessive crossfall.

## Runtime contract

`StreetVehicles` creates a `StreetTraffic` controller from the text of `Traffic/Lanes`, the loaded district and the tram's obstacle array. Register `StreetVehicles.Boxes` once with the GT and chase camera. Call `Step` before each GT step and `MakeRoom` after a recovery. Both refresh the same buffer, tram first. Call `TrafficView.Sync` with the simulation clock for wheel placement and lights. A disabled vehicle has zero half-width and half-length. Its model index stays fixed.

### On foot

Pass the current body to `StreetVehicles.Step(car, dt, walk.Body)` before advancing the walking model. The same `Boxes` buffer then supplies the walker’s movement checks. Leave the parked GT in the simulation. A default body restores ordinary driving. On fast travel or recovery, leave walking mode and call `MakeRoom(car)` to clear the last observation.

The walker occupies an axis-aligned 0.56 m square. Approaching vehicles look for the actual body and estimate up to 1.25 seconds of movement from consecutive frames. Prediction only affects braking. Every proposed 120 Hz move checks the current body, even when the vehicle is turning away or almost stationary. A very late cut-in can cause an abrupt stop.

## Sources and limits

[The street and crossing data](../Smichov/data/ROADS.md) and [Lanes.csv](../../Assets/PragueDrive/Resources/Traffic/Lanes.csv) are © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via Protomaps, available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep this credit and access to the derived data with distributed builds. See the [terrain notes](../Smichov/data/ELEVATION.md) for elevation sources. The lane positions, speeds, parking behavior and routes are game design choices. This small traffic system does not model real signal timings, traffic volumes, road permissions or pedestrian behavior.

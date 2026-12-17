# Signal cycles at the Anděl turn (tasks 188–190)

The signal controller manages the Plzeňská and Radlická junction where the drive turns into Radlická. The checks cover the free-drive route, the production traffic fleet, residents’ walking routes and the tram service. All timings and detector behaviour are game design choices.

| Path | What |
| --- | --- |
| `Assets/PragueDrive/Signals/SignalCycle.cs` | Unity-independent controller, plan and conflict search (`PragueDrive.Signals`). |
| `Assets/PragueDrive/Signals/AndelJunction.cs` | Generated: four heads, ten movements and three crossings from OSM. |
| `Assets/PragueDrive/Signals/AndelPlan.cs` | Hand-written stage list and timings for this junction. |
| `Checks/SignalCycles/make_andel.py` | Generator for `AndelJunction.cs` (standard library, reads `Tools/JunctionEvidence/osm-extract.json`). |
| `Checks/SignalCycles/Program.cs` | The check. |

```sh
python3 -I unity/Checks/SignalCycles/make_andel.py --check
dotnet run -c Release --project unity/Checks/SignalCycles
```

The headless check runs the production simulation without the Unity renderer.

© OpenStreetMap contributors, ODbL 1.0. `AndelJunction.cs` is a derived database of the `Tools/JunctionEvidence` snapshot (OSM API 0.6, 16 December 2026, 04:16:46–04:17:07 UTC).

## Evidence and what is assumed

**From OSM (via `Tools/JunctionEvidence`).** The four `highway=traffic_signals` nodes at the Anděl turn, all `traffic_signals:direction=forward`, the ways they sit on, the three signalled footway crossings, and the node sequences the movements follow. The check confirms every head and signalled crossing node against `signals-and-crossings.csv` (10 nodes, 0.000 m worst). Both nodes of the south crossing are tagged `button_operated=yes`, which is why that walk is on demand.

**Read from tags, not observed.** Which turns each head controls comes from `oneway` and `turn:lanes`. A signal node marks a signal on the way, often near the stop line; it is not a pole position, and no lamp count or phase is mapped.

**Assumed (all timings).** The real signal programme is not known. Amber 3 s, red-amber 1.5 s, all-red 2 s, startup all-red 3 s, walking clearance = crossing length / 1.2 m/s (at least 4 s), and the stage greens (14, 12, 12, 10 s, walk stage 7 s) are playable choices. The stage order is also a choice. The red > red-amber > green > amber sequence and a walk > clearing > don't walk sequence are the shapes used here, not checked against a Czech regulation.

## Groups and conflicts

Conflicts are computed, not typed: two groups conflict when any of their mapped paths share a node or cross. 16 of 21 group pairs conflict.

```
                    RS PW PE RN WN WS WE
RadlickaSouthbound   .  X  X  X  X  X  .
PlzenskaWestbound    X  .  X  X  .  X  X
PlzenskaEastbound    X  X  .  X  X  X  X
RadlickaNorthbound   X  X  X  .  X  X  X
WalkNorth            X  .  X  X  .  .  .
WalkSouth            X  X  X  X  .  .  .
WalkEast             .  X  X  X  .  .  .
```

Every pair of vehicle heads conflicts because the mapped turns merge: for example Radlická northbound has a `sharp_left` U-turn lane that joins Plzeňská westbound at node 1249876215, the node the drive's own turn uses. So each vehicle head needs its own stage.

| Stage | Green (s) | Go |
| --- | ---: | --- |
| 0 Radlická from the north | 14 | RadlickaSouthbound, WalkEast |
| 1 Plzeňská from the east (the drive's turn) | 12 | PlzenskaWestbound, WalkNorth |
| 2 Radlická from the south, with the tram's turn (called) | 12 | RadlickaNorthbound |
| 3 Plzeňská from the west (called) | 10 | PlzenskaEastbound |
| 4 Walking across Radlická south (button) | 7 | WalkSouth, WalkNorth, WalkEast |

Cycle 62.2 s when only stages 0 and 1 run, 130.2 s when every stage is called. Greens were 18/12/18/14/8 s and every stage ran each cycle in tasks 188–190; tasks 227–229 shortened them and made stages 2 and 3 detector-called (see below). The all red between two stages is at least 2 s and is lengthened per change so a vehicle that entered on the last of its amber at an assumed 8 m/s, 5 m long, has passed every point it shares with the next stage's groups.

## Visible heads

Metres from Anděl, +X east, +Z north (route frame; the browser faces −Z). `travel` is the direction of the controlled traffic, `faces` the direction the lamps face (towards the drivers), both clockwise from north. The positions in the table are OSM nodes. The retained fixture poles stand on the kerbs.

| Group | OSM node / way | x | z | travel | faces | Approach lanes (OSM) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| RadlickaSouthbound | 1249876221 / 131584577 | −214.36 | −0.01 | 173.4 | 353.4 | `lanes=2`, `through\|through;right` |
| PlzenskaWestbound | 1825290980 / 464921450 | −183.50 | −13.46 | 271.7 | 91.7 | `lanes=1`, `motor_vehicle=no psv=yes` |
| PlzenskaEastbound | 1825290979 / 259732408 | −229.16 | −29.17 | 83.6 | 263.6 | `lanes=3`, `left\|through;right\|right` |
| RadlickaNorthbound | 5395820612 / 559451495 | −199.98 | −43.02 | 351.4 | 171.4 | `lanes=2`, `through\|through` |

Walk heads go at both ends of each crossing line: WalkNorth (−219.57, −6.47)–(−202.62, −4.62), WalkSouth (−197.80, −38.36)–(−210.72, −39.97), WalkEast (−190.25, −11.39)–(−189.46, −29.37).

## Checks with the game's own paths

- **GT route.** `Route.csv` follows Plzeňská westbound > left from station 186.0 to 243.5 m, at most 0.05 m from the mapped path. It crosses WalkEast at 189.9 m and WalkSouth at 243.5 m, and passes no other head. A simple driver (50 km/h, 8 m/s turn, 3 m/s² braking, assumed) obeying the head over 41 start times at 10, 60 and 144 Hz never enters after the all-red, never meets a live walk and never needs more than 3.5 m/s². In this timing sweep it waits about 18 s on average and up to 62.9 s. The simulated driver is a test aid. The player keeps control of braking.
- **Traffic.** Only one lane in `Lanes.csv` uses the junction, `Radlická north junction`, which is the Radlická southbound > right movement (worst 5.03 m from the OSM centre line, i.e. lane offset).
- **Residents.** Seven moving rows of `Promenades.csv` lie within 45 m; none crosses a signalled vehicle path, so no resident needs a walk light today.
- **Tram.** `Track.csv` takes the Radlická northbound > right turn into Plzeňská (27 points, within 4.04 m of the road line), passes 1.32 m from the RadlickaNorthbound node, and crosses WalkSouth and WalkEast. It belongs to stage 2, which therefore carries no walk.

## Findings

- The drive's own approach, Plzeňská westbound way 464921450, is mapped `motor_vehicle=no psv=yes`. The GT uses it today; a real driver in a private car would not. Nothing here changes that.
- With every vehicle head in its own stage, the player can wait up to about two minutes at the turn. If that is too long for play, `Hold()` the drive's stage while the GT is approaching, or shorten the stage greens in `AndelPlan.cs`; both are timing choices, not evidence.
- The traffic lane's 35 `crossing=1` points already include the north walk line (0.01 m away); that yielding stays as it is.

## Player requests and clearance

[PlayerJunction](../../Assets/PragueDrive/Signals/PlayerJunction.cs) uses occupancy slot 2 for the driver's current turn or the walking player. A car facing an approach registers demand up to 44 m before its mapped line. Leaving the approach removes that demand. Pedestrian occupancy follows the three actual crossing polylines. The eastern end of the south crossing extends 96 cm to meet the game kerb. The search target is beside the button, with room to walk around the pole. Neither the pin nor a player waiting on the pavement blocks traffic.

**E** registers one south-crossing request. The lamps remain lit through clearance until Walk begins. `RequestWalk` puts this stage after the current green or any already committed transition. Amber, walk clearance, all-red checks, vehicle occupancy and red-amber still apply. The controller then resumes the regular order. The ordinary `Request` used for scheduled demand tests retains the original cycle timing. Requests during Walk have no effect.

[Player checks](PlayerChecks.cs) walk all three crossings both ways with street traffic at 20, 60 and 144 Hz. The initial south request reached green in 28.68–28.70 s, down from 61.32–61.35 s with ordinary stage order. A scan of 241 call times without obstructions saw a maximum of 42.75 s. A 28 s pause in the middle of the crossing held conflicting traffic until the walker cleared. These cycle lengths and the [mechanical buttons](../../../docs/unity/Andel-walk-request-buttons.jpg) are design choices. The [ten heads](../../../docs/unity/Andel-ten-signal-heads.jpg) are offline Vulkan previews. The visual study predates three final post shifts of 25–70 cm to clear walking routes. The six contacts add to 12,916 existing obstacles, with all 151,790 ground triangles retained. Map data © OpenStreetMap contributors (ODbL 1.0), adapted terrain © ČÚZK, 2026 (CC BY 4.0).

## Runtime integration

At district load, call `StreetVehicles.Signals(controller, occupancy)` once with the controller and occupancy from `AndelSignals`. The tram uses slot 0 and the Radlická lane car uses slot 1. Player and crossing observers use slots 2 and above. Feed player observations to the controller before its tick, then advance `StreetVehicles` on the same simulation clock. Pause both together. On recovery call `AndelSignals.Reset()` before `StreetVehicles.MakeRoom(car)`. Vehicles left in the junction republish their slots before the next tick.

The two automatic approaches project the mapped signal onto the metre-sampled lane or track. The front stops 1 m before the projection. The rear must pass the last conflict by 1 m. Body and door positions still use the existing path samples. The GT and crossover share the same collision envelope.

| Approach | Reserved length | Detector | Reaction | Service braking |
| --- | ---: | ---: | ---: | ---: |
| Radlická southbound, lane turning right | 4.60 m | 40 m | 0.3 s | 3.1 m/s² |
| Radlická northbound, tram turning right | 14.46 m | 80 m | 1.0 s | 1.5 m/s² |

The driver checks space for the whole vehicle through the exit, including the gap it would leave to a parked car or walker. The signal caps speed alongside ordinary yielding. Commitment begins on green or amber when a comfortable stop becomes impossible. A driver already braking for amber finishes stopping. A late obstacle can still stop either vehicle. If it stops before the line, the commitment ends. Inside the junction, that slot protects the vehicle through the next phase change until its tail clears.

Vehicle detector calls follow the individual actor. A coach moved to the boarding stop withdraws its demand without cancelling a manual request. Once the controller has chosen a following stage, that transition runs to completion.

## Heads, occupancy and dispatch (tasks 227–229)

| Path | What |
| --- | --- |
| `Assets/PragueDrive/Signals/SignalHeadModel.cs` | Vertex data for every head: backplate, housing, visors (open below), 200 mm lenses, walk figures. Unity-free and checked. |
| `Assets/PragueDrive/Signals/SignalHeadView.cs` | Unity renderers and `AndelSignals` lifecycle. The headless project uses `SIGNAL_CHECK` to omit the Unity view. |
| `Assets/PragueDrive/Signals/AndelHeads.cs` | Where each head goes. |
| `Assets/PragueDrive/Signals/SignalDispatch.cs` | `JunctionOccupancy` (the controller's clearance question), `SignalApproach` and `SignalDispatcher` (stop / go / committed for one vehicle), `SignalPath` geometry. No allocation per step. |
| `Checks/SignalCycles/Dispatch.cs` | Head geometry, phase timing and synthetic late-obstacle tests. |
| `Assets/PragueDrive/Traffic/JunctionDrive.cs` | Mapped station limits, swept clearance and discrete braking for both approaches. |
| `Checks/SignalCycles/LiveVehicles.cs` | Headless replay including actual boarding, obstructions, recovery and reuse of traffic slots. |
| `Checks/SignalCycles/hooks.diff.txt` | Archived proposal preceding the runtime integration. |

**Street furniture.** The fixtures bake retains the four vehicle poles and removes the four old static heads, 432 triangles each. Side mounts move the Plzeňská westbound housing 0.95 m and the Radlická northbound housing 0.45 m along each head’s local X axis for sight lines past the wire supports. Six new walk poles carry the paired heads at `AndelJunction.WalkPoles`. The original 436 fixture contacts remain and six new rows cover the walk-pole bases. The head check matches each base to its own collider, then tests clearance from the other fixtures and vehicle paths.

**South crossing.** Two amber push-button boxes face the pavement. Their mechanical design is original. The small waiting lamps light while a south request is queued and the crossing still shows red. They go dark on walk.

**Draw cost.** The ten heads and two request buttons share two renderers. The body mesh has 2,142 vertices and the lamp mesh has 626 vertices, with 1,560 triangles in total. Lamp vertex colours change with the aspect. A clearing walk flashes at 1 Hz on the simulation clock.

**Readability.** Lit lenses are at least 4.7:1 brighter than their dark state (relative luminance of the vertex colours). The test also checks that the lit walking figures contrast with the dark lens behind them.

**Clearance before the next stage.** With `Controller.Clearance = occupancy`, the controller checks for conflicting occupants before starting red-amber and again before releasing green. If blocked, it retries every 0.25 s on a fixed clock grid.

**No green held for ever.** `Hold()` lasts at most 20 s past the scheduled end of the green (`MaxHold`), on an exact clock value.

**Waits.** Stages 2 and 3 run on demand. The tram can call stage 2. No automated car lane uses either stage. With a walk press every cycle and a tram every 150 s, the longest red for the drive is 96.9 s, for the Radlická lane 94.9 s, and the tram waits up to 88.3 s. With every stage called every cycle the longest red is 118.3 s. Arrival patterns are assumptions.

**Tram with passengers.** The signal uses the 1.5 m/s² service braking limit from `StreetTram.Deceleration`. At the track speed limit, stopping needs 56.5 m including 1 s of reaction time. At that distance the mounted Radlická northbound lens lies 5.2° off the track tangent and faces the cab within 4.8°. This check measures angles only. The synthetic one-hour schedule needed at most 0.48 m/s² to begin braking at red. The production service test below measures the actual peak deceleration.

**Late obstacles.** A separate one-hour synthetic simulation at 30, 60 and 144 Hz uses the game’s lane, route and track. It includes stalls of up to 20 s inside the box, random exit blockages and slow walkers who stay on the south crossing after walk ends. No conflicting group was released while an occupant was inside or committed.

## Production replay

At each of 10, 60 and 144 Hz, a ten-minute run of `StreetVehicles` advances all eleven cars and the coach with a south walk request every 77 s. The checked runs gave seven lane entries and three tram entries per run. The longest stationary wait was 65.9 s. No conflicting group went live while either slot was committed or occupied.

Separate tests place a walker on the zebra, a car at each turn exit, a following car close to the rear bumper and a GT in the path after commitment. They exercise early and late amber, recovery with a vehicle still inside, respawning and moving the coach for an Anděl pickup.

The production boarding stop is downstream of the signal. The real ride test boards there and reaches the far stop. A second test moves only the boarding marker upstream in memory and boards a rider over the same rail geometry. The occupied coach waited at red for 39.42 s, peaked at 1.485 m/s² braking and kept the doors closed and bell silent. No game track data changes in this test.

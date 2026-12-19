# Life flowing into Na Konvářce and Pod Závěrkou

Until now nobody walked or drove into the two hill streets from outside. The 70-step stair, the footway chain and the Křížová pavements were unused, and Pod Závěrkou, a dead end with one car entry, had no traffic. This adds a small, quiet flow:

- **Walkers** who arrive from Křížová and from the Pod Děvínem junction and walk the mapped pavements, the stair and the streets.
- **Rare local cars** on the one-way Na Konvářce climb from Křížová, and on Pod Závěrkou from the Pod Děvínem junction.

Everything is code and generated data. It does not touch `Houses.bytes`, `Ground.bytes`, `Lanes.csv`, `Promenades.csv`, or the files owned by other threads (`StreetLife.cs`, `StreetCrowd.cs`, `StreetTraffic.cs`, `StreetVehicles.cs`, `PragueGame.cs`). The hooks those files needed are listed under [Wiring](#wiring) and are now applied.

```sh
python3 -m pip install numpy shapely                           # as Tools/Traffic
python3 -I unity/Tools/HillInflow/walks.py                      # write Crowd/HillInflowRoutes.cs
python3 -I unity/Tools/HillInflow/lanes.py                      # write Resources/Traffic/HillClimb.csv
python3 -I unity/Tools/HillInflow/walks.py --check              # fail if either is stale
python3 -I unity/Tools/HillInflow/lanes.py --check
python3 -I -B -m unittest discover -s unity/Tools/HillInflow
dotnet run -c Release --project unity/Checks/HillInflow         # about 30 s
dotnet run -c Release --project unity/Checks/HillInflow -- --audit   # lane by lane ground and box report
```

## What is mapped and what is design

| Item | Status |
| --- | --- |
| Every vertex of every walking route | **Mapped.** Taken from `Smichov/data/roads.json` (street extract, © OpenStreetMap contributors, ODbL 1.0): sidewalks, footways, steps and street centrelines. The 70-step stair is OSM 189055361, the chain is the steps and footways 743436343/345/346/347 and 141708371, the Na Konvářce sidewalks are the pair of mapped ways on each side of the road |
| Centre lines of the three car lanes | **Mapped.** Road features 182 (Křížová), 109 and 108 (the one-way climb, OSM 4672709 and 1475113265), 334 (Pod Děvínem, one-way towards the junction) and 338 (Pod Závěrkou, OSM 27112787, two-way). Direction follows the one-way tags |
| Anchor points (where each route starts and ends) | **Design.** The Pod Konvářkou stop side of Křížová, the Pod Děvínem stops at the south edge, the Konvářka stop, the stair top and foot, and a point on each street as the far end |
| Where a walker stands on a street without a pavement | **Design.** The left edge of the road, 1.9 m from the centre, facing traffic. Pod Závěrkou and Pod Děvínem have no mapped sidewalk. The offset eases off in tight bends and a path planner moves it 30 cm at a time around baked posts, bins, parked cars and wall ends |
| Number of people and cars, pace, quiet spells | **Design.** Modest on purpose, see below |
| Which car models | **Design.** Hatchback on the climb, estate and crossover on Pod Závěrkou |
| Where a car stops on Pod Závěrkou | **Design.** The street's end is unverified. The two lanes reach 94 and 110 m up the street from the junction, as far as the baked ground has an acceptable crossfall. The car "arrives home" there. No house is claimed |

## Walkers

[`Crowd/HillInflow.cs`](../../Assets/PragueDrive/Crowd/HillInflow.cs) with the generated [`HillInflowRoutes.cs`](../../Assets/PragueDrive/Crowd/HillInflowRoutes.cs). Six walkers on four routes, each route walked both ways.

| Route | Length | Walkers | Path |
| --- | ---: | ---: | --- |
| Stair | 373 m | 2 | Křížová at the Pod Konvářkou stop, north pavement of Na Konvářce, up the 70 steps, east along Pod Závěrkou |
| Konvářka | 300 m | 1 | Konvářka stop, Pod Děvínem, the Pod Závěrkou junction and up Pod Závěrkou to the stair top |
| Climb | 324 m | 2 | Křížová, south pavement up the Na Konvářce climb to the upper junction |
| Footway chain | 229 m | 1 | Pod Děvínem stops on Křížová, the footway and steps chain, onto Na Konvářce |

Each walker is a waiting-route resident ([`StreetLife.Resident`](../../Assets/PragueDrive/Crowd/StreetLife.cs), the same kind as the Na Knížecí group). It follows the crowd's pavement contact, poses, umbrellas, give-way sidestep and replay capture. `DomovyWaiting` takes an optional `HillInflow` and steps it with its own group, so the original 223 rows and 3 waiting actors are untouched. The default build behaves exactly as before.

- **Timing.** A walker rests four to eleven minutes, then makes one trip, then goes the other way. On average 2.7 of the 6 are on the streets, at most 6. Per route this is 5 to 10 trips an hour.
- **Pace.** 1.05 to 1.25 m/s, slower on steep ground (the stair is about 25 % on average, 49 % in the steepest metre). It is measured on the ground, so the outside of a bend is not faster. The resident can follow at 1.65 m/s, the checks cap it there.
- **Arrival and departure.** A walker appears and vanishes only where the player cannot see: 120 m away or more, or at least 45 m away behind a long wall. Otherwise the arrival waits. A walker who reaches the end while watched stops for a moment and walks back.
- **Yielding.** A walker who gives way to the GT or the player on foot holds their place on the route until they are back on it.

## Cars

[`Traffic/HillClimb.cs`](../../Assets/PragueDrive/Traffic/HillClimb.cs) runs a second `StreetTraffic` from [`Resources/Traffic/HillClimb.csv`](../../Assets/PragueDrive/Resources/Traffic/HillClimb.csv). It is the same driving, braking and hit reactions as the main lanes. `Lanes.csv`, the passing-car sound voices and the replay tape keep their eleven lanes.

| Lane | Model | Length | Path |
| --- | --- | ---: | --- |
| Na Konvářce climb | Hatchback | 402 m | North on Křížová from 70 m before the mouth, left into the one-way climb, up to 18 m short of the upper junction |
| Pod Závěrkou in | Estate | 128 m | Along Pod Děvínem towards the junction, left up Pod Závěrkou, 94 m up the street |
| Pod Závěrkou out | Crossover | 128 m | From 110 m up Pod Závěrkou down to the junction, right onto Pod Děvínem |

- **Rare.** A lane starts at rest. After each trip a car waits a random 4 to 9 minutes (climb) or 15 to 30 minutes (Pod Závěrkou) before the next is released. The pause is enforced by a gate box on the lane's first pose that the traffic code already treats as an obstacle at the origin. About 7.7 climbs an hour and about 2 passes an hour on Pod Závěrkou. Only one of the two Pod Závěrkou cars is on the street at a time.
- **They give way to people.** The traffic controller's tram array is the crowd's resident contact boxes (and the gates), so a car brakes for anyone in its path. The checks stop each lane behind a person and behind a GT parked in the lane, and the car moves on afterwards.
- **Placement.** A dynamic-programming pass over one-metre stations keeps the padded body on the asphalt and 12 cm clear of every baked box (the 12,974 boxes in `Ground.bytes`), as near as possible to 1.4 to 1.55 m right of the centre. On Na Konvářce the GT's own route runs down the middle of the road, so the car passes the GT line closer than the main lanes allow (the baker's `ROUTE_GAP` rule does not apply here). It stops behind a GT that sits in its way.
- **Crossfall.** The README for the main lanes excluded Pod Závěrkou for excess crossfall. These lanes keep to the part where the baked ground stays within the limits of [`Checks/Traffic`](../../Checks/Traffic): worst crossfall 8.9 % (limit 12), grade 10.6 % (18), twist 16 mm (18).
- **Separation.** At least 34 m from every main lane (the two systems cannot see each other).

## Bus 120 on Křížová (not done)

OpenStreetMap puts route 120 at the Pod Děvínem A/B stops (163,-2136) and (125,-2048). The game has no bus model: `Motors.bytes` has six car bodies, `StreetTraffic` rejects a model index above the city saloon, and `Lanes.csv` and the sound voices are fixed at eleven. A bus needs a new MotorPool body, a rebake of `Motors.bytes`, the model count in `StreetTraffic` and `TrafficView`, and the two Pod Děvínem stops in the furniture. None of that is code-only and some of it is in files owned by other threads. Routes 231 and 271 serve the Pod Konvářkou stops, not 120.

## Checks

`dotnet run -c Release --project unity/Checks/HillInflow` (new, uses the production crowd, traffic, ground and contact code, no renderer):

| Check | What it measures |
| --- | --- |
| Original | The crowd with the inflow has the same 223 rows and 3 waiting actors, and every one of them moves exactly as without it for 60 s |
| Routes | 1,230 samples, one per metre, all on baked ground, sidewalk or asphalt, none on grass or gravel |
| Flow | Three hours unobserved: every position on sidewalk, asphalt or cobble, none inside a baked box at body size 0.46 m, pace never above 1.65 m/s, 2.5 to 20 trips an hour per route, 1 to 3.5 walkers on stage on average |
| Seen | Twelve simulated hours from six vantage points (Na Konvářce, the upper bend, the stair top, mid Pod Závěrkou, the junction, the Křížová stop): 197 arrivals and 177 departures, none in view, no resident more than 1.5 m from its route |
| Cars | Three hours: three lanes, 19,695 poses on asphalt tyres and clear of every static box, quiet spells of at least 243 s and 1,043 s, no overlap of the two Pod Závěrkou cars, speed under 9 m/s, ground within the main traffic limits |
| Waits | Each lane stops short of a person (at least 1.2 m) and of a GT (at least 3 m) and moves on after |

`unity/Tools/Crowd/DomovyStop/Replay` still passes with its three waiting residents. `unity/Checks/Traffic` and `unity/Checks/Crowd` are unchanged by this work.

## Wiring

**Wired.** With #374 (`companionTiers`) on main the hooks are applied, so the flow is live in the game:

| File | Line |
| --- | --- |
| `Crowd/StreetCrowd.cs` | `new DomovyWaiting(..., returnTrack.text, CompanionTiers, new HillInflow(ground))` |
| `Runtime/PragueGame.cs` | `SetUpHillClimb();` after the `WalkModel` is created, `MakeRoomHillClimb();` after `vehicles.MakeRoom(Car)`, `StepHillClimb(dt, body);` after `vehicles.Step(Car, dt, body)`, `DisposeHillClimb();` before `art?.Dispose()` |
| `Runtime/PragueGame.Replay.cs` | `SetHillClimbReplayHidden(hidden);` in `SetReplayActors` |

`DomovyWaiting` takes `HillInflow` as its last optional parameter, after main's `companionTiers`, so callers that pass it name it (`inflow:`) or give the tiers first. [`wiring.patch`](wiring.patch) is the original diff against `362c187`; it no longer applies because the same lines are now in the tree, and it is kept as a record only.

`PragueGame.HillClimb.cs` is Unity-only and has been reviewed, not compiled here (no Unity). Its hooks reuse `art`, `ground`, `vehicles`, `crowd`, `walk`, `Car`, `DriveTime` and `Data` as the neighbouring code does. `Replay.csproj` and `LiveCheck.csproj` compile `DomovyWaiting.cs`, so both now list the two new crowd files.

## Limits

- The hill cars are silent. The sound mixer, the horn voices and the replay tape know only the eleven main lanes, so a hill car makes no engine or horn sound and is hidden while a replay plays. The packet cannot fix this without editing `StreetTraffic`, `PragueGame` and the sound classes.
- The hill cars are not in the camera's `SightLine`, which is built before the crowd. A chase camera can pass through one.
- Parking safety (`PragueGame.Parking.cs`) reads `vehicles.Boxes` only, so a hill car is not in its checks.
- No photo or OSM tag says how many people use these streets. The numbers are a quiet-street guess, not a count.
- OSM has no mapped sidewalk on Pod Závěrkou or Pod Děvínem. The left-edge walk is a convention, not an observation.

Sources: street extract and ways as above, © OpenStreetMap contributors, ODbL 1.0 (see `unity/Notices/CREDITS.txt`). The packet uses no IPR Praha data and no photograph. Evidence notes are in `/surroundings/life-skyline.md` of the street survey.

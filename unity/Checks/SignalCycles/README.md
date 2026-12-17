# Signal cycles at the Anděl turn (tasks 188–190)

A small deterministic signal controller for the Plzeňská and Radlická junction where the drive turns from Plzeňská into Radlická, and checks against the game's own GT route, traffic lane, residents' walks and tram track. Nothing here is wired into the game. No traffic, tram, crowd, scene or shared bake is changed.

| Path | What |
| --- | --- |
| `Assets/PragueDrive/Signals/SignalCycle.cs` | Unity-independent controller, plan and conflict search (`PragueDrive.Signals`). |
| `Assets/PragueDrive/Signals/AndelJunction.cs` | Generated: four heads, ten movements and three crossings from OSM. |
| `Assets/PragueDrive/Signals/AndelPlan.cs` | Hand-written stage list and timings for this junction. |
| `Checks/SignalCycles/make_andel.py` | Generator for `AndelJunction.cs` (standard library, reads `Tools/JunctionEvidence/osm-extract.json`). |
| `Checks/SignalCycles/Program.cs` | The check. |

```sh
python3 -I unity/Checks/SignalCycles/make_andel.py --check
dotnet run -c Release --project unity/Checks/SignalCycles   # 96 PASS, 0 FAIL, about 3 s
```

No Unity editor or player was run.

© OpenStreetMap contributors, ODbL 1.0. `AndelJunction.cs` is a derived database of the `Tools/JunctionEvidence` snapshot (OSM API 0.6, 16 December 2026, 04:16:46–04:17:07 UTC).

## Evidence and what is assumed

**From OSM (via `Tools/JunctionEvidence`).** The four `highway=traffic_signals` nodes at the Anděl turn, all `traffic_signals:direction=forward`, the ways they sit on, the three signalled footway crossings, and the node sequences the movements follow. The check confirms every head and signalled crossing node against `signals-and-crossings.csv` (10 nodes, 0.000 m worst). Both nodes of the south crossing are tagged `button_operated=yes`, which is why that walk is on demand.

**Read from tags, not observed.** Which turns each head controls comes from `oneway` and `turn:lanes`. A signal node marks a signal on the way, often near the stop line; it is not a pole position, and no lamp count or phase is mapped.

**Assumed (all timings).** The real signal programme is not known. Amber 3 s, red-amber 1.5 s, all-red 2 s, startup all-red 3 s, walking clearance = crossing length / 1.2 m/s (at least 4 s), and the stage greens (18, 12, 18, 14 s, walk stage 8 s) are playable choices. The stage order is also a choice. The red > red-amber > green > amber sequence and a walk > clearing > don't walk sequence are the shapes used here, not checked against a Czech regulation.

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

Metres from Anděl, +X east, +Z north (route frame; the browser faces −Z). `travel` is the direction of the controlled traffic, `faces` the direction the lamps face (towards the drivers), both clockwise from north. Positions are the OSM nodes; offset the pole to the kerb on the driver's right when drawing.

| Group | OSM node / way | x | z | travel | faces | Approach lanes (OSM) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| RadlickaSouthbound | 1249876221 / 131584577 | −214.36 | −0.01 | 173.4 | 353.4 | `lanes=2`, `through\|through;right` |
| PlzenskaWestbound | 1825290980 / 464921450 | −183.50 | −13.46 | 271.7 | 91.7 | `lanes=1`, `motor_vehicle=no psv=yes` |
| PlzenskaEastbound | 1825290979 / 259732408 | −229.16 | −29.17 | 83.6 | 263.6 | `lanes=3`, `left\|through;right\|right` |
| RadlickaNorthbound | 5395820612 / 559451495 | −199.98 | −43.02 | 351.4 | 171.4 | `lanes=2`, `through\|through` |

Walk heads go at both ends of each crossing line: WalkNorth (−219.57, −6.47)–(−202.62, −4.62), WalkSouth (−197.80, −38.36)–(−210.72, −39.97), WalkEast (−190.25, −11.39)–(−189.46, −29.37).

## Checks with the game's own paths

- **GT route.** `Route.csv` follows Plzeňská westbound > left from station 186.0 to 243.5 m, at most 0.05 m from the mapped path. It crosses WalkEast at 189.9 m and WalkSouth at 243.5 m, and passes no other head. A simple driver (50 km/h, 8 m/s turn, 3 m/s² braking, assumed) obeying the head over 41 start times at 10, 60 and 144 Hz never enters after the all-red, never meets a live walk and never needs more than 3.5 m/s². It waits 43.5 s on average and up to 118.6 s.
- **Traffic.** Only one lane in `Lanes.csv` uses the junction, `Radlická north junction`, which is the Radlická southbound > right movement (worst 5.03 m from the OSM centre line, i.e. lane offset).
- **Residents.** Seven moving rows of `Promenades.csv` lie within 45 m; none crosses a signalled vehicle path, so no resident needs a walk light today.
- **Tram.** `Track.csv` takes the Radlická northbound > right turn into Plzeňská (27 points, within 4.04 m of the road line), passes 1.32 m from the RadlickaNorthbound node, and crosses WalkSouth and WalkEast. It belongs to stage 2, which therefore carries no walk.

## Findings

- The drive's own approach, Plzeňská westbound way 464921450, is mapped `motor_vehicle=no psv=yes`. The GT uses it today; a real driver in a private car would not. Nothing here changes that.
- With every vehicle head in its own stage, the player can wait up to about two minutes at the turn. If that is too long for play, `Hold()` the drive's stage while the GT is approaching, or shorten the stage greens in `AndelPlan.cs`; both are timing choices, not evidence.
- The traffic lane's 35 `crossing=1` points already include the north walk line (0.01 m away); that yielding stays as it is.

## Draw and update plan (for the integrator)

1. Build one `SignalController` from `AndelJunction.Plan()` when the district loads, then `Start()`. Step it once per frame with the unscaled delta. Set `Paused` with the game pause. Call `Reset()` and `Start()` on a district reset.
2. Draw one three-lamp head per vehicle group at the table's position, rotated to `FacesDeg`. Light red for `Red`, red and amber for `RedAmber`, green for `Green`, amber for `Amber`. Draw two walk heads per crossing at the line's ends, facing along the line; show `Walk` green, `Clearing` green flashing, `DontWalk` red. Read `Vehicle(g)` and `Walk(g)` each frame; nothing else is needed.
3. Traffic: a vehicle on a lane governed by a head stops at the head while `!MayStart(g)` and it can still stop. Tram: hold at the RadlickaNorthbound head under the same rule. Residents: walk across only on `MayStart(walk group)`. `Request(WalkSouth)` when a resident or the player presses at the south crossing.
4. Optional player help: `Hold()` the drive's green while the GT is within a chosen distance of the PlzenskaWestbound head, and `Release()` once it has passed.

Nothing in steps 1–4 is implemented here. Tasks 227–229 below add the pieces for them.

## Heads, occupancy and dispatch (tasks 227–229)

| Path | What |
| --- | --- |
| `Assets/PragueDrive/Signals/SignalHeadModel.cs` | Vertex data for every head: backplate, housing, visors (open below), 200 mm lenses, walk figures. Unity-free and checked. |
| `Assets/PragueDrive/Signals/SignalHeadView.cs` | Unity side: two meshes, two materials (`PragueSurface`, solid and unlit), two draw calls for all ten heads. `AndelSignals` gives the three hooks: construct, `Tick(seconds, paused, daylight)`, `Reset()`. Not compiled by the check (`SIGNAL_CHECK`); no Unity editor or player has run it. |
| `Assets/PragueDrive/Signals/AndelHeads.cs` | Where each head goes. |
| `Assets/PragueDrive/Signals/SignalDispatch.cs` | `JunctionOccupancy` (the controller's clearance question), `SignalApproach` and `SignalDispatcher` (stop / go / committed for one vehicle), `SignalPath` geometry. No allocation per step. |
| `Checks/SignalCycles/Dispatch.cs` | The new checks. |
| `Checks/SignalCycles/hooks.diff.txt` | Scratch, unapplied hooks for `PragueGame`, `StreetVehicles`, `StreetTraffic` and `StreetTram`. |

**Overlap with drawn furniture: yes, four.** The street fixtures already draw a static three-lamp signal on a pole near each of the four mapped vehicle nodes (`Tools/Smichov/data/fixture-collisions.json`, the 0.085 m pole boxes 4.3–4.5 m from the nodes). The live vehicle heads use those four poles. The four static bodies must be left out of the fixtures pack before the live heads are shown, or the two will intersect. That is a fixtures bake, not done here. Two of the static bodies (Radlická southbound and northbound) face 180° from the drivers given by the ways' `direction=forward` tags; the live heads face the drivers. The six walk heads go on new short poles 1 m back from each crossing end node along the crossing line, facing the far kerb. The nearest drawn fixture, tree, garden edge, parked car or distance post is 0.80 m away and the nearest mapped vehicle centre line 2.78 m.

**Draw cost.** 1,776 body and 600 lamp vertices, 1,320 triangles, two renderers. Lamp vertex colours are uploaded only on a change. The flashing walk clears at 1 Hz on the controller clock.

**Readability.** Lit lenses are at least 4.7:1 brighter than their dark state (relative luminance of the vertex colours). The unlit finish is multiplied by 3.2 at full day and 1.25 at night (`LampIntensity`); those values are design choices and have not been looked at in a render.

**Clearance before the next stage.** With `Controller.Clearance = occupancy`, no stage shows red-amber or green while anything inside or committed belongs to a conflicting group; the controller re-checks every 0.25 s on a fixed clock grid. A vehicle commits only on green or amber and only once it can no longer stop at its planned braking; from then on it counts as inside. A car that has not committed waits at the line on green when its exit is not clear.

**No green held for ever.** `Hold()` lasts at most 20 s past the scheduled end of the green (`MaxHold`), on an exact clock value.

**Waits.** Stages 2 and 3 now run only when called (the tram's detector, or a vehicle on those approaches; no game lane uses them today). With a walk press every cycle and a tram every 150 s, the longest red for the drive is 96.9 s, for the Radlická lane 94.9 s, and the tram waits up to 88.3 s. With every stage called every cycle the longest red is 118.3 s. Arrival patterns are assumptions.

**Tram with passengers.** With riders aboard, the tram brakes for the signal only at its 1.5 m/s² service rate (`StreetTram.Deceleration`, the rate of its station stops), never an emergency stop. At the track's speed limit it needs 56.5 m (1 s reaction); at that distance the Radlická northbound head is 5.7° off the track tangent and its lens faces the cab within 5.2°. Buildings are not ray-cast in this check. In one hour of mixed play the tram never needed more than 0.48 m/s² for a signal.

**Late obstacles.** One hour at 30, 60 and 144 Hz on the game's own lane, route and track: lane cars that stall inside the box for up to 20 s, a lane exit that is randomly blocked, the GT, the tram and slow walkers who stay on the south crossing after the walk ends. No group was shown go while anything conflicting was inside or committed.

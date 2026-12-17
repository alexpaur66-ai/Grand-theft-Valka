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
dotnet run -c Release --project unity/Checks/SignalCycles   # 60 PASS, 0 FAIL, about 2 s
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
| 0 Radlická from the north | 18 | RadlickaSouthbound, WalkEast |
| 1 Plzeňská from the east (the drive's turn) | 12 | PlzenskaWestbound, WalkNorth |
| 2 Radlická from the south, with the tram's turn | 18 | RadlickaNorthbound |
| 3 Plzeňská from the west | 14 | PlzenskaEastbound |
| 4 Walking across Radlická south (button) | 8 | WalkSouth, WalkNorth, WalkEast |

Cycle 111.2 s without a button press, 136.9 s with one.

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

Nothing in steps 1–4 is implemented here.

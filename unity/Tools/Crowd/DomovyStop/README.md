# Ženské domovy · a waiting group by bus stop Na Knížecí W (tasks 293–295)

[Tasks 293–295](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7794863622) ask for a small group by the stop that [#221](https://github.com/alexpaur66-ai/Grand-theft-Valka/pull/221) mapped, waiting, shifting weight and looking, with idle and departure behaviour, using the existing rigs and a deterministic clock, and without pretending a static bus can board or move. This folder is a standalone study: a placement generator, a plain C# controller and an offline replay against the production crowd. Nothing in `Resources`, `Promenades.csv`, `StreetLife.cs` or the animation code changes.

```sh
python3 -m pip install numpy shapely                                       # as Tools/Smichov
python3 -I unity/Tools/Crowd/DomovyStop/domovy_stop.py                     # survey, write stop.json (about 5 s)
python3 -I unity/Tools/Crowd/DomovyStop/domovy_stop.py --check             # fail if stop.json is stale
python3 -I -m unittest discover -s unity/Tools/Crowd/DomovyStop -v
dotnet run -c Release --project unity/Tools/Crowd/DomovyStop/Replay        # 23 checks, about 3 s
```

## 293 · Where the mapped stop lands in the game

OpenStreetMap node [25675275](https://www.openstreetmap.org/node/25675275) (Na Knížecí, `local_ref=W`, `bench=yes`, `shelter=no`, `kerb=raised`, version 16, 2026-10-07; [sources.json](sources.json), read 17 December 2026, © OpenStreetMap contributors, ODbL 1.0) projects to (−23.75, −403.32). It is the only platform near Ženské domovy; the next, Na Knížecí O, is 60.7 m away at the terminal.

In the baked ground that point is **grass**, 6.05 m from the Stroupežnického asphalt and 9.23 m from the game's centreline. The cross-section at the stop, west to east:

| x (m) | surface |
| --- | --- |
| … −28.65 | sidewalk 141693320 (by E2) |
| −28.65 … −19.00 | grass, with the mapped stop at −23.75 |
| −19.00 … −17.59 | **kerb strip, 1.41 m** (0.45 m left after the crowd's 0.48 m edge margin) |
| −17.59 … −11.18 | Stroupežnického asphalt |

The kerb strip on the stop's own side is the whole walking route of resident 167, and the corner where it meets Za Ženskými domovy is 1.54 m wide. Neither has room for people to stand and still let anyone past. There is no bench in the game nearby (the closest in `Benches.csv`, NK22, is 64.5 m away), so everyone stands; no seat is invented. No bus is parked or modelled at this stop; the only parked bus (the PŘESTÁVKA bus in `Terminal.bytes`) is about 94 m east.

## 294 · The group

The generator searches clear crowd pavement (`routes.surroundings()`) within 9 m of the mapped point at 0.25 m, keeps cells more than 0.98 m from every other resident's span (the `routes.py` rule), and adds people nearest-first, at least 1.05 m apart, only while a lane past them stays open. 236 cells qualify. The three people stand on the **sidewalk by E2, across the grass from the mapped stop**, the nearest wide pavement:

| person | style | stands at | to mapped stop | heading |
| --- | --- | --- | --- | --- |
| 0 | 4 | (−30.50, −405.07) | 6.97 m | 76.5° |
| 1 | 11 | (−30.75, −403.57) | 7.00 m | 64.8° |
| 2 | 6 | (−30.25, −406.57) | 7.27 m | 78.6° |

They face across the grass toward the stop and the kerb, turned a little up the street, where a southbound bus would come from. Sizes and builds use the `routes.py` ranges. Checks (`stop.json`, Replay):

- each body's four corners and centre are on Sidewalk in `Ground.bytes`, 18 mm of height across the feet, 2.09–2.10 m from the nearest obstacle box;
- 1.00–1.01 m from the nearest other resident's span; 1.52 m between neighbours;
- the walking lane past them along the sidewalk is 1.80 m wide (1.85 m with nobody there);
- a player walking that lane 20 times at 1.4 m/s keeps at least 0.30 m between bodies;
- the game tram track is 96.8 m from where they stand (81.6 m from any point of their walk); a mapped tram line in Za Ženskými domovy is 17.4 m away but carries no game tram; no mapped crossing is within 15 m.

**This is a stand-in.** People waiting 13 m from the kerb across grass is not how a stop is used. If the street integrator gives stop W a platform or a wider kerb at the mapped point, re-run the generator with that ground: the controller takes its places and paths from `stop.json` only.

## 295 · Idle and departure

[`DomovyStop.cs`](DomovyStop.cs) is plain C# (`System.Numerics`, no Unity types) and runs on its own fixed 1/60 s substep, so the same seed gives the same motion at any frame rate.

- **Waiting.** Weight moves from one foot to the other every 4–9 s (output `Weight`, −1…1, at most 1.6 per second). Every 9–22 s a person looks up Stroupežnického for 1.8–3.2 s (output `HeadYaw`, capped at 55° from the body, 2.4 rad/s).
- **Leaving.** After 75–160 s (the first departures staggered 40–150 s) one person at a time gives up and walks 30–32 m to the E2 metro mouth: down the building side of the group, across the south end of resident 207's walk, along resident 214's line by the stairhead and round its west end on DomovyLife's mapped approach. They hide 1.25 m past the mouth, between the stair walls, after 25–70 s come back up the same way, and return to their place. At least two of the three are always waiting.
- **Sharing the pavement.** StreetLife residents do not see these people, so the controller gives way to them. A walker stops when the player or anyone is less than about a metre ahead. At the two places where its walk meets another resident's line it waits until nobody near that stretch is heading the other way. On the way back it follows resident 214 along its line only when 214 is 1.2–2.0 m ahead, so it turns off before 214 turns round. The caller passes positions and velocities of residents within 30 m, hidden or not.
- **Never seen popping.** Nobody vanishes into or comes up from the stair while the player stands within 6 m of the mouth.
- **No bus.** Nothing boards, nothing drives off, and departures are not timed to a bus.

Replay results, with the full production crowd (221 residents) for an hour of game time at 10, 60 and 144 Hz: 28 departures and 27–28 returns, closest approach to any resident 0.69 m (0.75 m at 10 Hz) centre to centre, group members at least 1.00 m apart, no frame off the pavement before the mouth, longest wait at a gate 25.6 s. At 10, 30, 59, 144 and 240 Hz against 60 Hz the states after 900 s are identical and positions agree to 0.0000 m. 600 zero-length steps change nothing. Steady allocation is 0 B over 36,000 steps, about 0.14 µs a step on this container.

## Not checked

- Nothing ran in Unity. The people have not been drawn: the controller outputs position, facing, walk, beat, weight and head yaw, but feeding those into `Stride.Solve` needs an adapter to `StreetLife.Resident`, which is shared code (see [HOOKS.md](HOOKS.md)).
- The last 4.8 m of each walk, from 1.4 m outside the mouth to the hide point, is not tested against the ground: `Ground.bytes` has grass between the E2 walls and no modelled stair. The approach passes an unidentified 0.96 × 0.12 m obstacle box at the mouth midpoint about 0.6 m away (estimated).
- The gates are tuned to residents 207 and 214 as they are today. A change to their spans or speeds needs the Replay run again.
- All timings, headings and the choice of three people are design choices. Nothing records how many people wait at this stop or where.
